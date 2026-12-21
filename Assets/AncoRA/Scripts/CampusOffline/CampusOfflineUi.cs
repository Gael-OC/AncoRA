using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class CampusOfflineUi : MonoBehaviour
    {
        [SerializeField] CampusOfflineTour tour;
        [SerializeField] StyleSheet styleSheet;
        [SerializeField] Font regularFont, strongFont;
        PaseoCameraView cameraView;
        PaseoWelcomeView welcome;
        PaseoHelpView helpView;
        PaseoBuildingInfoView infoView;
        PaseoLabelsView labels;
        PaseoLabelItem[] items;
        VisualElement safe, developerPanel;
        Label diagnostic, calibrationMessage, walkMessage;
        CampusCalibrationPanel calibration;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        PaseoTrainEvent train;
#endif
        PaseoMapContent visibleBuilding;
        Button replay, live, fixture, calibrate, record, stopRecording, shareRecording;
        float nextPanelUpdate;
        PaseoPermissionFlow permissions;
        bool waitingForAnchor, askingPermissions, appFocused = true;
        float startRequestedAt;

        sealed class AndroidPermissionSystem : IPaseoPermissionSystem
        {
            public bool Has(string permission)
            {
#if UNITY_ANDROID && !UNITY_EDITOR
                return UnityEngine.Android.Permission.HasUserAuthorizedPermission(permission);
#else
                return true;
#endif
            }

            public void Request(params string[] requested)
            {
#if UNITY_ANDROID && !UNITY_EDITOR
                UnityEngine.Android.Permission.RequestUserPermissions(requested);
#endif
            }
        }

        public void Configure(CampusOfflineTour controller, StyleSheet sheet, Font regular, Font strong)
        {
            tour = controller;
            styleSheet = sheet;
            regularFont = regular;
            strongFont = strong;
        }

        void OnEnable()
        {
            var root = GetComponent<UIDocument>().rootVisualElement;
            if (styleSheet != null) root.styleSheets.Add(styleSheet);
            root.AddToClassList("paseo-root");
            root.pickingMode = PickingMode.Ignore;
            // The shared views follow the landscape rules of Paseo.uss through a class on the root.
            root.RegisterCallback<GeometryChangedEvent>(UpdateOrientation);
            labels = new PaseoLabelsView();
            items = new PaseoLabelItem[tour.Buildings.Length];
            root.Add(labels.Root);
            // The camera overlay covers the whole screen and keeps its own content to the safe area.
            cameraView = new PaseoCameraView();
            root.Add(cameraView.Root);
            safe = new VisualElement { pickingMode = PickingMode.Ignore };
            safe.AddToClassList("paseo-safe");
            root.Add(safe);
            infoView = new PaseoBuildingInfoView();
            infoView.CloseRequested += infoView.Hide;
            cameraView.InfoRequested += OpenInfo;
            safe.Add(infoView.Root);
            cameraView.HelpRequested += () => { if (!calibration.Active) helpView.Show(); };
            cameraView.SetEpoch(PaseoEpochs.Default);
            cameraView.EpochRequested += era =>
            {
                tour.SetEpoch(era);
                cameraView.SetEpoch(era);
                cameraView.FlashEpoch(era);
            };
            var dev = new Button(() =>
            {
                if (!calibration.Active) developerPanel.ToggleInClassList(PaseoUiKit.HiddenClass);
            }) { text = "Prueba" };
            dev.AddToClassList("paseo-park");
            dev.AddToClassList("campus-dev-shortcut");
            safe.Add(dev);
            stopRecording = new Button(() =>
            {
                tour.StopRecording();
                PaseoUiKit.SetHidden(developerPanel, false);
            }) { text = "Detener grabación" };
            stopRecording.AddToClassList("paseo-park");
            stopRecording.AddToClassList("campus-dev-shortcut");
            stopRecording.AddToClassList("campus-dev-shortcut--recording");
            PaseoUiKit.SetHidden(stopRecording, true);
            safe.Add(stopRecording);
            developerPanel = new ScrollView { name = "localizacion-offline" };
            developerPanel.AddToClassList("paseo-section");
            developerPanel.AddToClassList("campus-dev-panel");
            developerPanel.Add(PaseoUiKit.Text("Localización del campus", "paseo-section__title", true));
            diagnostic = PaseoUiKit.Text("", "paseo-sheet__hint");
            developerPanel.Add(diagnostic);
            var recordingControls = new VisualElement();
            recordingControls.AddToClassList("campus-dev-recording-row");
            record = Control("Grabar recorrido", () =>
            {
                if (tour.StartRecording()) PaseoUiKit.SetHidden(developerPanel, true);
            });
            shareRecording = Control("Compartir último ZIP", tour.ShareWalk);
            recordingControls.Add(record);
            recordingControls.Add(shareRecording);
            developerPanel.Add(recordingControls);
            walkMessage = PaseoUiKit.Text("", "paseo-sheet__hint");
            developerPanel.Add(walkMessage);
            developerPanel.Add(Control("Volver a localizar", () => { tour.ResumeLive(); tour.ResetSearch(); }));
            calibrate = Control("Calibrar cajas", () =>
            {
                if (calibration.Open(visibleBuilding)) PaseoUiKit.SetHidden(developerPanel, true);
                else calibrationMessage.text = "Localiza el campus en vivo para ajustar una caja.";
            });
            developerPanel.Add(calibrate);
            developerPanel.Add(Control("Exportar calibración", () => calibration.Export(calibrationMessage)));
            calibrationMessage = PaseoUiKit.Text("", "paseo-sheet__hint");
            developerPanel.Add(calibrationMessage);
            replay = Control("Reproducir siguiente pose", tour.ReplayNext);
            live = Control("Volver a cámara en vivo", tour.ResumeLive);
            fixture = Control("Procesar foto de prueba", tour.SolveFixture);
            developerPanel.Add(replay);
            developerPanel.Add(fixture);
            developerPanel.Add(live);
            PaseoUiKit.SetHidden(developerPanel, true);
            safe.Add(developerPanel);
            calibration = new CampusCalibrationPanel(tour, cameraView);
            safe.Add(calibration.Root);

            helpView = new PaseoHelpView();
            root.Add(helpView.Root);
            welcome = new PaseoWelcomeView();
            welcome.ShowMessage("La cámara localiza las fachadas sin conexión. La ubicación es opcional.");
            welcome.Started += OnStartPressed;
            if (tour.HasReplay)
            {
                var main = welcome.Root.Q("bienvenida-principal");
                var startButton = welcome.Root.Q<Button>("comenzar");
                var actions = new VisualElement { name = "bienvenida-acciones" };
                actions.AddToClassList("campus-welcome-actions");
                if (startButton != null)
                {
                    main.Remove(startButton);
                    actions.Add(startButton);
                }
                var replayStart = new Button(() => { welcome.Hide(); tour.ReplayNext(); }) { text = "Reproducir pose" };
                replayStart.name = "ver-pose-reproducida";
                replayStart.AddToClassList("paseo-button");
                replayStart.AddToClassList("campus-welcome-replay");
                actions.Add(replayStart);
                main.Add(actions);
            }
            root.Add(welcome.Root);
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            train = new PaseoTrainEvent(tour.Buildings, root);
#endif
            PaseoUiKit.ApplyFonts(root, regularFont, strongFont);
        }

        static void UpdateOrientation(GeometryChangedEvent change) =>
            PaseoOrientation.Apply((VisualElement)change.currentTarget, change.newRect.width, change.newRect.height);

        static Button Control(string text, System.Action action)
        {
            var control = new Button(action) { text = text };
            control.AddToClassList("paseo-button");
            return control;
        }

        void OpenInfo()
        {
            var building = visibleBuilding;
            if (building == null || !building.HasInfo || welcome.Visible || helpView.IsOpen || calibration.Active ||
                !PaseoUiKit.IsHidden(developerPanel))
                return;
            infoView.Show(building.BuildingName, building.BuiltYear, building.Description, building.Photo);
        }

        void OnStartPressed()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            if (waitingForAnchor || askingPermissions) return;
            waitingForAnchor = true;
            startRequestedAt = Time.realtimeSinceStartup;
            welcome.ShowMessage("Responde el permiso de cámara para comenzar.");
#else
            tour.Begin();
            welcome.Hide();
#endif
        }

        void OnApplicationFocus(bool focused) => appFocused = focused;

        void UpdatePermissions()
        {
            if (waitingForAnchor)
            {
                if (!welcome.AnchorGone && Time.realtimeSinceStartup - startRequestedAt < PaseoWelcomeView.FallSeconds)
                    return;
                waitingForAnchor = false;
                askingPermissions = true;
                permissions ??= new PaseoPermissionFlow(new AndroidPermissionSystem());
                permissions.Begin(Time.realtimeSinceStartup);
            }
            if (!askingPermissions) return;
            permissions.Update(Time.realtimeSinceStartup, appFocused);
            if (!permissions.Done) return;
            askingPermissions = false;
            if (permissions.CameraGranted)
            {
                tour.Begin();
                welcome.Hide();
            }
            else
            {
                welcome.ShowError("Sin permiso de cámara no podemos reconocer edificios. Toca Comenzar para reintentar o actívalo en Ajustes.");
            }
        }

        void LateUpdate()
        {
            if (cameraView == null) return;
            UpdatePermissions();
            var root = GetComponent<UIDocument>().rootVisualElement;
            if (root.panel == null) return;
            var reserved = Screen.safeArea;
            var nw = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(reserved.xMin, Screen.height - reserved.yMax));
            var se = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(reserved.xMax, Screen.height - reserved.yMin));
            safe.style.left = nw.x;
            safe.style.top = nw.y;
            safe.style.right = root.layout.width - se.x;
            safe.style.bottom = root.layout.height - se.y;
            welcome.SetSafeInsets(nw.x, nw.y, root.layout.width - se.x, root.layout.height - se.y);
            cameraView.SetSafeInsets(nw.x, nw.y, root.layout.width - se.x, root.layout.height - se.y);
            helpView.SetSafeInsets(nw.x, nw.y, root.layout.width - se.x, root.layout.height - se.y);

            var visible = default(PaseoMapContent);
            Vector2 focus = new(.5f, .5f);
            float best = .45f * .45f;
            for (int i = 0; i < items.Length; i++)
            {
                var b = tour.Buildings[i];
                var world = b.transform.position + Vector3.up * b.SizeMeters.y * .5f;
                Vector2? point = null;
                if (b.IsDrawn)
                {
                    var viewport = tour.Camera.WorldToViewportPoint(world);
                    if (viewport.z > 0f && viewport.x > .04f && viewport.x < .96f && viewport.y > .20f && viewport.y < .88f)
                    {
                        point = RuntimePanelUtils.CameraTransformWorldToPanel(root.panel, world, tour.Camera);
                        float d = ((Vector2)viewport - focus).sqrMagnitude;
                        if (d < best) { best = d; visible = b; }
                    }
                }
                items[i] = new PaseoLabelItem(b.BuildingName, point);
            }
            calibration.Tick();
            bool unobstructed = !welcome.Visible && !helpView.IsOpen && !calibration.Active && PaseoUiKit.IsHidden(developerPanel);
            if (infoView.IsOpen && (visible != visibleBuilding || !unobstructed))
                infoView.Hide();
            visibleBuilding = visible;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            train?.Tick(tour.Camera, tour.Epoch, tour.HasLiveAnchor && unobstructed && !infoView.IsOpen);
#endif
            labels.Set(items);
            cameraView.SetCard(calibration.Active ? PaseoCard.None : visible != null ? PaseoCard.Building(visible.BuildingName, hasInfo: visible.HasInfo) :
                tour.Aligned ? PaseoCard.None : PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            string state = tour.State;
            bool error = state.Contains("Seguimiento perdido") || state.Contains("No se pudo");
            string message = tour.InReplay ? state : state switch
            {
                "Pose confirmada" => "Ubicación encontrada",
                "Seguimiento perdido" => "Mueve el teléfono despacio",
                "Coincidencia insuficiente" => "Apunta a una fachada completa",
                "No se pudo iniciar el recorrido" or "No se pudo localizar. Intenta otra vez" => state,
                _ => "Buscando la fachada",
            };
            cameraView.SetStatus(message, error ? PaseoStatusLevel.Error :
                tour.Aligned ? PaseoStatusLevel.Ok : PaseoStatusLevel.Waiting);
            if (Time.unscaledTime >= nextPanelUpdate)
            {
                nextPanelUpdate = Time.unscaledTime + .25f;
                diagnostic.text = tour.Diagnostics;
                record.SetEnabled(tour.CanRecordWalk && !tour.IsRecording);
                calibrate.SetEnabled(!tour.IsRecording);
                PaseoUiKit.SetHidden(shareRecording, !tour.HasRecordedWalk || tour.IsRecording);
                PaseoUiKit.SetHidden(stopRecording, !tour.IsRecording);
                stopRecording.text = $"Detener · {tour.RecordedPhotos} fotos";
                walkMessage.text = tour.WalkMessage;
                PaseoUiKit.SetHidden(walkMessage, string.IsNullOrEmpty(tour.WalkMessage));
                PaseoUiKit.SetHidden(replay, !tour.HasReplay || tour.IsRecording);
                PaseoUiKit.SetHidden(live, !tour.InReplay);
                PaseoUiKit.SetHidden(fixture, !tour.HasFixture || tour.IsRecording);
            }
        }

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        void OnApplicationPause(bool paused)
        {
            if (paused) train?.Reset();
        }
#endif

        void OnDisable()
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            train?.Dispose();
            train = null;
#endif
            calibration?.Close();
            var document = GetComponent<UIDocument>();
            document.rootVisualElement?.UnregisterCallback<GeometryChangedEvent>(UpdateOrientation);
            document.rootVisualElement?.Clear();
        }
    }
}
