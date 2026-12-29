#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using AncorRA.AR;
using Unity.XR.CoreUtils;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.Android;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;
using Object = UnityEngine.Object;

namespace AncorRA.Editor
{
    public enum CampusBuildProfile { Dev, Normal }

    public readonly struct CampusProfileSpec
    {
        public readonly CampusBuildProfile Profile;
        public readonly string ProductName;
        public readonly string ApplicationId;
        public readonly string OutputApk;
        public readonly BuildOptions Options;

        public CampusProfileSpec(CampusBuildProfile profile, string productName, string applicationId, string outputApk, BuildOptions options)
        {
            Profile = profile;
            ProductName = productName;
            ApplicationId = applicationId;
            OutputApk = outputApk;
            Options = options;
        }
    }

    public static class CampusOfflineBuild
    {
        const string ScenePath = "Assets/Scenes/PaseoIngenieria.unity";
        const string ModelPath = "Assets/Resources/CampusModelos";
        const string FullModels = "Assets/AncoRA/Paseo/_Modelos";
        const string TrimmedModels = FullModels + "/Recortados";
        const string Ui = "Assets/AncoRA/Paseo/_Ui/";
        const string Data = "Assets/CampusData/";
        static readonly string[] Expected = { "CienciasBasicas", "EIC", "Teologia", "X1" };
        internal static CampusBuildProfile? ActiveBuildProfile;

        public static CampusProfileSpec SpecFor(CampusBuildProfile profile) => profile switch
        {
            CampusBuildProfile.Dev => new CampusProfileSpec(
                CampusBuildProfile.Dev,
                "AncoRA Paseo DEV",
                "com.ancora.ucnar.paseo.dev",
                "Builds/Android/Dev/AncoRA-Paseo-Dev.apk",
                BuildOptions.Development | BuildOptions.StrictMode),
            CampusBuildProfile.Normal => new CampusProfileSpec(
                CampusBuildProfile.Normal,
                "AncoRA Paseo",
                "com.ancora.ucnar.paseo",
                "Builds/Android/Release/AncoRA-Paseo.apk",
                BuildOptions.None),
            _ => throw new ArgumentOutOfRangeException(nameof(profile), profile, null),
        };

        [Serializable]
        sealed class BoxAdjustments { public BoxAdjustment[] cajas; }

        [Serializable]
        sealed class BoxAdjustment
        {
            public string id;
            public float[] posicion, tamano;
            public float giro;
            public BoxSection[] secciones;
        }

        [Serializable]
        sealed class BoxSection { public float[] posicion, tamano, desnivelBaseX; }

        public static void Prepare()
        {
            var scene = EditorSceneManager.OpenScene(ScenePath);
            var all = scene.GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<Transform>(true)).ToArray();
            foreach (var t in all)
                if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject) != 0)
                    throw new InvalidOperationException($"Componentes sin script en {t.name}.");
            var campus = all.Single(t => t.name == "XR Space Campus" || t.name == "AnclaCampus");
            campus.name = "AnclaCampus";
            var buildings = campus.GetComponentsInChildren<PaseoMapContent>(true);
            if (!buildings.Select(b => b.BuildingId).OrderBy(id => id, StringComparer.Ordinal).SequenceEqual(Expected) ||
                buildings.Any(b => b.transform.parent != campus || !b.Placed))
                throw new InvalidOperationException("La escena debe contener las cuatro cajas colocadas bajo el campus.");
            if (campus.localScale != Vector3.one || campus.parent.lossyScale != Vector3.one)
                throw new InvalidOperationException("La raíz debe ser métrica.");
            var camera = all.Single(t => t.CompareTag("MainCamera")).GetComponent<Camera>();
            var session = all.Single(t => t.name == "AR Session").GetComponent<ARSession>();
            var origin = all.Single(t => t.GetComponent<XROrigin>() != null).GetComponent<XROrigin>();
            if (origin.transform.lossyScale != Vector3.one || camera.GetComponent<ARCameraManager>() == null)
                throw new InvalidOperationException("Se requiere AR Foundation con origen métrico.");
            // Off: the depth mask showed blocky edges and was one of the most expensive things to compute.
            GetOrAdd<PaseoOcclusion>(camera.gameObject).SetDefaultMode(PaseoOcclusionMode.Off);
            ConfigureBoxDepth();
            var register = AssetDatabase.LoadAssetAtPath<TextAsset>(Data + "registro.json");
            var parsed = register == null ? null : JsonUtility.FromJson<CampusRegistration>(register.text);
            if (parsed?.Valid != true)
                throw new InvalidOperationException("Falta el registro rígido del mapa.");
            var controller = GetOrAdd<CampusOfflineTour>(all.Single(t => t.name == "Paseo").gameObject);
            controller.Configure(campus, origin.CameraFloorOffsetObject.transform, camera, session, buildings,
                Object.FindAnyObjectByType<PaseoEpochFilter>(), register, AssetDatabase.LoadAssetAtPath<TextAsset>(Data + "replay.json"));
            var document = all.Single(t => t.GetComponent<UIDocument>() != null);
            document.GetComponent<UIDocument>().panelSettings = PaseoSetup.LoadOrCreatePanelSettings();
            GetOrAdd<CampusOfflineUi>(document.gameObject).Configure(controller,
                AssetDatabase.LoadAssetAtPath<StyleSheet>(Ui + "Paseo.uss"));
            ApplyBoxAdjustments(buildings);
            Directory.CreateDirectory(ModelPath);
            foreach (var b in buildings)
            {
                StoreModels(b);
                ConfigureBuilding(b, $"Assets/AncoRA/Paseo/{b.BuildingId}");
                HideSides(b);
            }
            PaseoSetup.EnsureAndroidSettings();
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();

            foreach (string dep in AssetDatabase.GetDependencies(ScenePath))
                if (dep.Contains("immersal", StringComparison.OrdinalIgnoreCase) || dep.EndsWith(".bytes", StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException($"Dependencia prohibida en la escena: {dep}.");
            Debug.Log("[AncoRA Offline] Escena validada: cuatro cajas en AnclaCampus, cámara AR y selector de épocas.");
        }

        static void ApplyBoxAdjustments(PaseoMapContent[] buildings)
        {
            var file = AssetDatabase.LoadAssetAtPath<TextAsset>(Data + "cajas.json");
            if (file == null) return;
            var adjustments = JsonUtility.FromJson<BoxAdjustments>(file.text)?.cajas;
            if (adjustments == null || adjustments.Select(box => box.id).Distinct().Count() != adjustments.Length)
                throw new InvalidOperationException("Cajas calibradas ausentes o duplicadas.");
            foreach (var adjustment in adjustments)
            {
                var building = buildings.SingleOrDefault(b => b.BuildingId == adjustment.id);
                if (building == null || !ValidCoordinates(adjustment.posicion) || !ValidCoordinates(adjustment.tamano) ||
                    adjustment.tamano.Any(v => v <= 0) || !float.IsFinite(adjustment.giro))
                    throw new InvalidOperationException($"Caja calibrada inválida para {adjustment.id}.");
                var p = adjustment.posicion;
                var s = adjustment.tamano;
                building.SetPose(new Vector3(p[0], p[1], p[2]), adjustment.giro, true);
                building.SetSize(new Vector3(s[0], s[1], s[2]), building.Box.Solid);
                var sections = (adjustment.secciones ?? Array.Empty<BoxSection>()).Select(section =>
                {
                    if (!ValidCoordinates(section.posicion) || !ValidCoordinates(section.tamano) ||
                        Enumerable.Range(0, 3).Any(i => section.tamano[i] <= 0f ||
                            Mathf.Abs(section.posicion[i]) + section.tamano[i] * .5f > s[i] * .5f + .001f))
                        throw new InvalidOperationException($"Sección inválida para {adjustment.id}.");
                    var center = section.posicion;
                    var size = section.tamano;
                    var baseOffset = section.desnivelBaseX;
                    if (baseOffset?.Length == 0) baseOffset = null;
                    if (baseOffset != null && (baseOffset.Length != 2 || !baseOffset.All(float.IsFinite) ||
                        baseOffset.Any(v => v >= size[1])))
                        throw new InvalidOperationException($"Desnivel de base inválido para {adjustment.id}.");
                    return new EdificioFacadeFrame.Section
                    {
                        centerFraction = new Vector3(center[0] / s[0], center[1] / s[1], center[2] / s[2]),
                        sizeFraction = new Vector3(size[0] / s[0], size[1] / s[1], size[2] / s[2]),
                        baseOffsetFraction = baseOffset == null ? Vector2.zero : new Vector2(baseOffset[0], baseOffset[1]) / s[1],
                    };
                }).ToArray();
                building.Box.SetSections(sections);
                Debug.Log($"[AncoRA Offline] Caja calibrada {building.BuildingId}: {building.LocalPosition}, {building.SizeMeters} m.");
            }
        }

        static bool ValidCoordinates(float[] values) => values?.Length == 3 && values.All(float.IsFinite);

        static void ConfigureBoxDepth()
        {
            foreach (string name in new[] { "Borde", "Relleno", "Solida" })
            {
                var material = AssetDatabase.LoadAssetAtPath<Material>($"Assets/AncoRA/Paseo/_Materiales/PaseoCaja{name}.mat");
                if (material == null || !material.HasProperty("_UseRealDepth") || !material.HasProperty("_ZTest"))
                    throw new InvalidOperationException($"Falta el material de profundidad de caja {name}.");
                material.SetFloat("_ZTest", (float)CompareFunction.LessEqual);
                material.SetFloat("_UseRealDepth", 1f);
                EditorUtility.SetDirty(material);
            }
        }

        static T GetOrAdd<T>(GameObject owner) where T : Component =>
            owner.TryGetComponent<T>(out var value) ? value : owner.AddComponent<T>();

        internal static void ConfigureBuilding(PaseoMapContent building, string folder)
        {
            var config = PaseoConfig.Parse(File.ReadAllText($"{folder}/{PaseoConfig.FileName}"));
            var photo = string.IsNullOrWhiteSpace(config.foto) ? null :
                AssetDatabase.LoadAssetAtPath<Texture2D>($"{folder}/{config.foto}");
            building.Configure(Array.Empty<int>(), 0, building.BuildingId, building.BuildingName, config.descripcion, building.Box);
            building.SetInfo(config.construido, photo);
            building.SetHiddenSides(PaseoHiddenSides.Parse(config.carasOcultas));
        }

        // The prefab draws a trimmed copy of each model; the full meshes stay next to them, so that emptying
        // «carasOcultas» and preparing again brings every side back.
        static void HideSides(PaseoMapContent b)
        {
            string path = $"{ModelPath}/{b.BuildingId}.prefab";
            if (!File.Exists(path)) return;
            var holder = PrefabUtility.LoadPrefabContents(path);
            try
            {
                bool changed = false;
                foreach (var filter in holder.GetComponentsInChildren<MeshFilter>(true))
                {
                    string name = $"{b.BuildingId}-{filter.name}";
                    var full = AssetDatabase.LoadAssetAtPath<Mesh>($"{FullModels}/{name}.asset");
                    if (full == null) continue;
                    var wanted = full;
                    if (b.HiddenSides != 0)
                    {
                        Directory.CreateDirectory(TrimmedModels);
                        var trimmed = PaseoHiddenSides.Trim(full,
                            PaseoMapContent.ModelScale(b.SizeMeters, b.ModelMargin), b.HiddenSides);
                        string target = $"{TrimmedModels}/{name}.asset";
                        wanted = AssetDatabase.LoadAssetAtPath<Mesh>(target);
                        if (wanted == null)
                        {
                            AssetDatabase.CreateAsset(trimmed, target);
                            wanted = trimmed;
                        }
                        else
                        {
                            // Rewritten in place so that the prefab keeps pointing at the same asset.
                            trimmed.name = wanted.name = name;
                            EditorUtility.CopySerialized(trimmed, wanted);
                            Object.DestroyImmediate(trimmed);
                        }
                        Debug.Log($"[AncoRA Offline] {name}: {wanted.vertexCount} vértices de {full.vertexCount} sin las caras ocultas.");
                    }
                    changed |= filter.sharedMesh != wanted;
                    filter.sharedMesh = wanted;
                }
                if (changed) PrefabUtility.SaveAsPrefabAsset(holder, path);
            }
            finally { PrefabUtility.UnloadPrefabContents(holder); }
        }

        static void StoreModels(PaseoMapContent b)
        {
            var models = new[] { b.OwnEpochModel(PaseoEpoch.Y1950), b.OwnEpochModel(PaseoEpoch.Y1980), b.BuildingModel };
            if (models.All(m => m == null)) return; // allows rebuilding a prepared staging project
            var holder = new GameObject(b.BuildingId);
            try
            {
                for (int i = 0; i < models.Length; i++)
                {
                    var model = models[i];
                    if (model == null) continue;
                    var saved = Object.Instantiate(model.gameObject, holder.transform, false);
                    saved.name = PaseoEpochs.Key((PaseoEpoch)i);
                    saved.SetActive(false);
                }
                string path = $"{ModelPath}/{b.BuildingId}.prefab";
                if (PrefabUtility.SaveAsPrefabAsset(holder, path) == null)
                    throw new InvalidOperationException($"No se pudo preparar {path}.");
            }
            finally { Object.DestroyImmediate(holder); }
            b.SetEpochModel(PaseoEpoch.Y1950, null);
            b.SetEpochModel(PaseoEpoch.Y1980, null);
            b.SetBuildingModel(null, b.ModelStyle);
            foreach (var model in models.Where(m => m != null).Distinct()) Object.DestroyImmediate(model.gameObject);
        }

        [MenuItem("AncoRA/Paseo/Compilar APK DEV")]
        public static void BuildDevAndroid() => BuildProfile(CampusBuildProfile.Dev, Environment.GetEnvironmentVariable("ANCORA_OFFLINE_APK"));

        [MenuItem("AncoRA/Paseo/Compilar APK NORMAL (Release)")]
        public static void BuildNormalAndroid() => BuildProfile(CampusBuildProfile.Normal, Environment.GetEnvironmentVariable("ANCORA_RELEASE_APK"));

        // Habitual DEV entry point: never turns silently into a release build.
        public static void Android() => BuildDevAndroid();

        internal static void BuildProfile(CampusBuildProfile profile, string apkOverride = null)
        {
            var spec = SpecFor(profile);
            var apk = string.IsNullOrEmpty(apkOverride) ? spec.OutputApk : apkOverride;
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(apk)));
            AndroidLibraries.Ensure();
            Prepare();
            PaseoIcon.Apply();

            var prevName = PlayerSettings.productName;
            var prevId = PlayerSettings.GetApplicationIdentifier(NamedBuildTarget.Android);
            var prevVersion = PlayerSettings.bundleVersion;
            var prevCode = PlayerSettings.Android.bundleVersionCode;
            var prevCustomKey = PlayerSettings.Android.useCustomKeystore;
            var prevBundle = EditorUserBuildSettings.buildAppBundle;
            var prevDefines = PlayerSettings.GetScriptingDefineSymbols(NamedBuildTarget.Android);
            var tour = Object.FindAnyObjectByType<CampusOfflineTour>();
            var prevReplay = tour != null ? new SerializedObject(tour).FindProperty("bundledReplay")?.objectReferenceValue : null;
            var prevReplayPath = prevReplay != null ? AssetDatabase.GetAssetPath(prevReplay) : null;

            try
            {
                CampusOfflineManifest.ValidateProfile(profile, BuildTarget.Android, spec.Options, prevDefines);
                ActiveBuildProfile = profile;
                if (profile == CampusBuildProfile.Normal && tour != null)
                {
                    var so = new SerializedObject(tour);
                    var prop = so.FindProperty("bundledReplay");
                    if (prop != null) { prop.objectReferenceValue = null; so.ApplyModifiedPropertiesWithoutUndo(); }
                    EditorSceneManager.SaveScene(tour.gameObject.scene);
                }

                PlayerSettings.productName = spec.ProductName;
                PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, spec.ApplicationId);
                PlayerSettings.bundleVersion = "0.7.5";
                PlayerSettings.Android.bundleVersionCode = 39;
                PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
                PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
                PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
                PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
                PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { GraphicsDeviceType.OpenGLES3 });
                PlayerSettings.SetStackTraceLogType(LogType.Log, StackTraceLogType.None);
                PlayerSettings.Android.useCustomKeystore = false;
                EditorUserBuildSettings.buildAppBundle = false;
                var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                {
                    scenes = new[] { ScenePath }, target = BuildTarget.Android, locationPathName = apk,
                    options = spec.Options
                });
                if (report.summary.result != BuildResult.Succeeded)
                    throw new InvalidOperationException($"Build Android ({profile}): {report.summary.result}.");
                Debug.Log($"[AncoRA] Android {profile} ({spec.ApplicationId}): {apk} ({report.summary.totalSize} bytes).");
            }
            finally
            {
                ActiveBuildProfile = null;
                if (profile == CampusBuildProfile.Normal && !string.IsNullOrEmpty(prevReplayPath))
                {
                    var reopened = EditorSceneManager.OpenScene(ScenePath);
                    var restoredTour = Object.FindAnyObjectByType<CampusOfflineTour>();
                    if (restoredTour != null)
                    {
                        var so = new SerializedObject(restoredTour);
                        var prop = so.FindProperty("bundledReplay");
                        if (prop != null)
                        {
                            prop.objectReferenceValue = AssetDatabase.LoadAssetAtPath<Object>(prevReplayPath);
                            so.ApplyModifiedPropertiesWithoutUndo();
                            EditorSceneManager.SaveScene(reopened);
                        }
                    }
                }
                PlayerSettings.productName = prevName;
                PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, prevId);
                PlayerSettings.bundleVersion = prevVersion;
                PlayerSettings.Android.bundleVersionCode = prevCode;
                PlayerSettings.Android.useCustomKeystore = prevCustomKey;
                EditorUserBuildSettings.buildAppBundle = prevBundle;
                PlayerSettings.SetScriptingDefineSymbols(NamedBuildTarget.Android, prevDefines);
            }
        }
    }
    // Strip INTERNET/ACCESS_NETWORK_STATE on all profiles and enforce DEV/NORMAL build guards.
    public sealed class CampusOfflineManifest : IPreprocessBuildWithReport, IPostGenerateGradleAndroidProject
    {
        public int callbackOrder => 1000;

        internal static void ValidateProfile(CampusBuildProfile profile, BuildTarget target, BuildOptions options, string defineSymbols)
        {
            if (target != BuildTarget.Android)
                throw new BuildFailedException($"El perfil {profile} solo admite Android.");
            if (profile == CampusBuildProfile.Dev)
            {
                if ((options & BuildOptions.Development) == 0)
                    throw new BuildFailedException("El perfil DEV requiere BuildOptions.Development.");
                return;
            }
            const BuildOptions forbidden = BuildOptions.Development | BuildOptions.AllowDebugging | BuildOptions.ConnectWithProfiler;
            if ((options & forbidden) != 0)
                throw new BuildFailedException($"El perfil NORMAL prohíbe opciones DEV: {options & forbidden}.");
            if (!string.IsNullOrEmpty(defineSymbols) && defineSymbols.Split(';').Any(s => s.Trim() == "ANCORA_CAPTURE"))
                throw new BuildFailedException("El perfil NORMAL prohíbe el símbolo ANCORA_CAPTURE.");
        }

        public void OnPreprocessBuild(BuildReport report)
        {
            var profile = CampusOfflineBuild.ActiveBuildProfile ??
                ((report.summary.options & BuildOptions.Development) != 0 ? CampusBuildProfile.Dev : CampusBuildProfile.Normal);
            ValidateProfile(profile, report.summary.platform, report.summary.options,
                PlayerSettings.GetScriptingDefineSymbols(NamedBuildTarget.Android));
        }

        public void OnPostGenerateGradleAndroidProject(string unityLibrary)
        {
            var library = Path.Combine(unityLibrary, "src/main/AndroidManifest.xml");
            var launcher = Path.GetFullPath(Path.Combine(unityLibrary, "../launcher/src/main/AndroidManifest.xml"));
            XNamespace android = "http://schemas.android.com/apk/res/android";
            XNamespace tools = "http://schemas.android.com/tools";
            foreach (var path in new[] { library, launcher })
            {
                var doc = XDocument.Load(path);
                string[] network = { "android.permission.INTERNET", "android.permission.ACCESS_NETWORK_STATE" };
                foreach (string name in network)
                {
                    doc.Root.Elements("uses-permission").Where(e => (string)e.Attribute(android + "name") == name).Remove();
                    if (path == launcher)
                    {
                        doc.Root.SetAttributeValue(XNamespace.Xmlns + "tools", tools.NamespaceName);
                        doc.Root.AddFirst(new XElement("uses-permission", new XAttribute(android + "name", name),
                            new XAttribute(tools + "node", "remove")));
                    }
                }
                if (path == library && CampusOfflineBuild.ActiveBuildProfile != CampusBuildProfile.Normal)
                {
                    var application = doc.Root.Element("application") ?? new XElement("application");
                    if (application.Parent == null) doc.Root.Add(application);
                    const string authority = "${applicationId}.campus.calibracion";
                    application.Elements("provider").Where(p => (string)p.Attribute(android + "authorities") == authority).Remove();
                    application.Add(new XElement("provider",
                        new XAttribute(android + "name", "cl.ancora.campus.CampusCalibrationFileProvider"),
                        new XAttribute(android + "authorities", authority),
                        new XAttribute(android + "exported", "false"),
                        new XAttribute(android + "grantUriPermissions", "true"),
                        new XElement("meta-data",
                            new XAttribute(android + "name", "android.support.FILE_PROVIDER_PATHS"),
                            new XAttribute(android + "resource", "@xml/campus_calibration_paths"))));
                    var xml = Path.Combine(unityLibrary, "src/main/res/xml");
                    Directory.CreateDirectory(xml);
                    new XDocument(new XElement("paths",
                        new XElement("cache-path", new XAttribute("name", "calibracion"),
                            new XAttribute("path", CampusBoxCalibration.ExportFolder + "/"))))
                        .Save(Path.Combine(xml, "campus_calibration_paths.xml"));
                }
                doc.Save(path);
            }
        }
    }

}
#endif
