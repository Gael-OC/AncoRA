using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    /// <summary>
    /// The tour's interface on UI Toolkit (design v3, Docs/DISENO-INTERFAZ.md): the welcome (permissions, then AR starts),
    /// the camera overlay (viewfinder, status pill, search activity, bottom panel with the card and the years, and name
    /// labels over the boxes), the help sheet and the team sheet (five taps on the top-right corner).
    /// Views only draw; the decisions live in PaseoStartFlow, PaseoPermissionFlow, PaseoActivity, PaseoCard,
    /// PaseoCardChoice, PaseoMapRow and PaseoBoxNudge.
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class PaseoUi : MonoBehaviour
    {
        const string Tag = "[AncoRA Paseo]";
        // 1 = the team view on the camera (status pill and search activity), 0 = the visitor's (default). Team tools only.
        const string TeamViewKey = PaseoBoxStore.DefaultPrefix + "VistaEquipo";
        const float RefreshSeconds = 0.2f;
        const float LabelGapMeters = 1.5f;

        [SerializeField] PaseoTour tour;
        [SerializeField] ARSession arSession;
        [SerializeField] StyleSheet styleSheet;
        [SerializeField] Font regularFont;
        [SerializeField] Font strongFont;

        readonly PaseoStartFlow flow = new();
        readonly List<PaseoLabelItem> labelItems = new();
        readonly List<Vector3> viewportPoints = new();
        readonly List<PaseoMapContent> shownContents = new();
        PaseoPermissionFlow permissions;
        VisualElement root;
        VisualElement safe;
        PaseoWelcomeView welcome;
        PaseoCameraView cameraView;
        PaseoBuildingInfoView infoView;
        PaseoHelpView helpView;
        // The building the bottom card shows, so the info sheet opens with its data.
        PaseoMapContent cardContent;
        PaseoLabelsView labels;
        PaseoFilmOverlay film;
        PaseoTeamSheet sheet;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        PaseoTrainEvent train;
#endif
        PaseoOcclusion occlusion;
        Rect appliedSafeArea;
        float nextRefresh;
        string loggedStatus;
        PaseoCard loggedCard;
        PaseoCaptureView captureView;
        int previousSleepTimeout;
        bool captureCameraPrepared;
        public static bool CaptureMode
        {
            get
            {
#if ANCORA_CAPTURE && !UNITY_EDITOR && !DEVELOPMENT_BUILD
#error ANCORA_CAPTURE requires a development build.
#elif ANCORA_CAPTURE
                return true;
#else
                return false;
#endif
            }
        }

        public PaseoTour Tour => tour;
        public ARSession ArSession => arSession;
        public StyleSheet StyleSheet => styleSheet;
        public Font RegularFont => regularFont;
        public Font StrongFont => strongFont;

        /// <summary>Editor setup (PaseoSetup.Prepare).</summary>
        public void Configure(PaseoTour paseoTour, ARSession session, StyleSheet css, Font regular, Font strong)
        {
            tour = paseoTour;
            arSession = session;
            styleSheet = css;
            regularFont = regular;
            strongFont = strong;
        }

        void Awake()
        {
            // The SDK clocks wait for the welcome; the scene keeps the ARSession off until the permissions are answered.
            if (tour != null)
                tour.WaitForBegin();
#if UNITY_ANDROID && !UNITY_EDITOR
            permissions = new PaseoPermissionFlow(new AndroidPermissionSystem());
#else
            permissions = new PaseoPermissionFlow(new GrantedPermissionSystem());
#endif
        }

        void Start() => BuildInterface(PaseoDebug.Enabled);

        void BuildInterface(bool teamTools)
        {
            root = GetComponent<UIDocument>().rootVisualElement;
            if (styleSheet != null)
                root.styleSheets.Add(styleSheet);
            root.AddToClassList("paseo-root");
            // Landscape rules hang from a class on the root; it follows the panel size.
            root.RegisterCallback<GeometryChangedEvent>(e => PaseoOrientation.Apply(root, e.newRect.width, e.newRect.height));

            // Film wear of the old eras, under every label and control.
            film = new PaseoFilmOverlay();
            root.Add(film.Root);
            labels = new PaseoLabelsView();
            root.Add(labels.Root);
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            if (teamTools && !CaptureMode && tour != null)
                train = new PaseoTrainEvent(tour.Contents, root, tour.IsConfirmed);
#endif
            // The camera overlay covers the whole screen (its content keeps to the safe area by itself); the sheets keep to
            // the safe area, above it.
            cameraView = new PaseoCameraView(teamTools, teamTools && PlayerPrefs.GetInt(TeamViewKey, 0) != 0);
            root.Add(cameraView.Root);
            safe = new VisualElement { name = "area-segura", pickingMode = PickingMode.Ignore };
            safe.AddToClassList("paseo-safe");
            root.Add(safe);

            cameraView.HelpRequested += () =>
            {
                LogUi("ayuda=1");
                helpView.Show();
            };
            cameraView.SetEpoch(tour != null ? tour.Epoch : PaseoEpochs.Default);
            cameraView.EpochRequested += epoch =>
            {
                if (tour == null)
                    return;
                cameraView.FlashEpoch(epoch);
                if (epoch == tour.Epoch)
                    return;
                tour.SetEpoch(epoch);
                cameraView.SetEpoch(tour.Epoch);
                LogUi($"epoca={PaseoEpochs.Key(epoch)}");
            };
            cameraView.InfoRequested += OpenInfo;

            infoView = new PaseoBuildingInfoView();
            infoView.CloseRequested += CloseInfo;
            safe.Add(infoView.Root);

            // The help sheet covers the whole screen (its card stays in the safe area); the welcome goes above it.
            helpView = new PaseoHelpView();
            helpView.CloseRequested += () => LogUi("ayuda=0");
            root.Add(helpView.Root);

            if (teamTools)
                AttachTeamTools();

            welcome = new PaseoWelcomeView();
            welcome.Started += () =>
            {
                LogUi("comenzar=1");
                OnStartPressed();
            };
            root.Add(welcome.Root);

            if (teamTools && CaptureMode)
            {
                captureView = new PaseoCaptureView(tour.Recorder.Selection);
                captureView.RecordRequested += CaptureGuided;
                captureView.CopyRequested += CopyRecordings;
                captureView.PlayRequested += PlayCapture;
                captureView.CloseRequested += () => captureView.Show(false);
                safe.Add(captureView.Root);
                captureView.Show(false);
                var openCapture = new Button(() => captureView.Show(true)) { text = "Capturas", name = "abrir-capturas" };
                openCapture.AddToClassList("paseo-help");
                openCapture.style.width = 112;
                cameraView.Root.Add(openCapture);
                PaseoUiKit.SetHidden(cameraView.Root.Q("ayuda"), true);
                cameraView.SetErasAvailable(false);
                // The recorder shows the camera as it is.
                if (tour != null && tour.EpochFilter != null)
                    tour.EpochFilter.SetEpoch(PaseoEpoch.Actualidad, animate: false);
                cameraView.SetEpoch(PaseoEpoch.Actualidad);
                welcome.Root.Q<Button>("comenzar").text = "Abrir grabador";
                welcome.Root.Q<Label>("bienvenida-titulo").text = "Grabador de campus: video, fotos y registros juntos.";
                welcome.Root.Q<Label>(className: "paseo-welcome__subtitle").text =
                    "Prueba una grabación y reprodúcela en casa. En el campus, sigue las tomas guiadas y copia TODO a Descargas al terminar.";
                previousSleepTimeout = Screen.sleepTimeout;
                Screen.sleepTimeout = SleepTimeout.NeverSleep;
                captureView.RefreshSaved(PaseoSessionLog.RecordingsRoot);
            }

            PaseoUiKit.ApplyFonts(root, regularFont, strongFont);
        }

        void OpenInfo()
        {
            if (cardContent == null || !cardContent.HasInfo)
                return;
            infoView.Show(cardContent.BuildingName, cardContent.BuiltYear, cardContent.Description, cardContent.Photo);
            Debug.Log($"{Tag} FICHA abierta edificio={Compact(cardContent.BuildingName)}");
        }

        void CloseInfo()
        {
            infoView.Hide();
            Debug.Log($"{Tag} FICHA cerrada");
        }

        void AttachTeamTools()
        {
            cameraView.StopCaptureRequested += () => sequenceCapture?.Stop();
            var teamGesture = new PaseoTapGesture();
            var corner = new VisualElement { name = "esquina-equipo" };
            corner.AddToClassList("paseo-team-corner");
            corner.RegisterCallback<PointerDownEvent>(_ =>
            {
                if (!teamGesture.Tap(Time.realtimeSinceStartup))
                    return;
                sheet.Toggle();
                LogUi($"hoja_abierta={(sheet.IsOpen ? 1 : 0)}");
            });
            safe.Add(corner);

            sheet = new PaseoTeamSheet();
            sheet.EditRequested += ApplyEdit;
            sheet.CopyRequested += CopyValues;
            sheet.RestoreRequested += () => tour.ForgetSavedAndReload();
            sheet.ShareRequested += ShareLog;
            sheet.Pressed += action => LogUi($"hoja={action}");
            safe.Add(sheet.Root);
            AttachRecordPanel();
            AttachResolutionPanel();
            if (tour != null)
            {
                sheet.AttachDemoMaps(tour.DemoMapIds, tour.DemoMapId);
                sheet.DemoMapRequested += ChangeDemoMap;
                sheet.AttachDemoBoxes(tour.DemoBuildings);
                sheet.SetDemoBoxes(tour.DiagnosticBoxes, tour.EditBuildingId);
                sheet.DiagnosticBoxesRequested += () =>
                {
                    tour.SetDiagnosticBoxes(!tour.DiagnosticBoxes);
                    sheet.SetDemoBoxes(tour.DiagnosticBoxes, tour.EditBuildingId);
                };
                sheet.EditBuildingRequested += id =>
                {
                    tour.SelectEditBuilding(id);
                    sheet.SetDemoBoxes(tour.DiagnosticBoxes, tour.EditBuildingId);
                };
            }
            occlusion = Camera.main != null ? Camera.main.GetComponent<PaseoOcclusion>() : null;
            if (occlusion != null)
            {
                sheet.AttachOcclusion();
                sheet.SetOcclusion(occlusion.Mode, occlusion.RangeMeters, occlusion.Status);
                sheet.OcclusionRequested += mode => occlusion.SetMode(mode);
                sheet.OcclusionRangeRequested += range => occlusion.SetRange(range);
            }
            // Last, so it heads the sheet: the visitor's screen or the team's.
            sheet.AttachViewMode(cameraView.TeamView);
            sheet.TeamViewRequested += team =>
            {
                cameraView.SetTeamView(team);
                sheet.SetTeamView(cameraView.TeamView);
                PlayerPrefs.SetInt(TeamViewKey, team ? 1 : 0);
                PlayerPrefs.Save();
                LogUi($"vista={(team ? "equipo" : "visitante")}");
            };
        }

        void OnStartPressed()
        {
            if (flow.State == PaseoStartState.Started)
            {
                welcome.Hide();
                return;
            }
            if (!flow.Press())
                return;
            // The Android dialogs would cover the falling anchor: they wait until it has left the screen.
            permissionsAt = Time.realtimeSinceStartup + PaseoWelcomeView.FallSeconds;
        }

        // When the permission dialogs may open (after «Comenzar» and the anchor's fall); negative once they did.
        float permissionsAt = -1f;

        void BeginPermissions(float now)
        {
            permissionsAt = -1f;
            welcome.ShowMessage("Responde los permisos de cámara y ubicación.");
            permissions.Begin(now);
        }

#if UNITY_EDITOR
        public void SelectTrainEpochForSimulation()
        {
            tour.SetEpoch(PaseoEpoch.Y1950);
            cameraView.SetEpoch(tour.Epoch);
        }

        /// <summary>Editor simulation (PaseoSimulation): presses «Comenzar» for the team. False while the interface is not built yet.</summary>
        public bool PressStartForSimulation()
        {
            if (root == null || welcome == null)
                return false;
            if (flow.State == PaseoStartState.Welcome)
                OnStartPressed();
            return true;
        }
#endif

        void OnPermissionsAnswered()
        {
            flow.Answer(permissions.CameraGranted, permissions.LocationGranted);
            if (flow.State == PaseoStartState.NeedsCamera)
            {
                welcome.ShowError("Sin la cámara la app no puede funcionar. Vuelve a tocar Comenzar, o actívala en Ajustes > Apps > AncoRA Paseo > Permisos.");
                Debug.LogWarning($"{Tag} Permiso de cámara negado: la bienvenida se queda.");
                return;
            }
            welcome.Hide();
            arSession.enabled = true;
            tour.Begin(useLocation: flow.LocationGranted);
            if (captureView != null) captureView.Show(true);
            Debug.Log($"{Tag} Bienvenida cerrada: cámara permitida, ubicación {(flow.LocationGranted ? "permitida" : "negada")}; se enciende la sesión AR.");
        }

        void Update()
        {
            if (root == null)
                return;
            var epochFilter = tour != null ? tour.EpochFilter : null;
            film.Tick(epochFilter != null && !CaptureMode ? epochFilter.Scratches : 0f,
                epochFilter != null && !CaptureMode ? epochFilter.Flicker : 0f, Time.unscaledDeltaTime);
            float now = Time.realtimeSinceStartup;
            if (flow.State == PaseoStartState.Requesting && permissionsAt >= 0f && (now >= permissionsAt || welcome.AnchorGone))
                BeginPermissions(now);
            else if (flow.State == PaseoStartState.Requesting && permissionsAt < 0f)
            {
                permissions.Update(now, Application.isFocused);
                if (permissions.Done)
                    OnPermissionsAnswered();
            }
            ApplySafeArea();
            if (now < nextRefresh)
                return;
            nextRefresh = now + RefreshSeconds;
            RefreshCamera();
            if (captureView != null)
            {
                bool busy = exportingRecordings || tour.SequenceCaptureRunning || (sequenceCapture != null && sequenceCapture.Busy);
                bool tracking = ARSession.state == ARSessionState.SessionTracking;
                if (!busy && tracking && !captureCameraPrepared)
                {
                    sequenceCapture ??= gameObject.AddComponent<PaseoSequenceCapture>();
                    captureCameraPrepared = sequenceCapture.PrepareCamera(out string cameraInfo);
                    captureView.ShowMessage(cameraInfo + "\nPrimero haz la prueba en casa y reprodúcela antes de salir.");
                }
                captureView.SetState(busy, sequenceCapture != null && sequenceCapture.Playing, captureCameraPrepared && tracking);
                string playback = sequenceCapture?.PollPlayback() ?? "";
                if (playback.Length > 0) { captureCameraPrepared = false; captureView.ShowMessage(playback); captureView.Show(true); }
            }
            if (sheet != null && sheet.IsOpen)
                RefreshSheet();
        }

        void LateUpdate()
        {
            if (root != null && !CaptureMode)
                RefreshLabels();
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            train?.Tick(Camera.main, tour.Epoch, !welcome.Visible && helpView?.IsOpen != true && sheet?.IsOpen != true);
#endif
        }

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        void OnDisable() => train?.Reset();

        void OnApplicationPause(bool paused)
        {
            if (paused) train?.Reset();
        }
#endif

        // GuiSafeArea.Rect is in screen pixels with a top-left origin, which is what ScreenToPanel expects.
        void ApplySafeArea()
        {
            var area = GuiSafeArea.Rect;
            if (area == appliedSafeArea || root.panel == null)
                return;
            appliedSafeArea = area;
            var topLeft = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(area.xMin, area.yMin));
            var bottomRight = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(area.xMax, area.yMax));
            var screen = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(Screen.width, Screen.height));
            safe.style.left = topLeft.x;
            safe.style.top = topLeft.y;
            safe.style.right = screen.x - bottomRight.x;
            safe.style.bottom = screen.y - bottomRight.y;
            // The welcome and the help sheet are full screen (curves and scrim reach the edges); their content keeps to the safe area.
            welcome?.SetSafeInsets(topLeft.x, topLeft.y, screen.x - bottomRight.x, screen.y - bottomRight.y);
            cameraView.SetSafeInsets(topLeft.x, topLeft.y, screen.x - bottomRight.x, screen.y - bottomRight.y);
            helpView?.SetSafeInsets(topLeft.x, topLeft.y, screen.x - bottomRight.x, screen.y - bottomRight.y);
        }

        void RefreshCamera()
        {
            bool tracking = ARSession.state == ARSessionState.SessionTracking;
            if (CaptureMode)
            {
                bool playing = sequenceCapture != null && sequenceCapture.Playing;
                cameraView.SetStatus(playing ? "Reproduciendo sesión guardada" : tracking ? "Cámara lista para grabar" : "Mueve suavemente el teléfono: preparando ARCore",
                    tracking ? PaseoStatusLevel.Ok : PaseoStatusLevel.Error);
                cameraView.SetRecording(tour.SequenceCaptureRunning ? sequenceCapture?.Summary ?? "Preparando captura…" :
                    playing ? "Reproducción de cámara y sensores. Abre Capturas para volver a cámara en vivo." : "");
                cameraView.SetCaptureState(tour.SequenceCaptureRunning, sequenceCapture != null && sequenceCapture.Recording);
                return;
            }
            string status = PaseoStatusText.Describe(new PaseoStatusInputs
            {
                Error = tour.Error,
                ArUnsupported = ARSession.state == ARSessionState.Unsupported,
                SdkReady = tour.SdkReady,
                SecondsSinceStart = tour.SecondsSinceStart,
                MapStillLoading = tour.FirstMapStillLoading,
                Tracking = tracking,
                Buildings = tour.BuildingStatuses()
            }, out var level);
            cameraView.SetStatus(status, level);
            if (sheet != null)
            {
                cameraView.SetActivity(tour.Activity());
                RefreshRecordingBadge();
                cameraView.SetCaptureState(tour.SequenceCaptureRunning, sequenceCapture != null && sequenceCapture.Recording);
            }
            if (status != loggedStatus)
            {
                loggedStatus = status;
                LogUi($"estado={Compact(status)}");
            }

            shownContents.Clear();
            viewportPoints.Clear();
            var cam = Camera.main;
            if (cam != null)
                foreach (var content in tour.Contents)
                    if (content != null && content.Box != null && content.IsDrawn)
                    {
                        shownContents.Add(content);
                        viewportPoints.Add(cam.WorldToViewportPoint(content.transform.position));
                    }
            int chosen = PaseoCardChoice.Pick(viewportPoints);
            var card = chosen < 0
                ? PaseoCard.Choose(tour.SdkReady, tracking, null, lookingAtGround: tour.LookingAtGround)
                : PaseoCard.Choose(tour.SdkReady, tracking, shownContents[chosen].BuildingName, shownContents[chosen].HasInfo,
                    tour.IsConfirmed(shownContents[chosen]));
            cardContent = chosen < 0 ? null : shownContents[chosen];
            cameraView.SetCard(card);
            // The sheet belongs to one building: it closes when the card no longer shows it.
            if (infoView != null && infoView.IsOpen && (cardContent == null || cardContent.BuildingName != infoView.BuildingName))
                CloseInfo();
            if (!card.Equals(loggedCard))
            {
                loggedCard = card;
                LogUi($"tarjeta={card.Kind} titulo={Compact(card.Title)} confirmada={(card.Confirmed ? 1 : 0)}");
            }
        }

        // Record mode badge: the point being recorded and how long, or why it stopped.
        void RefreshRecordingBadge()
        {
            if (tour.SequenceCaptureRunning)
            {
                cameraView.SetRecording(sequenceCapture != null && sequenceCapture.Busy ? sequenceCapture.Summary : "Preparando captura…");
                return;
            }
            var r = tour.Recorder;
            if (r == null || !r.Available)
                return;
            if (r.Enabled)
                cameraView.SetRecording($"● Grabando {r.Selection.Label} · {r.PointSeconds(Time.realtimeSinceStartup):F0} s · {r.PointImages} imágenes");
            else
                cameraView.SetRecording(r.Notice, warning: true);
        }

        // Debug lines of what the screen shows and what the user touches (PaseoDebug).
        static void LogUi(string what)
        {
            if (PaseoDebug.Enabled)
                Debug.Log($"{Tag} DEPURACION_UI {what} t={Time.realtimeSinceStartup:F1}");
        }

        // One token for key=value lines: spaces become underscores.
        static string Compact(string text) => string.IsNullOrEmpty(text) ? "-" : text.Replace(' ', '_');

        async void ShareLog()
        {
            sheet.ShowToast("Preparando el registro para compartir…");
            try
            {
                sheet.ShowToast(await PaseoShare.ShareAsync());
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} Compartir el registro falló: {e.Message}");
                sheet.ShowToast("No se pudo compartir: " + e.Message);
            }
        }

        void RefreshLabels()
        {
            var cam = Camera.main;
            labelItems.Clear();
            foreach (var content in tour.Contents)
            {
                if (content == null || content.Box == null)
                    continue;
                Vector2? position = null;
                if (cam != null && root.panel != null && content.IsDrawn)
                {
                    var top = content.transform.position + content.transform.up * (content.SizeMeters.y * 0.5f + LabelGapMeters);
                    if (cam.WorldToViewportPoint(top).z > 0f)
                        position = RuntimePanelUtils.CameraTransformWorldToPanel(root.panel, top, cam);
                }
                labelItems.Add(new PaseoLabelItem(content.Placed ? content.BuildingName : content.BuildingName + " (sin colocar)", position));
            }
            if (labels.Set(labelItems))
                PaseoUiKit.ApplyFonts(labels.Root, regularFont, strongFont);
        }

        // Record mode (PaseoRecorder) exists in development builds only.
        void AttachRecordPanel()
        {
            var recorder = tour.Recorder;
            if (recorder == null || !recorder.Available)
                return;
            var panel = sheet.AttachRecorder(recorder.Selection);
            panel.SetBuildings(tour.Contents.Where(c => c != null).Select(c => c.BuildingId));
            panel.ToggleRequested += want =>
            {
                LogUi($"grabar={(want ? 1 : 0)}");
                if (!want)
                {
                    recorder.Disable();
                    return;
                }
                if (exportingRecordings || tour.SequenceCaptureRunning)
                    sheet.ShowToast("Espera a que termine la copia a Descargas.");
                else if (sequenceCapture != null && sequenceCapture.Busy)
                    sheet.ShowToast("Espera a que termine el barrido y se guarden sus imágenes.");
                else if (!recorder.TryEnable(Time.realtimeSinceStartup, out string reason))
                    sheet.ShowToast(reason);
            };
            panel.CopyRequested += CopyRecordings;
            panel.DeleteRequested += DeleteRecordings;
            panel.SequenceRequested += () => CaptureSequence(false);
            panel.ConstructionRequested += () => CaptureSequence(true);
            panel.StopRequested += () => sequenceCapture?.Stop();
        }

        PaseoSequenceCapture sequenceCapture;

        async void CaptureGuided()
        {
            if (exportingRecordings || tour.SequenceCaptureRunning || (sequenceCapture != null && (sequenceCapture.Busy || sequenceCapture.Playing))) return;
            sequenceCapture ??= gameObject.AddComponent<PaseoSequenceCapture>();
            captureView.ShowMessage("Preparando cámara. Empieza cuando aparezcan fotos guardadas.");
            captureView.Show(false);
            try
            {
                string result = await tour.CaptureSequence(sequenceCapture, captureView.Shot.Construction, captureView.Shot, captureView.WithVideo, captureView.Notes);
                if (this == null) return;
                captureView.Show(true);
                captureView.RefreshSaved(PaseoSessionLog.RecordingsRoot);
                captureView.ShowMessage(result + (sequenceCapture.Successful ? "\nGuardada. Puedes repetir, elegir Siguiente toma o copiar TODO." : "\nRevisa el mensaje antes de repetir. La sesión se conserva."));
            }
            catch (OperationCanceledException) { }
            catch (Exception error)
            {
                if (this != null) { captureView.Show(true); captureView.ShowMessage("No se pudo grabar: " + error.Message); }
            }
        }

        void PlayCapture()
        {
            if (exportingRecordings || tour.SequenceCaptureRunning) return;
            sequenceCapture ??= gameObject.AddComponent<PaseoSequenceCapture>();
            if (sequenceCapture.Playing)
            {
                string error = sequenceCapture.StopPlayback();
                captureCameraPrepared = false;
                captureView.ShowMessage(error.Length == 0 ? "Cámara en vivo. Puedes grabar otra toma." : error);
            }
            else if (sequenceCapture.Play(captureView.PlaybackFolder, out string reason))
            {
                captureView.ShowMessage("Reproduciendo. Mira la cámara; puedes detener desde esta pantalla.");
                captureView.Show(false);
            }
            else captureView.ShowMessage(reason);
        }

        async void CaptureSequence(bool forConstruction)
        {
            if (exportingRecordings || tour.SequenceCaptureRunning || tour.Recorder.Enabled || tour.Recorder.Writing)
            {
                sheet.ShowToast("Para la grabación y espera a que termine el guardado o la copia.");
                return;
            }
            sequenceCapture ??= gameObject.AddComponent<PaseoSequenceCapture>();
            sheet.ShowToast(forConstruction ? "Preparando recorrido: camina cuando aparezca grabando." : "Preparando barrido de 5 s.");
            sheet.Close();
            try
            {
                string result = await tour.CaptureSequence(sequenceCapture, forConstruction);
                if (this != null)
                {
                    if (!sheet.IsOpen) sheet.Toggle();
                    sheet.ShowToast(result);
                }
            }
            catch (OperationCanceledException) { }
            catch (Exception error)
            {
                if (this != null) sheet.ShowToast("No se pudo grabar la captura: " + error.Message);
            }
        }

        // The image size (PaseoResolution) is for every build: the tour applies and saves what the panel asks for.
        void AttachResolutionPanel()
        {
            var panel = sheet.AttachResolution(tour.ResolutionChoice);
            panel.PickRequested += maxPixels =>
            {
                LogUi($"resolucion={maxPixels}");
                tour.SetResolution(maxPixels, PaseoResolution.OriginChosen);
                panel.SetChoice(tour.ResolutionChoice);
            };
            panel.TestRequested += RunPhoneTest;
        }

        async void RunPhoneTest()
        {
            var panel = sheet.Resolution;
            LogUi("prueba_telefono=1");
            try
            {
                var result = await tour.RunPhoneTest();
                if (result == null)
                    sheet.ShowToast("No se pudo iniciar la prueba.");
                else
                {
                    panel.SetChoice(tour.ResolutionChoice);
                    panel.SetResult(result);
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} La prueba del teléfono falló: {e.Message}");
                sheet.ShowToast("La prueba falló: " + e.Message);
            }
            finally
            {
                panel.SetRunning(false);
            }
        }

        bool exportingRecordings;

        async void CopyRecordings()
        {
            if (!PaseoDebug.Enabled) return;
            var recorder = tour.Recorder;
            if (exportingRecordings || recorder == null)
                return;
            if (recorder.Enabled || recorder.Writing || tour.SequenceCaptureRunning || (sequenceCapture != null && (sequenceCapture.Busy || sequenceCapture.Playing)))
            {
                sheet.ShowToast("Espera a que termine la grabación y el guardado antes de copiar.");
                return;
            }
            exportingRecordings = true;
            try
            {
                PaseoSessionLog.FlushCurrent();
                await PaseoRecordings.AttachLogsAsync(PaseoSessionLog.RecordingsRoot, PaseoSessionLog.Folder, PaseoSessionLog.Stamp,
                    $"{SystemInfo.deviceModel}\n{SystemInfo.operatingSystem}\nApp {Application.version}\nBuild {Application.buildGUID}\n");
                string result = await PaseoRecordings.CopyToDownloadsAsync(PaseoSessionLog.RecordingsRoot, CaptureMessage);
                CaptureMessage(result);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} Copiar las grabaciones falló: {e.Message}");
                CaptureMessage("No se pudo copiar: " + e.Message);
            }
            finally
            {
                exportingRecordings = false;
            }
        }

        void CaptureMessage(string message)
        {
            if (captureView != null) captureView.ShowMessage(message);
            else sheet.ShowToast(message);
        }

        void OnDestroy()
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            train?.Dispose();
#endif
            if (CaptureMode) Screen.sleepTimeout = previousSleepTimeout;
        }

        void DeleteRecordings()
        {
            var recorder = tour.Recorder;
            if (recorder == null || exportingRecordings || tour.SequenceCaptureRunning || recorder.Writing || (sequenceCapture != null && sequenceCapture.Busy))
                return;
            try
            {
                recorder.Disable();
                long freed = PaseoRecordings.DeleteAll(PaseoSessionLog.RecordingsRoot);
                recorder.ResetCounts();
                Debug.Log($"{Tag} Grabaciones borradas del teléfono: {PaseoRecordings.SizeText(freed)}.");
                sheet.ShowToast($"Borradas las grabaciones del teléfono ({PaseoRecordings.SizeText(freed)}).");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} Borrar las grabaciones falló: {e.Message}");
                sheet.ShowToast("No se pudieron borrar: " + e.Message);
            }
        }

        static string RecordSummary(PaseoRecorder r)
        {
            string free = r.LastFreeBytes >= 0 ? $" · libre {PaseoRecordings.SizeText(r.LastFreeBytes)}" : "";
            string dropped = r.Dropped > 0 ? $" · {r.Dropped} omitidas (disco lento)" : "";
            string text = $"{r.Saved} imágenes · {PaseoRecordings.SizeText(r.Bytes)} de {PaseoRecordings.SizeText(r.MaxBytes)}{free}{dropped}";
            return r.Notice.Length > 0 ? r.Notice + "\n" + text : text;
        }

        async void ChangeDemoMap(int mapId)
        {
            if (mapId == tour.DemoMapId || tour.DemoMapChanging)
                return;
            sheet.SetDemoMapChanging(true, tour.DemoMapId);
            try
            {
                if (!await tour.ChangeDemoMap(mapId))
                    sheet.ShowToast("No se pudo cambiar ahora. Espera a que termine la prueba y vuelve a intentar.");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} Cambiar mapa falló: {e.Message}");
                sheet.ShowToast("No se pudo cambiar el mapa. Vuelve a intentar.");
            }
            finally
            {
                if (this != null)
                    sheet.SetDemoMapChanging(false, tour.DemoMapId);
            }
        }

        void RefreshSheet()
        {
            if (occlusion != null)
                sheet.SetOcclusion(occlusion.Mode, occlusion.RangeMeters, occlusion.Status);
            if (sheet.Resolution != null && tour.PhoneTestRunning)
                sheet.Resolution.SetRunning(true, tour.PhoneTestProgress);
            if (tour.Recorder != null && sheet.Record != null)
            {
                sheet.Record.SetState(tour.Recorder.Enabled, RecordSummary(tour.Recorder) +
                    (sequenceCapture != null ? " · " + sequenceCapture.Summary : ""));
                sheet.Record.SetCaptureState(tour.SequenceCaptureRunning, sequenceCapture != null && sequenceCapture.Recording);
            }
            string summary = $"v{Application.version} · ARSession {ARSession.state} · SDK {(tour.SdkReady ? "listo" : "esperando")} · " +
                             $"{tour.LocalizationSummary} · {tour.GpsDescription}";
            if (tour.DemoMapId > 0)
                summary += $" · mapa demo {tour.DemoMapId}";
            if (!string.IsNullOrEmpty(tour.Error))
                summary += $"\nERROR: {tour.Error}";
            if (sheet.SetStatus(summary, tour.MapRows()))
                PaseoUiKit.ApplyFonts(sheet.Root, regularFont, strongFont);
            var target = tour.EditableContent;
            sheet.SetTarget(target == null ? null : $"{target.BuildingName}{(target.Placed ? "" : " · sin colocar")}",
                opaqueModel: target != null && target.BuildingModel != null);
        }

        void ApplyEdit(PaseoBoxEdit edit)
        {
            var content = tour.EditableContent;
            if (content == null)
                return;
            var position = PaseoBoxNudge.Move(content.LocalPosition, content.LocalYaw, edit.Right, edit.Closer, edit.Up);
            var size = Vector3.Max(content.SizeMeters + new Vector3(edit.Width, edit.Height, edit.Depth), Vector3.one * 0.5f);
            bool solid = edit.ToggleSolid && content.Box.HasSolidMaterial ? !content.Box.Solid : content.Box.Solid;
            tour.SaveEdit(content, position, content.LocalYaw + edit.Turn, size, solid);
        }

        void CopyValues()
        {
            string json = JsonUtility.ToJson(tour.BuildAdjustment());
            GUIUtility.systemCopyBuffer = json;
            Debug.Log($"{Tag} AJUSTE_PASEO {json}");
            try
            {
                string path = Path.Combine(Application.persistentDataPath, $"paseo-ajuste-campo-{DateTime.Now:yyyyMMdd-HHmmss}.json");
                File.WriteAllText(path, json);
                Debug.Log($"{Tag} Ajuste guardado en {path}. Pegarlo en Assets/AncoRA/Paseo/ajuste-campo.json y correr ApplyFieldAdjustment.");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{Tag} No se pudo guardar el ajuste en disco: {e.Message}");
            }
            sheet.ShowToast("Copiado al portapapeles y al log.");
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        sealed class AndroidPermissionSystem : IPaseoPermissionSystem
        {
            public bool Has(string permission) => UnityEngine.Android.Permission.HasUserAuthorizedPermission(permission);
            public void Request(params string[] permissions) => UnityEngine.Android.Permission.RequestUserPermissions(permissions);
        }
#else
        sealed class GrantedPermissionSystem : IPaseoPermissionSystem
        {
            public bool Has(string permission) => true;
            public void Request(params string[] permissions) { }
        }
#endif
    }
}
