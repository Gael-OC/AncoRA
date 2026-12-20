#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;
using AncorRA.AR;
using Object = UnityEngine.Object;

namespace AncorRA.Editor
{
    /// <summary>
    /// Renders the public screens (welcome, camera in each state, help, info sheet) to PNG files in <c>Logs/ui-preview</c> at
    /// a 1080 × 2400 phone screen in both orientations, scaled by PaseoPanel.asset as on the phone, so a design change can be reviewed without a phone. The views are built
    /// with the real classes and style sheet in a runtime panel that draws into a RenderTexture; the camera behind them is a
    /// flat mock, or the photos Logs/ui-preview/fondo-vertical.jpg and fondo-horizontal.jpg when they are there. Needs a graphics device: run Unity in batch mode WITHOUT <c>-nographics</c>:
    /// <c>Unity.exe -batchmode -projectPath … -executeMethod AncorRA.Editor.PaseoUiPreview.RenderAll -quit</c>.
    /// </summary>
    public static class PaseoUiPreview
    {
        const string OutFolder = "Logs/ui-preview";
        const string PanelPath = "Assets/AncoRA/Paseo/_Ui/PaseoPanel.asset";
        const string SheetPath = "Assets/AncoRA/Paseo/_Ui/Paseo.uss";
        const string RegularFontPath = "Assets/AncoRA/Paseo/_Ui/Fuentes/Inter-Regular.ttf";
        const string StrongFontPath = "Assets/AncoRA/Paseo/_Ui/Fuentes/Inter-SemiBold.ttf";
        const string Tag = "[AncoRA Paseo]";

        sealed class Shot
        {
            public string Name;
            public Action<VisualElement, bool> Build;
        }

        // Optional photos of the campus behind the camera screens (not in Git): Logs/ui-preview/fondo-vertical.jpg / -horizontal.jpg.
        static readonly Dictionary<bool, Texture2D> Photos = new();
        // Animated elements made by the shot, stepped between the pumps so they are drawn as they look after a moment.
        static readonly List<Action<float>> Steppers = new();

        [MenuItem("AncoRA/Paseo/Vista previa de la interfaz (PNG)")]
        public static void RenderAll()
        {
            Directory.CreateDirectory(OutFolder);
            var panelAsset = AssetDatabase.LoadAssetAtPath<PanelSettings>(PanelPath);
            var sheet = AssetDatabase.LoadAssetAtPath<StyleSheet>(SheetPath);
            var regular = AssetDatabase.LoadAssetAtPath<Font>(RegularFontPath);
            var strong = AssetDatabase.LoadAssetAtPath<Font>(StrongFontPath);
            if (panelAsset == null || sheet == null || regular == null || strong == null)
                throw new InvalidOperationException("Faltan el panel, la hoja de estilos o las fuentes de la interfaz.");
            if (SystemInfo.graphicsDeviceType == UnityEngine.Rendering.GraphicsDeviceType.Null)
                throw new InvalidOperationException("Sin dispositivo gráfico: correr Unity sin -nographics.");

            int written = 0;
            // A common phone screen in pixels (1080 × 2400), in both orientations; the panel scales it as on the phone.
            foreach (var size in new[] { new Vector2Int(1080, 2400), new Vector2Int(2400, 1080) })
            {
                bool landscape = size.x > size.y;
                foreach (var shot in Shots())
                {
                    string path = Path.Combine(OutFolder, $"{shot.Name}-{(landscape ? "horizontal" : "vertical")}.png");
                    if (Render(panelAsset, sheet, regular, strong, size, landscape, shot, path))
                        written++;
                }
            }
            foreach (var photo in Photos.Values)
                if (photo != null)
                    Object.DestroyImmediate(photo);
            Photos.Clear();
            Debug.Log($"{Tag} VISTA_PREVIA {written} imágenes en {Path.GetFullPath(OutFolder)}");
        }

        static IEnumerable<Shot> Shots()
        {
            yield return new Shot { Name = "01-bienvenida", Build = (root, landscape) => AddWelcome(root, landscape, error: false) };
            yield return new Shot { Name = "02-bienvenida-camara-denegada", Build = (root, landscape) => AddWelcome(root, landscape, error: true) };
            yield return new Shot { Name = "03-camara-busca", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle), PaseoEpoch.Actualidad) };
            yield return new Shot { Name = "04-camara-reconociendo", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Building("Teología", hasInfo: true, confirmed: false), PaseoEpoch.Actualidad) };
            yield return new Shot { Name = "05-camara-ubicado-hoy", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Building("Ciencias Básicas", hasInfo: true), PaseoEpoch.Actualidad) };
            yield return new Shot { Name = "06-camara-ubicado-1950", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Building("Ciencias Básicas", hasInfo: true), PaseoEpoch.Y1950, flash: true) };
            yield return new Shot { Name = "07-camara-sin-ficha", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Building("X1"), PaseoEpoch.Y1980) };
            yield return new Shot { Name = "08-camara-error", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.None, PaseoEpoch.Y1950, error: "Error: no se pudo iniciar la cámara.") };
            yield return new Shot { Name = "09-ayuda", Build = (root, landscape) => AddHelp(root, landscape) };
            yield return new Shot { Name = "10-ficha", Build = (root, landscape) => AddInfo(root, landscape, withPhoto: true) };
            yield return new Shot { Name = "11-ficha-sin-foto", Build = (root, landscape) => AddInfo(root, landscape, withPhoto: false) };
            yield return new Shot { Name = "12-camara-equipo", Build = (root, landscape) => AddCamera(root, landscape, PaseoCard.Building("Teología", hasInfo: true), PaseoEpoch.Y2000, team: true) };
            yield return new Shot { Name = "13-camara-bajando-ancla", Build = (root, landscape) =>
            {
                var camera = AddCamera(root, landscape, PaseoCard.Building("Teología", hasInfo: true), PaseoEpoch.Y2000);
                // The drawer out, already in place (its slide is a USS transition the still picture would catch halfway).
                camera.Gauge.Open();
                var drawer = camera.Root.Q("fondeo-cajon");
                drawer.style.translate = new Translate(0, 0);
                drawer.style.opacity = 1f;
                camera.Gauge.Tab.style.opacity = 0f;
                var bar = camera.Root.Q(className: "paseo-bottom");
                if (landscape)
                    bar.style.right = 150f;
                else
                    bar.style.opacity = 0f;
                Steppers.Add(_ => camera.Gauge.Hold(PaseoFondeo.DepthOfYear(1963)));
            } };
            yield return new Shot { Name = "14-camara-se-perdio", Build = (root, landscape) =>
            {
                var camera = AddCamera(root, landscape, PaseoCard.Building("Teología", hasInfo: true), PaseoEpoch.Y1980);
                bool lost = false;
                Steppers.Add(_ =>
                {
                    if (lost) return;
                    lost = true;
                    camera.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
                });
            } };
        }

        static bool Render(PanelSettings template, StyleSheet sheet, Font regular, Font strong, Vector2Int size, bool landscape, Shot shot, string path)
        {
            var settings = Object.Instantiate(template);
            var texture = new RenderTexture(size.x, size.y, 24, RenderTextureFormat.ARGB32);
            var host = new GameObject("PaseoUiPreview") { hideFlags = HideFlags.HideAndDontSave };
            try
            {
                texture.Create();
                settings.targetTexture = texture;
                // The panel keeps the scale mode of PaseoPanel.asset, so the preview shows the size the phone shows.
                settings.clearColor = true;
                settings.colorClearValue = new Color(0.18f, 0.2f, 0.22f, 1f);
                var document = host.AddComponent<UIDocument>();
                document.panelSettings = settings;
                var root = document.rootVisualElement;
                root.styleSheets.Add(sheet);
                root.AddToClassList("paseo-root");
                PaseoOrientation.Apply(root, size.x, size.y);
                Pump(root.panel);
                PaseoOrientation.Apply(root, root.layout.width, root.layout.height);
                Steppers.Clear();
                shot.Build(root, landscape);
                PaseoUiKit.ApplyFonts(root, regular, strong);
                for (int i = 0; i < 4; i++)
                    Pump(root.panel);
                // Let the animations run ~0.6 s (the anchor settles, bubbles rise), then draw again.
                for (int i = 0; i < 18; i++)
                {
                    foreach (var step in Steppers)
                        step(1f / 30f);
                    foreach (var gauge in root.Query(name: "fondeo").ToList())
                        StepGauge(gauge, 1f / 30f);
                    foreach (var welcome in root.Query(name: "bienvenida").ToList())
                        StepWelcome(welcome, 1f / 30f);
                    Pump(root.panel);
                }

                if (shot.Name.StartsWith("01"))
                    Debug.Log($"{Tag} VISTA_PREVIA {size.x}x{size.y} px = {root.layout.width:F0}x{root.layout.height:F0} puntos");
                var previous = RenderTexture.active;
                RenderTexture.active = texture;
                var image = new Texture2D(texture.width, texture.height, TextureFormat.RGBA32, false);
                image.ReadPixels(new Rect(0, 0, texture.width, texture.height), 0, 0);
                image.Apply();
                RenderTexture.active = previous;
                File.WriteAllBytes(path, image.EncodeToPNG());
                Object.DestroyImmediate(image);
                return true;
            }
            catch (Exception e)
            {
                Debug.LogError($"{Tag} VISTA_PREVIA falló en {shot.Name}: {e}");
                return false;
            }
            finally
            {
                Object.DestroyImmediate(host);
                texture.Release();
                Object.DestroyImmediate(texture);
                Object.DestroyImmediate(settings);
            }
        }

        // Unity updates and repaints runtime panels from the player loop; here, with no loop, the same calls are made by hand.
        static MethodInfo update, repaintPanel, renderPanel;

        static void Pump(IPanel panel)
        {
            var type = Type.GetType("UnityEngine.UIElements.UIElementsRuntimeUtility, UnityEngine.UIElementsModule");
            if (type == null)
                throw new InvalidOperationException("No se encontró UIElementsRuntimeUtility.");
            const BindingFlags flags = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
            update ??= FindMethod(type, "UpdatePanels", flags);
            repaintPanel ??= FindMethod(type, "RepaintPanel", flags);
            renderPanel ??= FindMethod(type, "RenderPanel", flags);
            update?.Invoke(null, null);
            repaintPanel?.Invoke(null, new object[] { panel });
            renderPanel?.Invoke(null, new object[] { panel, true });
        }

        static MethodInfo FindMethod(Type type, string name, BindingFlags flags)
        {
            foreach (var m in type.GetMethods(flags))
                if (m.Name == name)
                    return m;
            return null;
        }

        static object[] DefaultArguments(MethodInfo method)
        {
            var parameters = method.GetParameters();
            var values = new object[parameters.Length];
            for (int i = 0; i < values.Length; i++)
                values[i] = parameters[i].HasDefaultValue ? parameters[i].DefaultValue
                    : parameters[i].ParameterType.IsValueType ? Activator.CreateInstance(parameters[i].ParameterType) : null;
            return values;
        }

        // The views keep their controller in a closure; the preview reaches it through userData set by AddCamera / AddWelcome.
        static void StepGauge(VisualElement element, float dt) => (element.userData as PaseoAnchorGauge)?.Step(dt);

        static void StepWelcome(VisualElement element, float dt) => (element.userData as PaseoWelcomeView)?.Step(dt);

        static Texture2D Photo(bool landscape)
        {
            if (Photos.TryGetValue(landscape, out var cached))
                return cached;
            string path = Path.Combine(OutFolder, landscape ? "fondo-horizontal.jpg" : "fondo-vertical.jpg");
            Texture2D photo = null;
            if (File.Exists(path))
            {
                photo = new Texture2D(2, 2) { hideFlags = HideFlags.HideAndDontSave };
                if (!photo.LoadImage(File.ReadAllBytes(path)))
                {
                    Object.DestroyImmediate(photo);
                    photo = null;
                }
            }
            Photos[landscape] = photo;
            return photo;
        }

        static VisualElement Backdrop(VisualElement root, bool landscape = false)
        {
            var photo = Photo(landscape);
            if (photo != null)
            {
                var picture = new VisualElement { pickingMode = PickingMode.Ignore };
                picture.style.position = Position.Absolute;
                picture.style.left = picture.style.top = picture.style.right = picture.style.bottom = 0;
                picture.style.backgroundImage = photo;
                picture.style.backgroundSize = new BackgroundSize(BackgroundSizeType.Cover);
                root.Add(picture);
                return picture;
            }
            // Flat mock of the camera: sky, a pale building, ground.
            var sky = new VisualElement { pickingMode = PickingMode.Ignore };
            sky.style.position = Position.Absolute;
            sky.style.left = sky.style.top = sky.style.right = sky.style.bottom = 0;
            sky.style.backgroundColor = (Color)new Color32(120, 150, 180, 255);
            root.Add(sky);
            var building = new VisualElement { pickingMode = PickingMode.Ignore };
            building.style.position = Position.Absolute;
            building.style.left = new Length(18, LengthUnit.Percent);
            building.style.right = new Length(18, LengthUnit.Percent);
            building.style.top = new Length(30, LengthUnit.Percent);
            building.style.bottom = new Length(36, LengthUnit.Percent);
            building.style.backgroundColor = (Color)new Color32(214, 204, 188, 255);
            root.Add(building);
            var ground = new VisualElement { pickingMode = PickingMode.Ignore };
            ground.style.position = Position.Absolute;
            ground.style.left = ground.style.right = ground.style.bottom = 0;
            ground.style.height = new Length(36, LengthUnit.Percent);
            ground.style.backgroundColor = (Color)new Color32(96, 104, 92, 255);
            root.Add(ground);
            return sky;
        }

        static VisualElement Safe(VisualElement root, bool landscape)
        {
            var safe = new VisualElement { name = "area-segura", pickingMode = PickingMode.Ignore };
            safe.AddToClassList("paseo-safe");
            // A notch and a gesture bar, roughly: top 24 / bottom 16 in portrait, 24 on each side in landscape.
            safe.style.left = landscape ? 48 : 0;
            safe.style.right = landscape ? 24 : 0;
            safe.style.top = landscape ? 0 : 24;
            safe.style.bottom = landscape ? 8 : 16;
            root.Add(safe);
            return safe;
        }

        static void AddWelcome(VisualElement root, bool landscape, bool error)
        {
            Backdrop(root);
            var welcome = new PaseoWelcomeView();
            welcome.Root.userData = welcome;
            if (landscape)
                welcome.SetSafeInsets(48, 0, 24, 8);
            else
                welcome.SetSafeInsets(0, 24, 0, 16);
            if (error)
                welcome.ShowError("Sin la cámara la app no puede funcionar. Vuelve a tocar Comenzar, o actívala en Ajustes > Apps > AncoRA Paseo > Permisos.");
            root.Add(welcome.Root);
        }

        static PaseoCameraView AddCamera(VisualElement root, bool landscape, PaseoCard card, PaseoEpoch epoch, string error = null,
            bool team = false, bool flash = false)
        {
            Backdrop(root, landscape);
            var safe = Safe(root, landscape);
            var camera = new PaseoCameraView(team);
            camera.Gauge.Root.userData = camera.Gauge;
            camera.SetEpoch(epoch);
            camera.SetStatus(error ?? "Buscando edificios", error != null ? PaseoStatusLevel.Error : PaseoStatusLevel.Waiting);
            camera.SetCard(card);
            if (flash)
            {
                camera.FlashEpoch(epoch);
                camera.Root.Q("epoca-anuncio").style.opacity = 1;
                camera.Root.Q("epoca-anuncio").style.scale = new Scale(Vector3.one);
            }
            // The card enters with a short transition; show it already in place.
            camera.Root.Q("panel").RemoveFromClassList(PaseoCameraView.EnteringClass);
            // Like the app: the camera covers the whole screen under the safe area, and keeps its content inside it.
            root.Insert(root.IndexOf(safe), camera.Root);
            if (landscape)
                camera.SetSafeInsets(48, 0, 24, 8);
            else
                camera.SetSafeInsets(0, 24, 0, 16);
            return camera;
        }

        static void AddHelp(VisualElement root, bool landscape)
        {
            AddCamera(root, landscape, PaseoCard.Building("Ciencias Básicas", hasInfo: true), PaseoEpoch.Actualidad);
            var help = new PaseoHelpView();
            help.Show();
            if (landscape)
                help.SetSafeInsets(48, 0, 24, 8);
            else
                help.SetSafeInsets(0, 24, 0, 16);
            root.Add(help.Root);
        }

        static void AddInfo(VisualElement root, bool landscape, bool withPhoto)
        {
            var camera = AddCamera(root, landscape, PaseoCard.Building("Ciencias Básicas", hasInfo: true), PaseoEpoch.Actualidad);
            var safe = root.Q("area-segura");
            var info = new PaseoBuildingInfoView();
            Texture2D photo = null;
            if (withPhoto)
            {
                photo = new Texture2D(64, 64) { hideFlags = HideFlags.HideAndDontSave };
                for (int y = 0; y < 64; y++)
                    for (int x = 0; x < 64; x++)
                        photo.SetPixel(x, y, Color.Lerp(new Color32(150, 170, 190, 255), new Color32(190, 170, 140, 255), (x + y) / 128f));
                photo.Apply();
            }
            info.Show("Ciencias Básicas", "1958",
                "Edificio de aulas y laboratorios de la Escuela de Ingeniería. Texto de ejemplo para revisar cómo se ve una descripción larga en la hoja, con varias líneas de lectura y el botón para volver a la cámara siempre a la vista.",
                photo);
            safe.Add(info.Root);
        }
    }
}
#endif
