#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AncorRA.AR;
using Unity.XR.CoreUtils;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;
using Object = UnityEngine.Object;

namespace AncorRA.Editor
{
    internal sealed class PaseoPaths
    {
        public string DataRoot = "Assets/AncoRA/Paseo";
        public string Scene = "Assets/Scenes/PaseoIngenieria.unity";
        public string ModelPrefabsFolder = "Assets/Resources/CampusModelos";
        public string CalibratedBoxesFile = "Tools/LocalizacionOffline/Android/cajas-calibradas.json";
        public string MaterialsFolder => DataRoot + "/_Materiales";
    }

    /// <summary>
    /// Editor automation of AncoRA Campus Offline. Validates edificio.json, bakes the authored PBR building models into
    /// Assets/Resources/CampusModelos/&lt;Id&gt;.prefab, aligns the four boxes under AnclaCampus with cajas-calibradas.json,
    /// wires CampusOfflineTour / CampusOfflineUi, and verifies zero Immersal or .bytes dependencies remain.
    /// </summary>
    public static class PaseoSetup
    {
        const string Tag = "[AncoRA]";
        const string UiFolder = "Assets/AncoRA/Paseo/_Ui";
        const string UiStyleSheet = UiFolder + "/Paseo.uss";
        const string UiTheme = UiFolder + "/PaseoTema.tss";
        const string UiPanelSettings = UiFolder + "/PaseoPanel.asset";
        const string UiFontRegular = UiFolder + "/Fuentes/Inter-Regular.ttf";
        const string UiFontStrong = UiFolder + "/Fuentes/Inter-SemiBold.ttf";
        const string BoxShaderPath = "Assets/AncoRA/Paseo/_Materiales/PaseoCaja.shader";
        const string BlocksShaderPath = "Assets/AncoRA/Paseo/_Materiales/PaseoBloques.shader";
        const string PbrBuildingShaderPath = "Assets/AncoRA/Paseo/_Materiales/PaseoEdificioPBR.shader";
        static readonly PaseoPaths Real = new();

        [Serializable]
        sealed class CalibratedBoxList { public CalibratedBox[] cajas; }

        [Serializable]
        sealed class CalibratedBox
        {
            public string id;
            public float[] posicion, tamano;
            public float giro;
            public CalibratedSection[] secciones;
        }

        [Serializable]
        sealed class CalibratedSection { public float[] posicion, tamano, desnivelBaseX; }

        // ---------------------------------------------------------------- inputs

        [MenuItem("AncoRA/Paseo/Comprobar datos de entrada")]
        public static void CheckInputs() => CheckInputsCore(Real);

        internal static void CheckInputsCore(PaseoPaths paths)
        {
            var tour = LoadTour(paths, out var errors, out var warnings);
            foreach (var pair in tour)
                Debug.Log($"{Tag} {pair.Key} «{pair.Value.nombre}»{(PaseoConfig.HasCampus(pair.Value) ? " (campus)" : "")}");
            foreach (string warning in warnings)
                Debug.LogWarning($"{Tag} AVISO: {warning}");
            if (errors.Count > 0)
                throw new InvalidOperationException("Datos del paseo con errores:\n" + string.Join("\n", errors));
            Debug.Log($"{Tag} Datos de entrada OK.");
        }

        internal static SortedDictionary<string, PaseoBuildingConfig> LoadTour(PaseoPaths paths, out List<string> errors, out List<string> warnings)
        {
            errors = new List<string>();
            warnings = new List<string>();
            var tour = new SortedDictionary<string, PaseoBuildingConfig>(StringComparer.Ordinal);
            if (!Directory.Exists(paths.DataRoot))
            {
                errors.Add($"No existe {paths.DataRoot}.");
                return tour;
            }
            foreach (string folder in Directory.GetDirectories(paths.DataRoot).OrderBy(d => d, StringComparer.Ordinal))
            {
                string id = Path.GetFileName(folder);
                if (id.StartsWith("_"))
                    continue;
                string file = Path.Combine(folder, PaseoConfig.FileName);
                if (!File.Exists(file))
                {
                    errors.Add($"Edificio {id}: falta {PaseoConfig.FileName}.");
                    continue;
                }
                PaseoBuildingConfig config;
                try
                {
                    config = PaseoConfig.Parse(File.ReadAllText(file));
                }
                catch (FormatException e)
                {
                    errors.Add($"Edificio {id}: {e.Message}");
                    continue;
                }
                var files = Directory.GetFiles(folder).Select(Path.GetFileName).ToList();
                var validation = PaseoConfig.Validate(id, config, files);
                errors.AddRange(validation.Errors);
                warnings.AddRange(validation.Warnings);
                tour[id] = config;
            }
            errors.AddRange(PaseoConfig.ValidateTour(tour));
            return tour;
        }

        // ---------------------------------------------------------------- prepare

        [MenuItem("AncoRA/Paseo/Preparar escena del paseo")]
        public static void Prepare() => PrepareCore(Real);

        internal static void PrepareCore(PaseoPaths paths)
        {
            var tour = LoadTour(paths, out var errors, out var warnings);
            foreach (string w in warnings)
                Debug.LogWarning($"{Tag} AVISO: {w}");
            if (errors.Count > 0)
                throw new InvalidOperationException("Datos del paseo con errores:\n" + string.Join("\n", errors));

            EnsureAndroidSettings();
            var panelSettings = LoadOrCreatePanelSettings();
            var boxShader = LoadRequiredShader(BoxShaderPath);
            var blocksShader = LoadRequiredShader(BlocksShaderPath);
            var pbrShader = LoadRequiredShader(PbrBuildingShaderPath);
            var fillMat = EnsureMaterial($"{paths.MaterialsFolder}/PaseoCajaRelleno.mat", boxShader);
            var edgeMat = EnsureMaterial($"{paths.MaterialsFolder}/PaseoCajaBorde.mat", boxShader);
            var solidMat = EnsureMaterial($"{paths.MaterialsFolder}/PaseoCajaSolida.mat", boxShader);
            ConfigureBoxDepth(fillMat, edgeMat, solidMat);

            var scene = EditorSceneManager.OpenScene(paths.Scene);
            var all = scene.GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<Transform>(true)).ToArray();
            var campus = all.Single(t => t.name == "XR Space Campus" || t.name == "AnclaCampus");
            campus.name = "AnclaCampus";

            var camera = all.Single(t => t.CompareTag("MainCamera")).GetComponent<Camera>();
            var session = all.Single(t => t.name == "AR Session").GetComponent<ARSession>();
            var origin = all.Single(t => t.GetComponent<XROrigin>() != null).GetComponent<XROrigin>();
            var occlusion = GetOrAdd<PaseoOcclusion>(camera.gameObject);
            occlusion.SetDefaultMode(PaseoOcclusionMode.Near);

            var existingBuildings = campus.GetComponentsInChildren<PaseoMapContent>(true)
                .ToDictionary(b => b.BuildingId, b => b, StringComparer.Ordinal);
            var calibrated = LoadCalibratedBoxes(paths.CalibratedBoxesFile);
            Directory.CreateDirectory(paths.ModelPrefabsFolder);

            var buildingList = new List<PaseoMapContent>();
            foreach (var pair in tour)
            {
                string id = pair.Key;
                var cfg = pair.Value;
                if (!existingBuildings.TryGetValue(id, out var content))
                {
                    var go = new GameObject($"Caja {id}");
                    go.transform.SetParent(campus, false);
                    var frame = go.AddComponent<EdificioFacadeFrame>();
                    content = go.AddComponent<PaseoMapContent>();
                    frame.Configure(cfg.tamano[0], cfg.tamano[1], cfg.tamano[2], fillMat, edgeMat, solidMat, cfg.solido);
                    content.Configure(Array.Empty<int>(), 0, id, cfg.nombre, cfg.descripcion, frame);
                }

                var size = new Vector3(cfg.tamano[0], cfg.tamano[1], cfg.tamano[2]);
                content.Configure(Array.Empty<int>(), 0, id, cfg.nombre, cfg.descripcion, content.Box);
                var photo = string.IsNullOrWhiteSpace(cfg.foto) ? null :
                    AssetDatabase.LoadAssetAtPath<Texture2D>($"{paths.DataRoot}/{id}/{cfg.foto}");
                content.SetInfo(cfg.construido, photo);
                content.SetGps(PaseoConfig.HasGps(cfg), cfg.gps?.latitud ?? 0.0, cfg.gps?.longitud ?? 0.0);
                content.SetBoxHidden(cfg.oculta);
                content.SetSearchable(cfg.buscar);
                content.SetModelMargin(cfg.margenModelo);

                if (calibrated.TryGetValue(id, out var cal))
                {
                    size = new Vector3(cal.tamano[0], cal.tamano[1], cal.tamano[2]);
                    content.SetPose(new Vector3(cal.posicion[0], cal.posicion[1], cal.posicion[2]), cal.giro, true);
                    content.SetSize(size, cfg.solido);
                    ApplyCalibratedSections(content, cal, size);
                }
                else
                {
                    if (PaseoConfig.HasCampus(cfg))
                        content.SetPose(new Vector3(cfg.campus.posicion[0], cfg.campus.posicion[1], cfg.campus.posicion[2]), cfg.campus.giro, true);
                    content.SetSize(size, cfg.solido);
                }

                BakeBuildingPrefab(paths, id, cfg, size, blocksShader, pbrShader);
                // Keep runtime scene lean: CampusOfflineTour loads Assets/Resources/CampusModelos/<Id>.prefab lazily.
                RemoveSceneModels(content);
                buildingList.Add(content);
            }

            // Re-scan scene transforms after RemoveSceneModels destroyed the old child model GameObjects.
            all = scene.GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<Transform>(true)).ToArray();
            var controller = GetOrAdd<CampusOfflineTour>(all.Single(t => t.name == "Paseo").gameObject);
            var register = AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/CampusData/registro.json");
            var replay = AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/CampusData/replay.json");
            controller.Configure(campus, origin.CameraFloorOffsetObject.transform, camera, session, buildingList.ToArray(),
                Object.FindAnyObjectByType<PaseoEpochFilter>(), register, replay);

            var uiObj = all.Single(t => t.GetComponent<UIDocument>() != null);
            var doc = uiObj.GetComponent<UIDocument>();
            doc.panelSettings = panelSettings;
            var ui = GetOrAdd<CampusOfflineUi>(uiObj.gameObject);
            ui.Configure(controller,
                AssetDatabase.LoadAssetAtPath<StyleSheet>(UiStyleSheet),
                AssetDatabase.LoadAssetAtPath<Font>(UiFontRegular),
                AssetDatabase.LoadAssetAtPath<Font>(UiFontStrong));

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            Debug.Log($"{Tag} Escena preparada: {buildingList.Count} edificios en AnclaCampus.");
            ValidateCore(paths);
        }

        static Dictionary<string, CalibratedBox> LoadCalibratedBoxes(string path)
        {
            var dict = new Dictionary<string, CalibratedBox>(StringComparer.Ordinal);
            if (!File.Exists(path)) return dict;
            var list = JsonUtility.FromJson<CalibratedBoxList>(File.ReadAllText(path));
            if (list?.cajas == null) return dict;
            foreach (var box in list.cajas)
                dict[box.id] = box;
            return dict;
        }

        static void ApplyCalibratedSections(PaseoMapContent content, CalibratedBox cal, Vector3 size)
        {
            var sections = (cal.secciones ?? Array.Empty<CalibratedSection>()).Select(s =>
            {
                var baseOffset = s.desnivelBaseX != null && s.desnivelBaseX.Length == 2
                    ? new Vector2(s.desnivelBaseX[0], s.desnivelBaseX[1]) / size.y
                    : Vector2.zero;
                return new EdificioFacadeFrame.Section
                {
                    centerFraction = new Vector3(s.posicion[0] / size.x, s.posicion[1] / size.y, s.posicion[2] / size.z),
                    sizeFraction = new Vector3(s.tamano[0] / size.x, s.tamano[1] / size.y, s.tamano[2] / size.z),
                    baseOffsetFraction = baseOffset,
                };
            }).ToArray();
            content.Box.SetSections(sections);
        }

        static void BakeBuildingPrefab(PaseoPaths paths, string id, PaseoBuildingConfig cfg, Vector3 size, Shader blocksShader, Shader pbrShader)
        {
            if (string.IsNullOrWhiteSpace(cfg.modelo)) return;
            string meshFolder = $"{paths.DataRoot}/_Modelos";
            Directory.CreateDirectory(meshFolder);
            var holder = new GameObject(id);
            try
            {
                foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980, PaseoEpoch.Y2000 })
                {
                    if (!PaseoEpochModelImporter.HasCustomModel(id, epoch)) continue;
                    string matFolder = $"{paths.MaterialsFolder}/Edificios/{id}/{PaseoEpochs.Key(epoch)}";
                    var materials = LoadOrCreateEpochMaterials(matFolder, pbrShader, epoch, id);
                    var model = LoadOrBuildEpochModel(holder.transform, id, epoch, size, meshFolder, materials);
                    model.name = PaseoEpochs.Key(epoch);
                    model.gameObject.SetActive(false);
                }
                if (holder.transform.childCount == 0)
                    return;
                string prefabPath = $"{paths.ModelPrefabsFolder}/{id}.prefab";
                if (PrefabUtility.SaveAsPrefabAsset(holder, prefabPath) == null)
                    throw new InvalidOperationException($"No se pudo guardar {prefabPath}.");
            }
            finally { Object.DestroyImmediate(holder); }
        }

        static Material[] LoadOrCreateEpochMaterials(string folder, Shader shader, PaseoEpoch epoch, string id)
        {
            if (Directory.Exists(folder))
            {
                var existing = AssetDatabase.FindAssets("t:Material", new[] { folder })
                    .Select(AssetDatabase.GUIDToAssetPath)
                    .OrderBy(p => p, StringComparer.Ordinal)
                    .Select(AssetDatabase.LoadAssetAtPath<Material>)
                    .Where(m => m != null && m.shader == shader)
                    .ToArray();
                if (existing.Length > 0)
                {
                    // Use the importer order so submesh slots always match modelo.json.
                    var mats = PaseoEpochModelImporter.CreateMaterials(shader, epoch, id);
                    try
                    {
                        var byName = existing.ToDictionary(m => m.name, m => m, StringComparer.Ordinal);
                        if (mats.All(m => byName.ContainsKey(m.name)))
                        {
                            var ordered = mats.Select(m => byName[m.name]).ToArray();
                            return ordered;
                        }
                    }
                    finally { foreach (var m in mats) Object.DestroyImmediate(m); }
                }
            }
            // Fallback: create assets cleanly.
            foreach (var guid in AssetDatabase.FindAssets("t:Material", new[] { folder }).Where(_ => Directory.Exists(folder)))
                AssetDatabase.DeleteAsset(AssetDatabase.GUIDToAssetPath(guid));
            return PaseoBuildingModelBuilder.CreateEpochMaterials(folder, shader, epoch, id);
        }

        static Transform LoadOrBuildEpochModel(Transform parent, string id, PaseoEpoch epoch, Vector3 size, string folder, Material[] materials)
        {
            string assetPath = $"{folder}/{id}-{PaseoEpochs.Key(epoch)}.asset";
            var existingMesh = AssetDatabase.LoadAssetAtPath<Mesh>(assetPath);
            if (existingMesh != null && existingMesh.subMeshCount == materials.Length)
            {
                var go = new GameObject(PaseoEpochs.Key(epoch));
                go.transform.SetParent(parent, false);
                go.transform.localScale = size;
                go.AddComponent<MeshFilter>().sharedMesh = existingMesh;
                var renderer = go.AddComponent<MeshRenderer>();
                renderer.sharedMaterials = materials;
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                renderer.receiveShadows = false;
                renderer.lightProbeUsage = LightProbeUsage.Off;
                renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
                return go.transform;
            }
            if (existingMesh != null) AssetDatabase.DeleteAsset(assetPath);
            return PaseoBuildingModelBuilder.BuildEpoch(parent, id, epoch, size, folder, materials);
        }

        static void RemoveSceneModels(PaseoMapContent content)
        {
            var toDestroy = new HashSet<GameObject>();
            foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980 })
            {
                var own = content.OwnEpochModel(epoch);
                if (own != null) toDestroy.Add(own.gameObject);
                content.SetEpochModel(epoch, null);
            }
            if (content.BuildingModel != null) toDestroy.Add(content.BuildingModel.gameObject);
            content.SetBuildingModel(null, content.ModelStyle);
            foreach (var go in toDestroy)
                Object.DestroyImmediate(go);
        }

        // ---------------------------------------------------------------- validate

        [MenuItem("AncoRA/Paseo/Validar escena")]
        public static void Validate() => ValidateCore(Real);

        internal static void ValidateCore(PaseoPaths paths)
        {
            var errors = new List<string>();
            var warnings = new List<string>();
            var scene = EditorSceneManager.OpenScene(paths.Scene);
            var all = scene.GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<Transform>(true)).ToArray();

            foreach (var t in all)
            {
                int missing = GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject);
                if (missing > 0) errors.Add($"{t.name}: {missing} componente(s) sin script.");
                if (t.name.StartsWith("XR Map ", StringComparison.Ordinal) || t.name is "ImmersalSDK" or "ImmersalSession" or "PaseoLocalization")
                    errors.Add($"Objeto legado prohibido en escena: {t.name}.");
            }

            if (Object.FindAnyObjectByType<CampusOfflineTour>() == null)
                errors.Add("Falta CampusOfflineTour en la escena.");
            if (Object.FindAnyObjectByType<CampusOfflineUi>() == null)
                errors.Add("Falta CampusOfflineUi en la escena.");
            if (PlayerSettings.defaultInterfaceOrientation != UIOrientation.AutoRotation)
                errors.Add("La orientación de Android debe ser AutoRotation.");

            var panel = AssetDatabase.LoadAssetAtPath<PanelSettings>(UiPanelSettings);
            if (panel == null) errors.Add($"Falta {UiPanelSettings}.");
            else if (panel.scaleMode != PanelScaleMode.ScaleWithScreenSize || panel.referenceResolution != new Vector2Int(390, 390) ||
                     panel.screenMatchMode != PanelScreenMatchMode.Expand)
                errors.Add("PaseoPanel.asset debe usar ScaleWithScreenSize 390x390 Expand.");

            var pbrShader = Shader.Find(PaseoBuildingModelBuilder.PbrShaderName);
            if (pbrShader == null || ShaderUtil.ShaderHasError(pbrShader))
                errors.Add("El shader AncoRA/Paseo/EdificioPBR falta o tiene errores.");

            foreach (string dep in AssetDatabase.GetDependencies(paths.Scene))
                if (dep.Contains("immersal", StringComparison.OrdinalIgnoreCase) || dep.EndsWith(".bytes", StringComparison.OrdinalIgnoreCase))
                    errors.Add($"Dependencia prohibida en escena: {dep}.");

            var tour = LoadTour(paths, out var dataErrors, out var dataWarnings);
            errors.AddRange(dataErrors);
            warnings.AddRange(dataWarnings);

            foreach (var pair in tour)
            {
                if (string.IsNullOrWhiteSpace(pair.Value.modelo)) continue;
                string prefabPath = $"{paths.ModelPrefabsFolder}/{pair.Key}.prefab";
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
                if (prefab == null)
                    errors.Add($"Falta prefab {prefabPath}.");
                else
                {
                    foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980, PaseoEpoch.Y2000 })
                    {
                        var child = prefab.transform.Find(PaseoEpochs.Key(epoch));
                        if (child == null)
                            errors.Add($"Prefab {pair.Key} no tiene época {PaseoEpochs.Key(epoch)}.");
                        else if (child.TryGetComponent<MeshRenderer>(out var r) && !PaseoMapContent.HasAuthoredPbr(r))
                            warnings.Add($"Prefab {pair.Key}/{PaseoEpochs.Key(epoch)} no usa EdificioPBR.");
                    }
                }
            }

            foreach (string w in warnings) Debug.LogWarning($"{Tag} AVISO: {w}");
            if (errors.Count > 0)
                throw new InvalidOperationException("Validación con errores:\n" + string.Join("\n", errors));
            Debug.Log($"{Tag} Validación OK: 0 errores, {warnings.Count} aviso(s).");
        }

        // ---------------------------------------------------------------- settings helpers

        internal static PanelSettings LoadOrCreatePanelSettings()
        {
            var settings = AssetDatabase.LoadAssetAtPath<PanelSettings>(UiPanelSettings);
            if (settings == null)
            {
                Directory.CreateDirectory(UiFolder);
                settings = ScriptableObject.CreateInstance<PanelSettings>();
                AssetDatabase.CreateAsset(settings, UiPanelSettings);
            }
            settings.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            settings.referenceResolution = new Vector2Int(390, 390);
            settings.screenMatchMode = PanelScreenMatchMode.Expand;
            settings.themeStyleSheet = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>(UiTheme);
            EditorUtility.SetDirty(settings);
            return settings;
        }

        internal static void EnsureAndroidSettings()
        {
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToPortrait = true;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
        }

        static void ConfigureBoxDepth(params Material[] materials)
        {
            foreach (var material in materials)
            {
                if (material == null || !material.HasProperty("_UseRealDepth") || !material.HasProperty("_ZTest")) continue;
                material.SetFloat("_ZTest", (float)CompareFunction.LessEqual);
                material.SetFloat("_UseRealDepth", 1f);
                EditorUtility.SetDirty(material);
            }
        }

        static Material EnsureMaterial(string path, Shader shader)
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat != null) return mat;
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, path);
            return mat;
        }

        static Shader LoadRequiredShader(string path)
        {
            var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
            if (shader == null || ShaderUtil.ShaderHasError(shader))
                throw new InvalidOperationException($"Shader inválido o ausente: {path}");
            return shader;
        }

        static T GetOrAdd<T>(GameObject owner) where T : Component =>
            owner.TryGetComponent<T>(out var value) ? value : owner.AddComponent<T>();
    }
}
#endif
