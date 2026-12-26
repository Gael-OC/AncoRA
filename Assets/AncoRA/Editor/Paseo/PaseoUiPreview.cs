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
    /// Renders every screen of design «Enlozado» to PNG files in <c>Logs/ui-preview</c>, scaled as on a phone
    /// (PaseoScreen.Scale), upright and lying down, so a change can be reviewed without a phone: all of them on the team's
    /// phone and the main ones on a small phone and a tablet. The views are the real classes and style sheet in a runtime
    /// panel that draws into a RenderTexture; the camera behind them is a flat mock, or the photos
    /// Logs/ui-preview/fondo-vertical.jpg and fondo-horizontal.jpg when they are there. Needs a graphics device: run Unity
    /// in batch mode WITHOUT <c>-nographics</c>:
    /// <c>Unity -batchmode -projectPath … -executeMethod AncorRA.Editor.PaseoUiPreview.RenderAll -quit</c>.
    /// </summary>
    public static class PaseoUiPreview
    {
        const string OutFolder = "Logs/ui-preview";
        const string PanelPath = "Assets/AncoRA/Paseo/_Ui/PaseoPanel.asset";
        const string SheetPath = "Assets/AncoRA/Paseo/_Ui/Paseo.uss";
        const string Tag = "[AncoRA Paseo]";

        /// <summary>A screen in pixels (upright) with its Android dp density.</summary>
        readonly struct Device
        {
            public readonly string Name;
            public readonly int Width, Height;
            public readonly float Density;
            public readonly bool Everything;
            // Height of the camera cut-out in pixels: the only inset a full-screen app gets.
            public readonly int Cutout;
            // Radius of the rounded corners in pixels: painted black over the picture to see what would fall in the curve.
            public readonly int Corner;

            public Device(string name, int width, int height, float density, bool everything, int cutout, int corner)
            {
                Name = name;
                Width = width;
                Height = height;
                Density = density;
                Everything = everything;
                Cutout = cutout;
                Corner = corner;
            }
        }

        static readonly Device[] Devices =
        {
            // The team's Xiaomi 15T (as it reports itself), a small square-cornered phone and a tablet.
            new("telefono", 1280, 2772, 3.25f, true, 152, 156),
            new("chico", 720, 1280, 2f, false, 0, 0),
            new("tablet", 1600, 2560, 2f, false, 0, 32)
        };

        sealed class Shot
        {
            public string Name;
            public bool Main;
            public Action<VisualElement, PaseoScreen> Build;
        }

        // Stand-ins a shot needs in the hierarchy; destroyed after it is drawn.
        static readonly List<GameObject> Holders = new();
        // Optional photos of the campus behind the camera screens (not in Git).
        static readonly Dictionary<bool, Texture2D> Photos = new();

        [MenuItem("AncoRA/Paseo/Vista previa de la interfaz (PNG)")]
        public static void RenderAll()
        {
            // The pictures are still: anything fading would be caught half way.
            PaseoUiKit.Animate = false;
            Directory.CreateDirectory(OutFolder);
            foreach (var old in Directory.GetFiles(OutFolder, "*.png"))
                File.Delete(old);
            var panelAsset = AssetDatabase.LoadAssetAtPath<PanelSettings>(PanelPath);
            var sheet = AssetDatabase.LoadAssetAtPath<StyleSheet>(SheetPath);
            if (panelAsset == null || sheet == null)
                throw new InvalidOperationException("Faltan el panel o la hoja de estilos de la interfaz.");
            if (SystemInfo.graphicsDeviceType == UnityEngine.Rendering.GraphicsDeviceType.Null)
                throw new InvalidOperationException("Sin dispositivo gráfico: correr Unity sin -nographics.");

            int written = 0, expected = 0;
            foreach (var device in Devices)
                foreach (bool land in new[] { false, true })
                    foreach (var shot in Shots())
                    {
                        if (!device.Everything && !shot.Main)
                            continue;
                        expected++;
                        var size = land ? new Vector2Int(device.Height, device.Width) : new Vector2Int(device.Width, device.Height);
                        string path = Path.Combine(OutFolder,
                            $"{device.Name}-{shot.Name}-{(land ? "horizontal" : "vertical")}.png");
                        if (Render(panelAsset, sheet, size, device, shot, path))
                            written++;
                    }
            foreach (var photo in Photos.Values)
                if (photo != null)
                    Object.DestroyImmediate(photo);
            Photos.Clear();
            Debug.Log($"{Tag} VISTA_PREVIA {written} de {expected} imágenes en {Path.GetFullPath(OutFolder)}");
        }

        static Shot Make(string name, Action<VisualElement, PaseoScreen> build, bool main = false) =>
            new() { Name = name, Build = build, Main = main };

        static IEnumerable<Shot> Shots()
        {
            yield return Make("01-inicio", (r, s) => Arrival(r, s, PaseoArrivalPage.Home), true);
            yield return Make("02-permisos", (r, s) => Arrival(r, s, PaseoArrivalPage.Permissions), true);
            yield return Make("03-sin-camara", (r, s) => Arrival(r, s, PaseoArrivalPage.Denied), true);
            yield return Make("04-preparando", (r, s) => Arrival(r, s, PaseoArrivalPage.Preparing));
            yield return Make("04b-falta-instalar", (r, s) => Arrival(r, s, PaseoArrivalPage.Install));
            yield return Make("05-sin-arcore", (r, s) => Arrival(r, s, PaseoArrivalPage.Unsupported));
            yield return Make("06-no-se-pudo", (r, s) => Arrival(r, s, PaseoArrivalPage.Failed));
            yield return Make("10-buscando", (r, s) => Camera(r, s, PaseoGuideState.Searching), true);
            yield return Make("11-no-aparece", (r, s) => Camera(r, s, PaseoGuideState.TakingLong), true);
            yield return Make("12-levanta", (r, s) => Camera(r, s, PaseoGuideState.LookUp));
            yield return Make("13-reconociendo", (r, s) => Camera(r, s, PaseoGuideState.Recognizing));
            yield return Make("14-lo-reconocimos", (r, s) => Camera(r, s, PaseoGuideState.Found));
            yield return Make("15-ubicado-pista", (r, s) => Camera(r, s, PaseoGuideState.Located).SetHint(true), true);
            yield return Make("17-tren-girar", (r, s) => Train(r, s, new Vector2(s.Width * 0.88f, s.Height * 0.58f), 0f, true), true);
            yield return Make("18-tren-apuntando", (r, s) => Train(r, s, new Vector2(s.Width * 0.5f, s.Height * 0.5f), 0.6f, false));
            yield return Make("18b-tren-llamar", (r, s) => Train(r, s, new Vector2(s.Width * 0.6f, s.Height * 0.5f), 0f, false));
            yield return Make("16-dos-edificios", (r, s) =>
            {
                var camera = Camera(r, s, PaseoGuideState.Located, "Teología");
                camera.SetTags(new[]
                {
                    new PaseoTag("X1", "X1", new Vector2(s.Width * 0.2f, s.Height * 0.42f)),
                    new PaseoTag("CienciasBasicas", "Ciencias Básicas", new Vector2(s.Width * 0.72f, s.Height * 0.34f))
                });
            });
            yield return Make("17-elegir-ano", (r, s) => Camera(r, s, PaseoGuideState.Located).OpenChooser(), true);
            yield return Make("18-viajando", (r, s) =>
            {
                var camera = Camera(r, s, PaseoGuideState.Located);
                camera.SetEpoch(PaseoEpoch.Y1950);
                camera.Travel(PaseoEpoch.Actualidad, PaseoEpoch.Y1950, 2f);
                System.Threading.Thread.Sleep(1100);
                camera.Tick();
            });
            yield return Make("19-en-1950", (r, s) => Camera(r, s, PaseoGuideState.Located).SetEpoch(PaseoEpoch.Y1950), true);
            yield return Make("20-alejate", (r, s) => Camera(r, s, PaseoGuideState.StepBack));
            yield return Make("21-fuera-de-vista", (r, s) => Camera(r, s, PaseoGuideState.OffScreen), true);
            yield return Make("21b-fuera-izquierda", (r, s) => Camera(r, s, PaseoGuideState.Located).Show(PaseoGuideState.OffScreen, "Teología", -1));
            yield return Make("21c-fuera-arriba", (r, s) => Camera(r, s, PaseoGuideState.Located).Show(PaseoGuideState.OffScreen, "Teología", 0));
            yield return Make("24-sin-historia", (r, s) => Camera(r, s, PaseoGuideState.Located, "EIC").SetHistoryAvailable(false));
            yield return Make("22-se-perdio", (r, s) => Camera(r, s, PaseoGuideState.Lost));
            yield return Make("23-sin-ubicacion", (r, s) =>
                Camera(r, s, PaseoGuideState.Searching).Toast("Sin ubicación: puede tardar un poco más.", 600f));
            yield return Make("30-ayuda", (r, s) => Sheet(r, s).ShowHelp(), true);
            yield return Make("31-donde-mirar", (r, s) => Sheet(r, s).ShowMap(Plan()), true);
            yield return Make("32-historia", (r, s) => History(r, s, "CienciasBasicas"), true);
            yield return Make("32b-historia-eic", (r, s) => History(r, s, "EIC"));
            yield return Make("33-salir", (r, s) => Sheet(r, s).ShowLeave());
            yield return Make("40-equipo-camara", (r, s) =>
            {
                Camera(r, s, PaseoGuideState.Searching);
                Team(r, s, "Pocas coincidencias · 12 de 24", false);
            });
            yield return Make("41-equipo-panel", (r, s) =>
            {
                Camera(r, s, PaseoGuideState.Located).SetSuppressed(true);
                Team(r, s, "Ubicado · Ciencias Básicas", true).Open();
            }, true);
            yield return Make("42-diagnostico", (r, s) =>
            {
                Camera(r, s, PaseoGuideState.Located).SetSuppressed(true);
                var team = Team(r, s, "Ubicado · Ciencias Básicas", true);
                team.SetDiagnostics(new (string, string, string)[]
                {
                    ("Último intento", "Candidata", "Ciencias Básicas"), ("Último intento", "Coinciden", "58 de 112"),
                    ("Último intento", "Confianza", "0,41"), ("Último intento", "Inclinación", "1,2°"),
                    ("Tiempos (ms)", "Captura · XFeat", "12 · 85"), ("Tiempos (ms)", "Intento", "190"),
                    ("Teléfono", "Cuadros por segundo", "30")
                });
                team.OpenDiagnostics();
            });
            yield return Make("43-grabando", (r, s) =>
            {
                Camera(r, s, PaseoGuideState.Located);
                var team = Team(r, s, "Ubicado", true);
                team.Refresh(new PaseoTeamStatus { Recording = true, Photos = 24, ElapsedSeconds = 83, Confirmed = true });
            });
            yield return Make("44-calibrar", Calibration, true);
        }

        // The box calibration only opens on the campus. It is internal to the app and, to be drawn, needs no more than
        // the buildings' names, so it is built here by reflection with stand-ins.
        static void Calibration(VisualElement root, PaseoScreen screen)
        {
            var camera = Camera(root, screen, PaseoGuideState.Located);
            camera.SetSuppressed(true);
            var holder = Holder();
            var tour = holder.AddComponent<CampusOfflineTour>();
            var buildings = new List<PaseoMapContent>();
            foreach (var block in Plan())
            {
                var building = Holder().AddComponent<PaseoMapContent>();
                building.Configure(Array.Empty<int>(), 0, block.Name, block.Name, "", null);
                buildings.Add(building);
            }
            tour.Configure(holder.transform, holder.transform, holder.AddComponent<Camera>(), null, buildings.ToArray(),
                null, null, null);
            var type = typeof(CampusOfflineTour).Assembly.GetType("AncorRA.AR.CampusCalibrationPanel", true);
            var panel = Activator.CreateInstance(type, tour, camera);
            type.GetMethod("Arrange").Invoke(panel, new object[] { screen });
            var view = (VisualElement)type.GetProperty("Root").GetValue(panel);
            view.Q<Label>(className: "calib-pick__name").text = "Ciencias Básicas";
            view.Q<Label>(className: "dock__sub").text = "19,90 × 8,40 × 10,70 m · 216°";
            PaseoUiKit.SetHidden(view, false);
            root.Add(view);
        }

        static GameObject Holder()
        {
            var holder = new GameObject("PaseoUiPreviewStandIn") { hideFlags = HideFlags.HideAndDontSave };
            Holders.Add(holder);
            return holder;
        }

        static void Arrival(VisualElement root, PaseoScreen screen, PaseoArrivalPage page)
        {
            var view = new PaseoArrivalView();
            view.Arrange(screen);
            view.Show(page);
            root.Add(view.Root);
        }

        static void Train(VisualElement root, PaseoScreen screen, Vector2 at, float held, bool away)
        {
            Camera(root, screen, PaseoGuideState.Located).SetEpoch(PaseoEpoch.Y1950);
            var mark = new PaseoTrainMark();
            mark.AddTo(root);
            // The panel has to be laid out before the mark can be placed on it.
            void Place() => mark.Show(root.LocalToWorld(at), held, away ? Vector2.right : Vector2.zero, screen);
            root.schedule.Execute(Place);
            root.RegisterCallback<GeometryChangedEvent>(_ => Place());
        }

        static PaseoCameraView Camera(VisualElement root, PaseoScreen screen, PaseoGuideState state, string building = "Ciencias Básicas")
        {
            Backdrop(root, screen.Land);
            var view = new PaseoCameraView();
            root.Add(view.Root);
            view.Arrange(screen);
            view.SetEpoch(PaseoEpoch.Actualidad);
            view.SetHistoryAvailable(true);
            view.Show(state, state is PaseoGuideState.Searching or PaseoGuideState.TakingLong or PaseoGuideState.LookUp
                or PaseoGuideState.Recognizing or PaseoGuideState.Lost ? "" : building);
            return view;
        }

        static void RoundCorners(Texture2D image, int radius)
        {
            var black = new Color32(0, 0, 0, 255);
            for (int y = 0; y < radius; y++)
                for (int x = 0; x < radius; x++)
                {
                    float dx = radius - x - 0.5f, dy = radius - y - 0.5f;
                    if (dx * dx + dy * dy <= (float)radius * radius)
                        continue;
                    int right = image.width - 1 - x, top = image.height - 1 - y;
                    image.SetPixel(x, y, black);
                    image.SetPixel(right, y, black);
                    image.SetPixel(x, top, black);
                    image.SetPixel(right, top, black);
                }
        }

        static PaseoSheetView Sheet(VisualElement root, PaseoScreen screen)
        {
            Camera(root, screen, PaseoGuideState.Located).SetSuppressed(true);
            var sheet = new PaseoSheetView();
            root.Add(sheet.Root);
            sheet.Arrange(screen);
            return sheet;
        }

        // The text the visitor reads, as it stands in the building's file.
        static void History(VisualElement root, PaseoScreen screen, string id)
        {
            var config = PaseoConfig.Parse(File.ReadAllText($"Assets/AncoRA/Paseo/{id}/edificio.json"));
            Sheet(root, screen).ShowHistory(config.nombre, config.construido, config.descripcion, null);
        }

        static PaseoTeamView Team(VisualElement root, PaseoScreen screen, string headline, bool confirmed)
        {
            var team = new PaseoTeamView();
            root.Add(team.Root);
            team.Arrange(screen);
            team.Refresh(new PaseoTeamStatus
            {
                Confirmed = confirmed, CanRecord = confirmed, HasZip = true, CanCalibrate = true, HasReplay = true,
                HasFixture = true, HasOcclusion = true, Occlusion = 1, Headline = headline, Detail = "30 FPS · intento 190 ms"
            });
            return team;
        }

        // The four boxes the app shows, in the campus frame (east, north), as it reads them from the scene.
        public static IReadOnlyList<PaseoPlan.Block> Plan() => new[]
        {
            new PaseoPlan.Block("Teología", new Vector2(7.04f, -6.33f), new Vector2(23.24f, 10.92f), 303.16f),
            new PaseoPlan.Block("X1", new Vector2(-14.05f, 2.68f), new Vector2(27.16f, 9.1f), 123.25f),
            new PaseoPlan.Block("Ciencias Básicas", new Vector2(22.17f, 17.4f), new Vector2(19.9f, 9.15f), 213.43f),
            new PaseoPlan.Block("EIC", new Vector2(-17.02f, -39.73f), new Vector2(42.8f, 21.5f), 334.39f)
        };

        static bool Render(PanelSettings template, StyleSheet sheet, Vector2Int size, in Device device, Shot shot, string path)
        {
            var settings = Object.Instantiate(template);
            var texture = new RenderTexture(size.x, size.y, 24, RenderTextureFormat.ARGB32);
            var host = new GameObject("PaseoUiPreview") { hideFlags = HideFlags.HideAndDontSave };
            try
            {
                texture.Create();
                settings.targetTexture = texture;
                settings.scaleMode = PanelScaleMode.ConstantPixelSize;
                float scale = PaseoScreen.Scale(Mathf.Min(size.x, size.y), device.Density);
                settings.scale = scale;
                settings.clearColor = true;
                settings.colorClearValue = new Color(0.18f, 0.2f, 0.22f, 1f);
                var document = host.AddComponent<UIDocument>();
                document.panelSettings = settings;
                var root = document.rootVisualElement;
                root.styleSheets.Add(sheet);
                root.AddToClassList("paseo-root");
                Pump(root.panel);
                float width = size.x / scale, height = size.y / scale;
                float cutout = device.Cutout / scale;
                var screen = width > height
                    ? new PaseoScreen(width, height, cutout, 0f, 0f, 0f, device.Corner / scale)
                    : new PaseoScreen(width, height, 0f, cutout, 0f, 0f, device.Corner / scale);
                shot.Build(root, screen);
                for (int i = 0; i < 8; i++)
                    Pump(root.panel);

                if (shot.Name.StartsWith("01"))
                    Debug.Log($"{Tag} VISTA_PREVIA {size.x}x{size.y} px = {width:F0}x{height:F0} puntos");
                var previous = RenderTexture.active;
                RenderTexture.active = texture;
                var image = new Texture2D(texture.width, texture.height, TextureFormat.RGBA32, false);
                image.ReadPixels(new Rect(0, 0, texture.width, texture.height), 0, 0);
                RoundCorners(image, device.Corner);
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
                foreach (var holder in Holders)
                    Object.DestroyImmediate(holder);
                Holders.Clear();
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

        static Texture2D Photo(bool land)
        {
            if (Photos.TryGetValue(land, out var cached))
                return cached;
            string path = Path.Combine(OutFolder, land ? "fondo-horizontal.jpg" : "fondo-vertical.jpg");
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
            Photos[land] = photo;
            return photo;
        }

        static void Backdrop(VisualElement root, bool land)
        {
            VisualElement Block(Color colour)
            {
                var block = new VisualElement { pickingMode = PickingMode.Ignore };
                block.style.position = Position.Absolute;
                block.style.left = block.style.right = block.style.bottom = 0;
                block.style.backgroundColor = colour;
                root.Add(block);
                return block;
            }

            var photo = Photo(land);
            if (photo != null)
            {
                var picture = Block(Color.black);
                picture.style.top = 0;
                picture.style.backgroundImage = photo;
                picture.style.backgroundSize = new BackgroundSize(BackgroundSizeType.Cover);
                return;
            }
            // Flat mock of the camera: sky, a pale building, ground.
            Block(new Color32(120, 150, 180, 255)).style.top = 0;
            var building = Block(new Color32(214, 204, 188, 255));
            building.style.left = building.style.right = new Length(18, LengthUnit.Percent);
            building.style.top = new Length(30, LengthUnit.Percent);
            building.style.bottom = new Length(36, LengthUnit.Percent);
            Block(new Color32(96, 104, 92, 255)).style.height = new Length(36, LengthUnit.Percent);
        }
    }
}
#endif
