using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    /// <summary>
    /// Connects the screens of design «Enlozado» with the walk: arrival and permissions, the camera guide, the signpost of
    /// years, the sheets and, in DEV builds only, the team tools.
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class CampusOfflineUi : MonoBehaviour
    {
        const string ExplainedKey = "AncoRA.Campus.PermisosExplicados";
        // Too close starts at one distance and ends at another, so standing on the line does not make the sign flicker.
        const float TooCloseMeters = 6f, FarEnoughMeters = 7.5f;
        // Tracking that comes back this soon is not news: the greeting is for the first time and for a real search.
        const float GreetAgainSeconds = 10f;
        // ARCore sometimes never delivers a picture (another app holds the camera): say so instead of waiting forever.
        const float PreparingSeconds = 20f;

        [SerializeField] CampusOfflineTour tour;
        [SerializeField] StyleSheet styleSheet;

        UIDocument document;
        PanelSettings sharedPanel, scaledPanel;
        float density;
        float cornerPixels;

        PaseoArrivalView arrival;
        PaseoCameraView cameraView;
        PaseoSheetView sheet;
        PaseoTeamView team;
        CampusCalibrationPanel calibration;
        PaseoOcclusion occlusion;
#if !ANCORA_CAPTURE
        PaseoTrainEvent train;
#endif
        PaseoScreen screen;

        PaseoPermissionFlow permissions;
        bool asking, appFocused = true;

        // What the camera guide remembers between frames.
        bool wasAligned, lost, hintDone, greeted, tooClose;
        float searchingSince, foundAt = float.NegativeInfinity, preparing;
        int side = 1;
        readonly PaseoGuideSteady steady = new();
        PaseoMapContent target;
        string selectedId;
        readonly List<PaseoTag> tags = new();
        readonly Plane[] viewPlanes = new Plane[6];
        readonly PaseoFrameRate frameRate = new();

        float nextTeamUpdate, recordingSince;
        bool wasRecording;
        string teamNote = "";

        sealed class AndroidPermissionSystem : IPaseoPermissionSystem
        {
            // Raised on Android's UI thread, read on Unity's. An answer to an older request must not count for this one.
            sealed class Answer { public volatile bool Given; }
            Answer answer = new();
            public bool Answered => answer.Given;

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
                var mine = answer = new Answer();
                var callbacks = new UnityEngine.Android.PermissionCallbacks();
                callbacks.PermissionGranted += _ => mine.Given = true;
                callbacks.PermissionDenied += _ => mine.Given = true;
                callbacks.PermissionRequestDismissed += _ => mine.Given = true;
                UnityEngine.Android.Permission.RequestUserPermissions(requested, callbacks);
#endif
            }
        }

        readonly AndroidPermissionSystem system = new();
        bool HasCamera => system.Has(PaseoPermissionFlow.Camera);
        bool HasLocation => system.Has(PaseoPermissionFlow.Location) || system.Has(PaseoPermissionFlow.ApproximateLocation);

        public void Configure(CampusOfflineTour controller, StyleSheet sheetStyles)
        {
            tour = controller;
            styleSheet = sheetStyles;
        }

        void OnEnable()
        {
            document = GetComponent<UIDocument>();
            ScalePanel();
            var root = document.rootVisualElement;
            if (styleSheet != null) root.styleSheets.Add(styleSheet);
            root.AddToClassList("paseo-root");
            root.pickingMode = PickingMode.Ignore;
            occlusion = tour.Camera.GetComponent<PaseoOcclusion>();

            // Changes on screen are soft in the app.
            PaseoUiKit.Animate = true;
            // Any touch speeds the drawing up; AR Foundation would otherwise hold it at the camera's 30 a second.
            root.RegisterCallback<PointerDownEvent>(_ => PaseoUiKit.Moved(), TrickleDown.TrickleDown);
            root.RegisterCallback<PointerMoveEvent>(_ => PaseoUiKit.Moved(), TrickleDown.TrickleDown);
            var session = FindAnyObjectByType<ARSession>();
            if (session != null)
                session.matchFrameRateRequested = false;
            QualitySettings.vSyncCount = 0;

            // Back to front: camera, team tools, arrival, sheets.
            cameraView = new PaseoCameraView();
            root.Add(cameraView.Root);
            if (PaseoDebug.Enabled)
            {
                calibration = new CampusCalibrationPanel(tour, cameraView);
                root.Add(calibration.Root);
                team = new PaseoTeamView();
                root.Add(team.Root);
                ConnectTeam();
            }
            arrival = new PaseoArrivalView();
            root.Add(arrival.Root);
            sheet = new PaseoSheetView();
            root.Add(sheet.Root);
#if !ANCORA_CAPTURE
            train = new PaseoTrainEvent(tour.Buildings, root);
#endif
            ConnectScreens();
            cameraView.SetEpoch(PaseoEpochs.Default);
            screen = default;
            LayOut();
#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
            if (CampusPerfLab.Requested && !TryGetComponent<CampusPerfLab>(out _))
                gameObject.AddComponent<CampusPerfLab>().Configure(tour, this);
#endif
        }

#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
        // The performance lab starts the walk and hides the interface without taps.
        internal void LabBegin()
        {
            if (arrival.Visible) Prepare();
        }

        // As if the visitor had chosen it: the sign follows and the first-time hint is gone.
        internal void LabSetEpoch(PaseoEpoch era)
        {
            hintDone = true;
            tour.SetEpoch(era);
            cameraView.SetEpoch(era);
        }

        internal void LabSetUiVisible(bool visible) =>
            document.rootVisualElement.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;

        internal void LabToast(string text) => cameraView.Toast(text, 3f);
#endif

        // A point of the interface is an Android dp (PaseoScreen.Scale), set on a copy so the shared asset stays as is.
        void ScalePanel()
        {
            if (document.panelSettings == null)
                return;
            sharedPanel = document.panelSettings;
            scaledPanel = Instantiate(sharedPanel);
            scaledPanel.name = "PaseoPanel (escalado)";
            scaledPanel.scaleMode = PanelScaleMode.ConstantPixelSize;
            density = PaseoScreen.DeviceDensity();
            cornerPixels = PaseoScreen.DeviceCornerPixels();
            scaledPanel.scale = PaseoScreen.Scale(Mathf.Min(Screen.width, Screen.height), density);
            document.panelSettings = scaledPanel;
        }

        void ConnectScreens()
        {
            arrival.Started += OnStart;
            arrival.Continued += AskPermissions;
            arrival.RetryRequested += Retry;
            arrival.SettingsRequested += OpenAppSettings;
            arrival.CloseRequested += Application.Quit;

            sheet.MapRequested += ShowMap;
            sheet.ExitRequested += Application.Quit;

            cameraView.HelpRequested += () => sheet.ShowHelp();
            cameraView.MapRequested += ShowMap;
            cameraView.PlateTapped += () =>
            {
                if (cameraView.ChooserOpen) cameraView.CloseChooser();
                else if (target != null)
                {
                    hintDone = true;
                    cameraView.OpenChooser();
                }
            };
            cameraView.ChooserDismissed += cameraView.CloseChooser;
            cameraView.EpochRequested += era =>
            {
                var from = cameraView.Epoch;
                cameraView.CloseChooser();
                if (era == from) return;
                tour.SetEpoch(era);
                cameraView.SetEpoch(era);
                cameraView.Travel(from, era, PaseoEpochs.TotalSeconds);
            };
            cameraView.HistoryRequested += () =>
            {
                if (target == null || !target.HasInfo) return;
                cameraView.CloseChooser();
                sheet.ShowHistory(target.BuildingName, target.BuiltYear, target.Description, target.Photo);
            };
            cameraView.BuildingTapped += id => selectedId = id;
        }

        void ConnectTeam()
        {
            team.Relocate += () =>
            {
                tour.ResumeLive();
                tour.ResetSearch();
                wasAligned = lost = false;
                searchingSince = Time.realtimeSinceStartup;
                cameraView.CloseChooser();
            };
            team.Record += () =>
            {
                if (tour.StartRecording()) team.Close();
            };
            team.StopRecording += () => tour.StopRecording();
            team.Share += tour.ShareWalk;
            team.Calibrate += () =>
            {
                if (calibration.Open(target)) team.Close();
                else teamNote = "Localiza el campus en vivo para ajustar una caja.";
            };
            team.Export += () => calibration.Export(message =>
            {
                teamNote = message;
                cameraView.Toast(message, 6f);
            });
            team.Replay += tour.ReplayNext;
            team.Fixture += tour.SolveFixture;
            team.Live += tour.ResumeLive;
            team.VisitorViewChanged += visitor =>
            {
                tour.SetBoxOutlines(!visitor);
                if (visitor) cameraView.Toast(PaseoTeamView.VisitorNote, 6f);
            };
            team.OcclusionChosen += mode =>
            {
                if (occlusion != null) occlusion.SetMode((PaseoOcclusionMode)mode);
            };
        }

        void OnStart()
        {
            if (HasCamera && (HasLocation || PlayerPrefs.GetInt(ExplainedKey, 0) == 1))
                Prepare();
            else
                arrival.Show(PaseoArrivalPage.Permissions);
        }

        void AskPermissions()
        {
            if (asking) return;
            asking = true;
            permissions ??= new PaseoPermissionFlow(system);
            permissions.Begin(Time.realtimeSinceStartup);
        }

        void UpdatePermissions()
        {
            if (!asking) return;
            permissions.Update(Time.realtimeSinceStartup, appFocused);
            if (!permissions.Done) return;
            asking = false;
            PlayerPrefs.SetInt(ExplainedKey, 1);
            if (permissions.CameraGranted) Prepare();
            else arrival.Show(PaseoArrivalPage.Denied);
        }

        void Prepare()
        {
            preparing = 0f;
            // Looking at the picture is not touching it: the screen must not go dark in the middle of the walk.
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            arrival.Show(PaseoArrivalPage.Preparing);
            tour.Begin();
        }

        void Retry()
        {
            if (arrival.Page == PaseoArrivalPage.Failed)
                SceneManager.LoadScene(SceneManager.GetActiveScene().name);
            else if (arrival.Page == PaseoArrivalPage.Install)
            {
                preparing = 0f;
                arrival.Show(PaseoArrivalPage.Preparing);
                tour.RetryInstall();
            }
            else if (HasCamera)
                Prepare();
            else
                AskPermissions();
        }

        static void OpenAppSettings()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
            using var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
            using var uriClass = new AndroidJavaClass("android.net.Uri");
            using var uri = uriClass.CallStatic<AndroidJavaObject>("fromParts", "package", Application.identifier, null);
            using var intent = new AndroidJavaObject("android.content.Intent", "android.settings.APPLICATION_DETAILS_SETTINGS", uri);
            activity.Call("startActivity", intent);
#endif
        }

        void OnApplicationFocus(bool focused)
        {
            appFocused = focused;
            // Back from the system settings with the camera allowed.
            if (focused && !asking && arrival?.Page == PaseoArrivalPage.Denied && HasCamera)
                Prepare();
        }

        void ShowMap()
        {
            var blocks = new List<PaseoPlan.Block>();
            foreach (var b in tour.Buildings)
                if (!b.BoxHidden)
                    blocks.Add(new PaseoPlan.Block(b.BuildingName, new Vector2(b.LocalPosition.x, b.LocalPosition.z),
                        new Vector2(b.SizeMeters.x, b.SizeMeters.z), b.LocalYaw));
            sheet.ShowMap(blocks);
        }

        void LayOut()
        {
            var root = document.rootVisualElement;
            if (root.panel == null) return;
            float width = root.layout.width, height = root.layout.height;
            if (!(width > 0f) || !(height > 0f)) return;
            if (scaledPanel != null)
                scaledPanel.scale = PaseoScreen.Scale(Mathf.Min(Screen.width, Screen.height), density);
            float point = Screen.width / width;
            var safe = Screen.safeArea;
            var next = new PaseoScreen(width, height, safe.xMin / point, (Screen.height - safe.yMax) / point,
                (Screen.width - safe.xMax) / point, safe.yMin / point, cornerPixels / point);
            if (Same(next, screen)) return;
            screen = next;
            arrival.Arrange(screen);
            cameraView.Arrange(screen);
            sheet.Arrange(screen);
            team?.Arrange(screen);
            calibration?.Arrange(screen);
        }

        static bool Same(in PaseoScreen a, in PaseoScreen b) =>
            Mathf.Abs(a.Width - b.Width) < .5f && Mathf.Abs(a.Height - b.Height) < .5f && Mathf.Abs(a.Top - b.Top) < .5f &&
            Mathf.Abs(a.Bottom - b.Bottom) < .5f && Mathf.Abs(a.Left - b.Left) < .5f && Mathf.Abs(a.Right - b.Right) < .5f;

        void LateUpdate()
        {
            if (cameraView == null) return;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            // Keep Unity's miniature red Development Console off the bottom sign; errors still go to logcat.
            if (Debug.developerConsoleVisible) Debug.developerConsoleVisible = false;
#endif
            LayOut();
            // The year rolling and the models changing are movement too.
            if (cameraView.Travelling)
                PaseoUiKit.Moved();
            UpdatePermissions();
            UpdateArrival();
            HandleBack();

            bool live = !arrival.Visible;
            PaseoUiKit.SetHidden(cameraView.Root, !live);
            calibration?.Tick();
            bool calibrating = calibration?.Active == true;
            cameraView.SetSuppressed(calibrating || sheet.IsOpen || team != null && (team.PanelOpen || team.DiagnosticsOpen));
            if (live && !calibrating) Guide();
            else
            {
                tags.Clear();
                cameraView.SetTags(tags);
            }
            cameraView.Tick();
            UpdateTeam(calibrating);
            bool closeMotion = false;
#if !ANCORA_CAPTURE
            bool unobstructed = live && !sheet.IsOpen && !calibrating && !cameraView.ChooserOpen &&
                (team == null || !team.PanelOpen && !team.DiagnosticsOpen);
            bool measuring = false;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            // The lab runs its own train, so that one does not show up in the middle of another measurement.
            measuring = tour.LabMode;
#endif
            train?.Tick(tour.Camera, tour.Epoch, tour.HasLiveAnchor && !calibrating && !measuring, unobstructed, screen);
            cameraView.SetDirectionsHidden(train != null && (train.Guiding || train.Passing));
            closeMotion = train?.CloseInView == true;
#endif
            int rate = frameRate.Choose(Time.realtimeSinceStartup, PaseoUiKit.LastMotion, closeMotion, tour.PowerLimited);
            if (Application.targetFrameRate != rate)
                Application.targetFrameRate = rate;
        }

        void UpdateArrival()
        {
            bool unsupported = ARSession.state == ARSessionState.Unsupported;
            if (arrival.Page == PaseoArrivalPage.Preparing)
            {
                if (tour.Failed) arrival.Show(PaseoArrivalPage.Failed);
                else if (unsupported) arrival.Show(PaseoArrivalPage.Unsupported);
                else if (tour.InstallDeclined && appFocused) arrival.Show(PaseoArrivalPage.Install);
                else if (tour.HasCameraImage || Application.isEditor)
                {
                    arrival.Show(PaseoArrivalPage.None);
                    searchingSince = Time.realtimeSinceStartup;
                    if (!HasLocation) cameraView.Toast("Sin ubicación: puede tardar un poco más.", 6f);
                }
                // Installing ARCore takes as long as it takes, and time in the background does not count.
                else if (appFocused && ARSession.state is not (ARSessionState.CheckingAvailability or
                             ARSessionState.NeedsInstall or ARSessionState.Installing))
                {
                    preparing += Mathf.Min(Time.unscaledDeltaTime, .1f);
                    if (preparing > PreparingSeconds) arrival.Show(PaseoArrivalPage.Failed);
                }
            }
            else if (arrival.Page == PaseoArrivalPage.None && unsupported && !tour.InReplay)
                arrival.Show(PaseoArrivalPage.Unsupported);
        }

        void HandleBack()
        {
            var keys = Keyboard.current;
            if (keys == null || !keys.escapeKey.wasPressedThisFrame) return;
            if (team != null && team.DiagnosticsOpen) team.Open();
            else if (team != null && team.PanelOpen) team.Close();
            else if (calibration?.Active == true) calibration.Close();
            else if (sheet.IsOpen) sheet.Close();
            else if (cameraView.ChooserOpen) cameraView.CloseChooser();
            else if (arrival.Page is PaseoArrivalPage.Permissions or PaseoArrivalPage.Denied or PaseoArrivalPage.Install)
                arrival.Show(PaseoArrivalPage.Home);
            else sheet.ShowLeave();
        }

        static Vector3 Centre(PaseoMapContent b) => b.transform.position + Vector3.up * (b.SizeMeters.y * .5f);

        static Vector3 Flat(Vector3 v) => new(v.x, 0f, v.z);

        /// <summary>Reads where the camera looks, decides the guide's state and names the building it speaks of.</summary>
        void Guide()
        {
            float now = Time.realtimeSinceStartup;
            bool aligned = tour.Aligned;
            if (aligned && !wasAligned)
            {
                foundAt = !greeted || now - searchingSince > GreetAgainSeconds ? now : float.NegativeInfinity;
                greeted = true;
                lost = false;
            }
            else if (!aligned && wasAligned)
            {
                lost = true;
                searchingSince = now;
            }
            wasAligned = aligned;

            var view = tour.Camera;
            var eye = view.transform.position;
            var forward = view.transform.forward;
            if (aligned) GeometryUtility.CalculateFrustumPlanes(view, viewPlanes);

            if (target != null && aligned && !target.IsDrawn && !cameraView.ChooserOpen) target = null;
            PaseoMapContent focused = null, nearest = null, selected = null;
            float focusedAngle = float.MaxValue, nearestAngle = float.MaxValue;
            tags.Clear();
            var root = document.rootVisualElement;
            if (aligned)
                foreach (var b in tour.Buildings)
                {
                    if (!b.IsDrawn) continue;
                    var centre = Centre(b);
                    float angle = Vector3.Angle(forward, centre - eye);
                    float turn = Vector3.Angle(Flat(forward), Flat(centre - eye));
                    // The building being spoken of keeps the word unless another is clearly nearer the middle.
                    if (b == target) { angle -= 8f; turn -= 20f; }
                    if (turn < nearestAngle) { nearestAngle = turn; nearest = b; }
                    var size = b.SizeMeters;
                    float across = new Vector2(size.x, size.z).magnitude * .8f;
                    if (!GeometryUtility.TestPlanesAABB(viewPlanes, new Bounds(centre, new Vector3(across, size.y, across))))
                        continue;
                    if (angle < focusedAngle) { focusedAngle = angle; focused = b; }
                    if (b.BuildingId == selectedId) selected = b;
                    var seen = view.WorldToViewportPoint(centre);
                    if (seen.z <= 0f || seen.x < .08f || seen.x > .92f || seen.y < .1f || seen.y > .9f) continue;
                    if (root.panel != null)
                    {
                        var top = b.transform.position + Vector3.up * size.y;
                        tags.Add(new PaseoTag(b.BuildingId, b.BuildingName,
                            RuntimePanelUtils.CameraTransformWorldToPanel(root.panel, top, view)));
                    }
                }

            // A tapped name rules while that building stays in the picture.
            if (aligned && selected == null) selectedId = null;
            // Keep speaking of the same building while its years are being chosen, and through a glance aside.
            if (focused != null && (!cameraView.ChooserOpen || target == null))
                target = selected != null ? selected : focused;

            float reach = tooClose ? FarEnoughMeters : TooCloseMeters;
            tooClose = focused != null &&
                focused.Box.HorizontalDistanceSquared(focused.transform.InverseTransformPoint(eye)) < reach * reach;
            var wanted = PaseoGuide.Decide(new PaseoGuideInput
            {
                Aligned = aligned && (focused != null || nearest != null),
                Lost = lost,
                Recognizing = tour.AwaitingConfirmation,
                LookingDown = forward.y < -.5f,
                BuildingInView = focused != null,
                TooClose = tooClose,
                SearchingSeconds = now - searchingSince,
                FoundSeconds = now - foundAt
            });
            if (cameraView.ChooserOpen && aligned && target != null)
                wanted = PaseoGuideState.Located;
            var state = steady.Settle(wanted, now);
            if (state != cameraView.State)
            {
                if (state == PaseoGuideState.Found) PaseoHaptics.Settle();
                else if (state == PaseoGuideState.Lost) PaseoHaptics.Lost();
            }
            if (state == PaseoGuideState.OffScreen)
            {
                if (nearest != null) target = nearest;
                if (target != null) side = SideOf(Centre(target) - eye, forward);
            }
            else if (state is not (PaseoGuideState.Found or PaseoGuideState.Located or PaseoGuideState.StepBack))
            {
                target = null;
                cameraView.CloseChooser();
            }

            cameraView.Show(state, target != null ? target.BuildingName : "", side);
            cameraView.SetHistoryAvailable(target != null && target.HasInfo);
            cameraView.SetHint(!hintDone && state == PaseoGuideState.Located && cameraView.Epoch == PaseoEpoch.Actualidad);

            // The sign already names one; only the others carry their name.
            for (int i = tags.Count - 1; i >= 0; i--)
                if (target == null || tags[i].Id == target.BuildingId) tags.RemoveAt(i);
            cameraView.SetTags(tags);
        }

        // -1 left, 1 right, 0 above: straight ahead but the phone points at the ground.
        int SideOf(Vector3 to, Vector3 forward)
        {
            float turn = Vector3.SignedAngle(Flat(forward), Flat(to), Vector3.up);
            if (forward.y < -.5f && Mathf.Abs(turn) < (side == 0 ? 45f : 30f)) return 0;
            // Right behind, both ways are as good: keep the one already shown.
            if (side != 0 && Mathf.Abs(turn) > 150f) return side;
            return turn >= 0f ? 1 : -1;
        }

        void UpdateTeam(bool calibrating)
        {
            if (team == null) return;
            bool recording = tour.IsRecording;
            if (recording && !wasRecording) recordingSince = Time.realtimeSinceStartup;
            wasRecording = recording;
            if (Time.unscaledTime < nextTeamUpdate) return;
            nextTeamUpdate = Time.unscaledTime + .25f;

            var last = tour.Last;
            string headline = tour.InReplay ? tour.State
                : tour.Aligned ? $"Ubicado · {tour.NameOf(tour.Candidate)}"
                : tour.State == "Coincidencia insuficiente" && last != null ? $"Pocas coincidencias · {last.inliers} de {last.pairs}"
                : tour.State;
            team.Refresh(new PaseoTeamStatus
            {
                Confirmed = tour.Aligned,
                InReplay = tour.InReplay,
                Recording = recording,
                CanRecord = tour.CanRecordWalk && !recording,
                HasZip = tour.HasRecordedWalk && !recording,
                CanCalibrate = true,
                HasReplay = tour.HasReplay,
                HasFixture = tour.HasFixture,
                HasOcclusion = occlusion != null,
                Occlusion = occlusion != null ? (int)occlusion.Mode : 0,
                Headline = calibrating || arrival.Visible ? "" : headline,
                Detail = $"{tour.Fps:F0} FPS · intento {last?.total_ms ?? 0:F0} ms",
                Note = string.IsNullOrEmpty(tour.WalkMessage) ? teamNote : tour.WalkMessage,
                Photos = tour.RecordedPhotos,
                ElapsedSeconds = recording ? (int)(Time.realtimeSinceStartup - recordingSince) : 0
            });
            if (team.DiagnosticsOpen) team.SetDiagnostics(Diagnostics(last));
        }

        List<(string, string, string)> Diagnostics(CampusResult last) => new()
        {
            ("Último intento", "Candidata", tour.NameOf(tour.Candidate)),
            ("Último intento", "Coinciden", $"{last?.inliers ?? 0} de {last?.pairs ?? 0}"),
            ("Último intento", "Confianza", $"{last?.confidence ?? 0:F2}"),
            ("Último intento", "Encuadre", last == null ? "—" : tour.LastFraming),
            ("Último intento", "Inclinación", tour.VerticalError >= 0 ? $"{tour.VerticalError:F1}°" : "—"),
            ("Último intento", "Motivo", string.IsNullOrEmpty(tour.Reason) ? "—" : tour.Reason),
            ("Tiempos (ms)", "Captura · XFeat", $"{tour.CaptureMs:F0} · {last?.extract_ms ?? 0:F0}"),
            ("Tiempos (ms)", "Búsqueda · carga", $"{last?.retrieval_ms ?? 0:F0} · {last?.load_ms ?? 0:F0}"),
            ("Tiempos (ms)", "Emparejar · pose", $"{last?.match_ms ?? 0:F0} · {last?.pose_ms ?? 0:F0}"),
            ("Tiempos (ms)", "Intento", $"{last?.total_ms ?? 0:F0}"),
            ("Tiempos (ms)", "Primera pose", tour.FirstPoseMs > 0 ? $"{tour.FirstPoseMs:F0}" : "—"),
            ("Tiempos (ms)", "Modelos", $"{tour.LoadedModelsMs:F0}"),
            ("Teléfono", "Cuadros por segundo", $"{tour.Fps:F0}"),
            ("Teléfono", "Memoria máxima de Unity", $"{tour.PeakMiB:F0} MiB")
        };

#if !ANCORA_CAPTURE
        void OnApplicationPause(bool paused)
        {
            if (paused) train?.Reset();
        }
#endif

        void OnDisable()
        {
#if !ANCORA_CAPTURE
            train?.Dispose();
            train = null;
#endif
            calibration?.Close();
            Screen.sleepTimeout = SleepTimeout.SystemSetting;
            if (document == null) return;
            document.rootVisualElement?.Clear();
            if (scaledPanel != null)
            {
                document.panelSettings = sharedPanel;
                Destroy(scaledPanel);
                scaledPanel = null;
            }
        }
    }
}
