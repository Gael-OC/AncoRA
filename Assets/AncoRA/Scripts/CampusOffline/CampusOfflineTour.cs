using System;
using System.IO;
using System.Collections;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.XR.ARFoundation;
#if UNITY_ANDROID && !UNITY_EDITOR
using UnityEngine.Android;
#endif

namespace AncorRA.AR
{
    [Serializable]
    public sealed class CampusResult
    {
        public bool accepted, fallback, engine_error;
        public string candidate, reason, source, method;
        public float[] T_camera_map_row_major;
        /// <summary>Inliers of an accepted pose: ray x, ray y and map X, Y, Z, five values each.</summary>
        public float[] support;
        public float focal_px;
        public float confidence, reprojection_px, coverage;
        public int inliers, pairs;
        // Above these bounds one geometrically valid observation can place the campus immediately.
        public bool HasStrongSupport => !fallback && inliers >= 45 && confidence >= .25f && coverage >= .035f && reprojection_px <= 2.5f;
        public float extract_ms, retrieval_ms, load_ms, match_ms, pose_ms, total_ms;
    }

    [Serializable]
    public sealed class CampusReplay { public CampusResult[] frames; }

    public enum CampusAttempt { Full, Crop, Bright, Contrast, Zoom }

    public static class CampusRetry
    {
        /// <summary>Seconds before asking again from the same view once the campus is placed.</summary>
        public const float StillSeconds = 12f;

        public static bool SameView(Pose a, Pose b) =>
            Vector3.Distance(a.position, b.position) < CampusAnchor.ViewMeters &&
            Quaternion.Angle(a.rotation, b.rotation) < CampusAnchor.ViewDegrees;

        /// <summary>False when the picture is almost only ground or sky (vertical part of the view direction).</summary>
        public static bool CanSeeFacades(float forwardUp) => forwardUp > -.75f && forwardUp < .85f;

        public static CampusAttempt Next(CampusAttempt current, bool alternateFraming, bool zoomFraming) => current switch
        {
            CampusAttempt.Full => alternateFraming ? CampusAttempt.Crop : CampusAttempt.Bright,
            CampusAttempt.Crop => CampusAttempt.Bright,
            CampusAttempt.Bright => CampusAttempt.Contrast,
            CampusAttempt.Contrast => zoomFraming ? CampusAttempt.Zoom : CampusAttempt.Full,
            _ => CampusAttempt.Full,
        };

        public static float DelaySeconds(CampusAttempt next, bool confirmed, bool confirmingAgain,
            bool aligned = false, bool powerLimited = false, float searchingSeconds = 0)
        {
            if (confirmed) return powerLimited ? 9f : 6f;
            if (confirmingAgain) return .10f;
            // A missed background correction is not a lost AR anchor. Avoid running
            // the whole neural feature pipeline back-to-back on an empty stretch of street.
            if (aligned) return powerLimited ? 4f : 2f;
            float delay = next == CampusAttempt.Full ? .75f : .10f;
            if (powerLimited) return Math.Max(delay, 1f);
            return searchingSeconds >= 12f ? Math.Max(delay, .5f) : delay;
        }
    }

    public sealed partial class CampusOfflineTour : MonoBehaviour
    {
        [SerializeField] Transform campusRoot, arOrigin;
        [SerializeField] Camera arCamera;
        [SerializeField] ARSession session;
        [SerializeField] ARCameraManager cameraManager;
        [SerializeField] PaseoMapContent[] buildings;
        [SerializeField] PaseoEpochFilter epochFilter;
        [SerializeField] TextAsset registrationFile, bundledReplay;

        readonly CampusCamera capture = new();

        Pose attemptView;

        float stillUntil;
        readonly CampusAnchor anchor = new();
        readonly byte[] gray = new byte[CampusCamera.Width * CampusCamera.Height];
        readonly float[] intrinsics = new float[4];
        readonly double[] hints = new double[20];
        CampusRegistration registration;
        ResourceRequest[] modelRequests;
        bool[] modelsLoaded;
        bool begun, replayMode, wasTracking, trackingInterrupted, paused, fixtureAttempt;
        IntPtr nativeSession;
        int generation, capturedGeneration;
        long capturedStamp;
        float nextAttempt, pointedSince, started, nextMetrics, peakUnityMiB, fps, lastRefresh;
        float firstPoseMs, loadedModelsMs, captureMs, nextPerfLog;
        int frames;
        CampusAttempt attempt, capturedAttempt, lastAttempt;
        bool repeatingForConfirmation;
        PaseoMapContent eic;
        readonly Plane[] viewPlanes = new Plane[6];
        Pose opticalPose;
        Task<string> work;
        string state = "Buscando";
        string reason = "";
        string firstSector = "";
        float verticalError = -1;
        CampusResult last;
        PaseoEpoch epoch = PaseoEpochs.Default;
        CampusReplay replay;
        int replayIndex = -1;
        float previousArHeading = float.NaN;
        double previousBearing = double.NaN;
        double frozenSinceBearing = double.NaN;
#if UNITY_ANDROID && !UNITY_EDITOR
        AndroidJavaObject engine;
#endif

        public CampusBoxCalibration Calibration { get; private set; }
        public Transform CampusRoot => campusRoot;
        public bool CanCalibrate => PaseoDebug.Enabled && !IsRecording && !paused && !replayMode && Aligned && ARSession.state == ARSessionState.SessionTracking;
        bool calibrating;
        CampusBoxObservation requestedSample;
        Action<string> sampleFinished;
        float sampleDeadline;

        public Camera Camera => arCamera;
        public PaseoMapContent[] Buildings => buildings;
        public bool HasReplay => PaseoDebug.Enabled && (bundledReplay != null || File.Exists(ReplayPath));
        public bool InReplay => replayMode;
        public bool Aligned => anchor.HasPose;
        internal PaseoEpoch Epoch => epoch;
        internal bool HasLiveAnchor => begun && !paused && !replayMode && Aligned;
        internal bool AwaitingConfirmation => !anchor.HasPose && anchor.AwaitingConfirmation;
        /// <summary>The walk cannot start at all (no campus registration or no offline engine).</summary>
        internal bool Failed => state == "No se pudo iniciar el recorrido";
        /// <summary>ARCore is missing and its installation was cancelled: ARSession switches itself off and waits.</summary>
        internal bool InstallDeclined => begun && !replayMode && !session.enabled && ARSession.state == ARSessionState.NeedsInstall;
        /// <summary>Switching the session on again offers the installation again.</summary>
        internal void RetryInstall() => session.enabled = true;
        internal bool HasCameraImage => latestCameraStamp != 0 || replayMode;
        internal CampusResult Last => last;
        internal float CaptureMs => captureMs;
        internal float FirstPoseMs => firstPoseMs;
        internal float LoadedModelsMs => loadedModelsMs;
        internal float Fps => fps;
        internal bool PowerLimited { get; private set; }
        internal float PeakMiB => peakUnityMiB;
        internal float VerticalError => verticalError;
        internal string Reason => reason;
        internal string LastFraming => AttemptName(lastAttempt);
        internal string NameOf(string id) => DisplayName(id);

        bool boxOutlines;
        /// <summary>Team outlines over the models. A normal build never draws them.</summary>
        internal void SetBoxOutlines(bool value)
        {
            if (boxOutlines == value) return;
            boxOutlines = value;
            for (int i = 0; i < buildings.Length; i++)
            {
                buildings[i].SetTeamBox(value);
                if (modelsLoaded[i]) buildings[i].SetDiagnosticBox(value);
            }
        }
        public string Candidate => last?.candidate ?? "";
        public string State => replayMode ? $"{ReplayLabel} · {state}" : state;
        public string ReplayLabel => last?.source == "simulada" ? "Pose simulada" : "Reproducción";
        string ReplayPath => Path.Combine(Application.persistentDataPath, "campus-replay.json");
        string FixturePath => Path.Combine(Application.persistentDataPath, "campus-query.bin");
        public bool HasFixture => PaseoDebug.Enabled && Application.platform == RuntimePlatform.Android && File.Exists(FixturePath);

        public string Diagnostics =>
            $"Candidata {DisplayName(Candidate)} · {last?.inliers ?? 0}/{last?.pairs ?? 0} inliers · confianza {last?.confidence ?? 0:F2}\n" +
            $"Captura {captureMs:F0} ms · XFeat {last?.extract_ms ?? 0:F0} · búsqueda {last?.retrieval_ms ?? 0:F0} · carga {last?.load_ms ?? 0:F0}\n" +
            $"Emparejar {last?.match_ms ?? 0:F0} ms · pose {last?.pose_ms ?? 0:F0} · intento {last?.total_ms ?? 0:F0}\n" +
            (last == null ? "" : $"{AttemptName(lastAttempt)} · {last.method ?? "general"}\n") +
            $"Primera pose {(firstPoseMs > 0 ? $"{DisplayName(firstSector)} {firstPoseMs:F0} ms" : "—")} · modelos {loadedModelsMs:F0} ms\n" +
            (verticalError >= 0 ? $"Inclinación de pose {verticalError:F1}°\n" : "") +
            $"{fps:F0} FPS · Unity pico {peakUnityMiB:F0} MiB\n{reason}";

        string DisplayName(string id)
        {
            foreach (var building in buildings)
                if (building.BuildingId == id) return building.BuildingName;
            return string.IsNullOrEmpty(id) ? "—" : id;
        }

        static string AttemptName(CampusAttempt value) => value switch
        {
            CampusAttempt.Crop => "Recorte central",
            CampusAttempt.Bright => "Curva para altas luces",
            CampusAttempt.Contrast => "Contraste local",
            CampusAttempt.Zoom => "Recorte de acercamiento",
            _ => "Encuadre completo",
        };

        public void Configure(Transform root, Transform origin, Camera camera, ARSession arSession,
            PaseoMapContent[] content, PaseoEpochFilter filter, TextAsset register, TextAsset sample)
        {
            campusRoot = root;
            arOrigin = origin;
            arCamera = camera;
            session = arSession;
            cameraManager = camera.GetComponent<ARCameraManager>();
            buildings = content;
            epochFilter = filter;
            registrationFile = register;
            bundledReplay = sample;
        }

        void Awake()
        {
            registration = registrationFile == null ? null : JsonUtility.FromJson<CampusRegistration>(registrationFile.text);
            if (PaseoDebug.Enabled)
            {
                Calibration = new CampusBoxCalibration(Path.Combine(Application.persistentDataPath, "CampusCalibracion"),
                    registrationFile?.text ?? "", buildings);
                InitializeRecording();
            }
            modelRequests = new ResourceRequest[buildings.Length];
            modelsLoaded = new bool[buildings.Length];
            boxOutlines = PaseoDebug.Enabled;
            foreach (var building in buildings)
            {
                building.Box.SetDepthWireframe(true);
                building.SetBoxHidden(false);
                // Visitors see the models or the real building, never a box.
                building.SetTeamBox(PaseoDebug.Enabled);
                building.SetDiagnosticBox(PaseoDebug.Enabled);
                if (building.BuildingId == "EIC") eic = building;
            }
            Show(false);
            SetEpoch(PaseoEpochs.Default, false);
            cameraManager.frameReceived += OnFrame;
            ARSession.stateChanged += OnTrackingStateChanged;
        }

        void OnTrackingStateChanged(ARSessionStateChangedEventArgs change)
        {
            if (begun && !paused && !replayMode && change.state != ARSessionState.SessionTracking)
                trackingInterrupted = true;
        }

        public void Begin()
        {
            if (begun) return;
            if (registration?.Valid != true)
            {
                state = "No se pudo iniciar el recorrido";
                reason = "Registro métrico del campus ausente o inválido.";
                return;
            }
            begun = true;
            pointedSince = Time.realtimeSinceStartup;
            session.enabled = true;
#if UNITY_ANDROID && !UNITY_EDITOR
            // The arrival screens have asked already (PaseoPermissionFlow); without it the walk goes on without GPS.
            if (Permission.HasUserAuthorizedPermission(Permission.FineLocation) ||
                Permission.HasUserAuthorizedPermission(Permission.CoarseLocation))
                StartGps();
            EnsureEngine();
#endif
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        bool EnsureEngine()
        {
            if (engine != null) return true;
            using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
            using var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
            try
            {
                engine = new AndroidJavaObject("cl.ancora.campus.MobileLocalizer", activity);
                engine.Call("enableHeading", true);
            }
            catch (AndroidJavaException e)
            {
                state = "No se pudo iniciar el recorrido";
                reason = "No se pudo iniciar el motor offline.";
                Debug.LogException(e);
            }
            return engine != null;
        }
#endif

        static void StartGps()
        {
            if (Input.location.isEnabledByUser && Input.location.status == LocationServiceStatus.Stopped)
                Input.location.Start(10f, 0f);
        }

        public void SetEpoch(PaseoEpoch value) => SetEpoch(value, true);

        void SetEpoch(PaseoEpoch value, bool animated)
        {
            epoch = value;
            PlayerPrefs.SetString("AncoRA.Campus.Epoca", PaseoEpochs.Key(value));
            foreach (var b in buildings) b.SetEpoch(value, animated);
            if (epochFilter != null) epochFilter.SetEpoch(value, animated);
        }

        public void ResetSearch() => ResetSearch("reinicio_busqueda");

        void ResetSearch(string boundary)
        {
            generation++;
            anchor.Reset();
            Show(false);
            capturedStamp = 0;
            nextAttempt = 0;
            stillUntil = 0f;
            attempt = capturedAttempt = CampusAttempt.Full;
            repeatingForConfirmation = false;
            firstPoseMs = 0;
            firstSector = "";
            verticalError = -1;
            loadedModelsMs = 0;
            pointedSince = Time.realtimeSinceStartup;
            state = "Buscando";
            reason = "";
            last = null;
            lastAnchorSector = "";
            RecordBoundary(boundary);
        }

        internal bool ObserveNativeSession(IntPtr current)
        {
            if (current == nativeSession) return current != IntPtr.Zero;
            bool hadSession = nativeSession != IntPtr.Zero;
            nativeSession = current;
            if (!hadSession) return true;
            ResetSearch("sesion_nativa_cambio");
            return false;
        }

        public void SetCalibrationMode(bool active)
        {
            if (calibrating == active) return;
            calibrating = active;
            generation++;
            nextAttempt = 0;
            attempt = CampusAttempt.Full;
            repeatingForConfirmation = false;
            if (!active) CancelSample("Se cerró la calibración.");
        }

        public void CaptureAdjustment(CampusBoxObservation sample, Action<string> finished)
        {
            if (!CanCalibrate || !calibrating || sampleFinished != null)
            {
                finished("Espera una pose confirmada y el seguimiento de cámara.");
                return;
            }
            sample.instante_utc = DateTime.UtcNow.ToString("o");
            sample.dispositivo = SystemInfo.deviceModel;
            sample.app = Application.version;
            sample.anclaje = firstSector;
            sample.sesion_ar = generation;
            sample.ancho_imagen = CampusCamera.Width;
            sample.alto_imagen = CampusCamera.Height;
            sampleDeadline = Time.realtimeSinceStartup + 3f;
            requestedSample = sample;
            sampleFinished = finished;
        }

        void CancelSample(string text)
        {
            requestedSample = null;
            var finish = sampleFinished;
            sampleFinished = null;
            finish?.Invoke(text);
        }

        void CaptureSample(long stamp)
        {
            var sample = requestedSample;
            if (sample == null || !CanCalibrate) return;
            evidencePixels ??= new byte[CampusCamera.Width * CampusCamera.Height];
            var k = new float[4];
            if (!capture.TryRead(cameraManager, session, arCamera, arOrigin, stamp, evidencePixels, k, out var pose, out var identity) ||
                identity != nativeSession) return;
            sample.sensor_ns = stamp;
            sample.intrinsecos_fx_fy_cx_cy = k;
            sample.campus_world = AsRows(campusRoot.localToWorldMatrix);
            sample.optical_world = AsRows(Matrix4x4.TRS(pose.position, pose.rotation, Vector3.one));
            requestedSample = null;
            StartCoroutine(SaveRenderedSample(sample));
        }

        byte[] evidencePixels;

        IEnumerator SaveRenderedSample(CampusBoxObservation sample)
        {
            yield return new WaitForEndOfFrame();
            if (sampleFinished == null) yield break;
            if (!CanCalibrate || !calibrating || sample.sesion_ar != generation)
            {
                CancelSample("Se perdió el seguimiento. Vuelve a localizar y guarda otra vista.");
                yield break;
            }
            string message;
            try
            {
                byte[] image = CaptureScreenJpeg(83, out sample.ancho_pantalla, out sample.alto_pantalla);
                sample.render_camera_world = AsRows(arCamera.transform.localToWorldMatrix);
                sample.render_projection = AsRows(arCamera.projectionMatrix);
                Calibration.Save(sample, evidencePixels, image);
                message = $"Vista guardada · {Calibration.Count} en total.";
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                message = $"No se guardó la vista. {error.Message}";
            }
            CancelSample(message);
        }

        static float[] AsRows(Matrix4x4 matrix)
        {
            var values = new float[16];
            for (int r = 0; r < 4; r++)
                for (int c = 0; c < 4; c++)
                    values[r * 4 + c] = matrix[r, c];
            return values;
        }

        void OnFrame(ARCameraFrameEventArgs frame)
        {
            latestCameraStamp = frame.timestampNs ?? 0;
#if UNITY_ANDROID && !UNITY_EDITOR
            if (calibrating)
            {
                if (frame.timestampNs.HasValue) CaptureSample(frame.timestampNs.Value);
                return;
            }
            if (!begun || paused || replayMode || trackingInterrupted || engine == null || work != null ||
                ARSession.state != ARSessionState.SessionTracking || !frame.timestampNs.HasValue ||
                frame.timestampNs.Value == capturedStamp || Time.realtimeSinceStartup < nextAttempt)
                return;
#if DEVELOPMENT_BUILD && !ANCORA_CAPTURE
            if (LabMode && !LabLocalizes) return;
#endif
            var view = new Pose(arCamera.transform.position, arCamera.transform.rotation);
            // Nothing to recognise at the ground or the sky.
            if (!anchor.HasPose && !CampusRetry.CanSeeFacades((view.rotation * Vector3.forward).y)) return;
            // Held still, the same picture says the same thing: wait longer before asking again.
            if (anchor.HasPose && !anchor.AwaitingConfirmation && Time.realtimeSinceStartup < stillUntil &&
                CampusRetry.SameView(attemptView, view)) return;
            attemptView = view;
            stillUntil = 0f;
            float before = Time.realtimeSinceStartup;
            var requested = attempt;
            bool crop = requested == CampusAttempt.Crop || requested == CampusAttempt.Bright;
            if (!capture.TryRead(cameraManager, session, arCamera, arOrigin, frame.timestampNs.Value,
                gray, intrinsics, out var physical, out var sessionId, crop, requested == CampusAttempt.Zoom))
            {
                reason = "Esperando imagen e intrínsecos sincronizados con ARCore.";
                return;
            }
            if (!ObserveNativeSession(sessionId)) return;
            capturedStamp = frame.timestampNs.Value;
            opticalPose = physical;
            capturedGeneration = generation;
            capturedAttempt = requested;
            FillHints(physical);
            captureMs = (Time.realtimeSinceStartup - before) * 1000f;
            RecordQuery(physical);
#if DEVELOPMENT_BUILD && !ANCORA_CAPTURE
            // The lab pays for the camera picture and then hands the engine a recorded one.
            if (LabMode && LabNextQuery() is { } query)
            {
                LabStartAttempt(before, query);
                return;
            }
#endif
            StartAttempt(before, false);
#endif
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        void StartAttempt(float before, bool fixture)
        {
            if (!anchor.HasPose) state = "Buscando";
            fixtureAttempt = fixture;
            started = before;
            var worker = engine;
            var bounds = fixture ? new RectInt(0, 0, CampusCamera.Width, CampusCamera.Height) : capture.ImageBounds;
            int profile = capturedAttempt == CampusAttempt.Bright ? 1 : capturedAttempt == CampusAttempt.Contrast ? 2 : 0;
            work = Task.Run(() =>
            {
                AndroidJNI.AttachCurrentThread();
                try { return worker.Call<string>("solve", gray, intrinsics, hints, profile,
                    bounds.x, bounds.y, bounds.width, bounds.height); }
                finally { AndroidJNI.DetachCurrentThread(); }
            });
        }
#endif

        void FillHints(Pose physical)
        {
            Array.Fill(hints, double.NaN);
            if (Input.location.status == LocationServiceStatus.Running)
            {
                var gps = Input.location.lastData;
                double age = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000d - gps.timestamp;
                if (age >= -1 && age < 8 && gps.horizontalAccuracy > 0 && gps.horizontalAccuracy <= 35 &&
                    registration.latitude != 0 && registration.longitude != 0)
                {
                    const double meters = 111319.49;
                    hints[0] = (gps.longitude - registration.longitude) * meters *
                        Math.Cos(registration.latitude * Math.PI / 180d);
                    hints[1] = (gps.latitude - registration.latitude) * meters;
#if UNITY_ANDROID && !UNITY_EDITOR
                    if (!anchor.HasPose)
                    {
                        double bearing = engine.Call<double>("bearing", (double)gps.latitude, (double)gps.longitude, (double)gps.altitude);
                        float arHeading = physical.rotation.eulerAngles.y;
                        if (!double.IsNaN(bearing) && !double.IsInfinity(bearing))
                        {
                            // A fresh sensor timestamp alone is insufficient if its content froze while ARCore turned.
                            bool frozen = !double.IsNaN(previousBearing) &&
                                Mathf.Abs(Mathf.DeltaAngle((float)(bearing * Mathf.Rad2Deg),
                                    (float)(previousBearing * Mathf.Rad2Deg))) < 1f;
                            if (!frozen)
                                frozenSinceBearing = arHeading;
                            else if (double.IsNaN(frozenSinceBearing))
                                frozenSinceBearing = previousArHeading;
                            if (!frozen || Mathf.Abs(Mathf.DeltaAngle((float)frozenSinceBearing, arHeading)) < 10f)
                            {
                                hints[2] = Math.Sin(bearing);
                                hints[3] = Math.Cos(bearing);
                            }
                            previousBearing = bearing;
                            previousArHeading = arHeading;
                        }
                    }
#endif
                }
            }
            if (!anchor.HasPose) return;
            var enuFromCampus = registration.MapToCampus.inverse;
            var position = enuFromCampus.MultiplyPoint3x4(campusRoot.InverseTransformPoint(physical.position));
            var ray = enuFromCampus.MultiplyVector(campusRoot.InverseTransformDirection(physical.rotation * Vector3.forward));
            hints[4] = position.x;
            hints[5] = position.y;
            hints[6] = position.z;
            hints[7] = ray.x;
            hints[8] = ray.y;
            hints[9] = ray.z;
            var right = enuFromCampus.MultiplyVector(campusRoot.InverseTransformDirection(physical.rotation * Vector3.right));
            var up = enuFromCampus.MultiplyVector(campusRoot.InverseTransformDirection(physical.rotation * Vector3.up));
            hints[10] = right.x;
            hints[11] = right.y;
            hints[12] = right.z;
            hints[13] = up.x;
            hints[14] = up.y;
            hints[15] = up.z;
            var bounds = capture.ImageBounds;
            hints[16] = (intrinsics[2] - bounds.xMin) / intrinsics[0];
            hints[17] = (bounds.xMax - intrinsics[2]) / intrinsics[0];
            hints[18] = (intrinsics[3] - bounds.yMin) / intrinsics[1];
            hints[19] = (bounds.yMax - intrinsics[3]) / intrinsics[1];
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        float nextPowerCheck;

        void CheckPower(float now)
        {
            if (paused || now < nextPowerCheck) return;
            nextPowerCheck = now + 4f;
            try
            {
                using var power = AndroidApplication.currentActivity.Call<AndroidJavaObject>("getSystemService", "power");
                using var version = new AndroidJavaClass("android.os.Build$VERSION");
                PowerLimited = power.Call<bool>("isPowerSaveMode") ||
                    (version.GetStatic<int>("SDK_INT") >= 29 && power.Call<int>("getCurrentThermalStatus") >= 1);
            }
            catch (Exception)
            {
                // Some devices don't expose the service. Stay at camera rate and retry later.
                PowerLimited = true;
                nextPowerCheck = now + 60f;
            }
        }
#endif

        void Update()
        {
            float now = Time.realtimeSinceStartup;
#if UNITY_ANDROID && !UNITY_EDITOR
            CheckPower(now);
#endif
            if (sampleFinished != null && now > sampleDeadline)
                CancelSample("No llegó una imagen sincronizada. Intenta guardar la vista otra vez.");
            frames++;
            if (now >= nextMetrics)
            {
                fps = frames / Mathf.Max(.001f, now - lastRefresh);
                lastRefresh = now;
                frames = 0;
                nextMetrics = now + 1f;
                peakUnityMiB = Mathf.Max(peakUnityMiB, Profiler.GetTotalAllocatedMemoryLong() / 1048576f);
            }
            if ((begun || replayMode) && now >= nextPerfLog)
            {
                nextPerfLog = now + 10f;
                Debug.Log($"[AncoRA Offline] Rendimiento fps={fps:F1} picoUnityMiB={peakUnityMiB:F1} " +
                    $"modo={(replayMode ? ReplayLabel : "vivo")} tracking={ARSession.state}");
            }
            if (begun && !replayMode)
            {
                bool tracking = !paused && ARSession.state == ARSessionState.SessionTracking;
#if UNITY_ANDROID && !UNITY_EDITOR
                // SessionTracking can survive a native session transition. Check before consuming any worker result.
                if (tracking) ObserveNativeSession(CampusCamera.NativeSession(session));
#endif
                if (wasTracking && (!tracking || trackingInterrupted))
                {
                    generation++;
                    anchor.Reset();
                    attempt = CampusAttempt.Full;
                    repeatingForConfirmation = false;
                    Show(false);
                    firstPoseMs = 0;
                    firstSector = "";
                    lastAnchorSector = "";
                    verticalError = -1;
                    state = "Seguimiento perdido";
                    reason = "ARCore debe recuperar el seguimiento.";
                    RecordBoundary("seguimiento_perdido");
                    Debug.Log("[AncoRA Offline] Seguimiento perdido.");
                    wasTracking = false;
                }
                trackingInterrupted = false;
                if (tracking && !wasTracking)
                {
                    pointedSince = now;
                    nextAttempt = 0;
                    stillUntil = 0f;
                    state = "Buscando";
                    RecordBoundary("seguimiento_recuperado");
                }
                wasTracking = tracking;
                if (anchor.HasPose && !calibrating)
                {
                    float lerp = 1f - Mathf.Exp(-Time.unscaledDeltaTime * 2.5f);
                    campusRoot.SetPositionAndRotation(Vector3.Lerp(campusRoot.position, anchor.Target.position, lerp),
                        Quaternion.Slerp(campusRoot.rotation, anchor.Target.rotation, lerp));
                }
            }
            if (work != null && work.IsCompleted)
            {
                var finished = work;
                work = null;
                if (capturedGeneration == generation && (replayMode ? fixtureAttempt : wasTracking))
                {
                    string json = finished.Status == TaskStatus.RanToCompletion ? finished.Result : "";
                    var result = string.IsNullOrEmpty(json) ? new CampusResult { engine_error = true, reason = "Falló el motor offline." }
                        : JsonUtility.FromJson<CampusResult>(json);
                    if (fixtureAttempt) result.source = "reproducida";
                    if (capturedAttempt == CampusAttempt.Zoom) result.fallback = true;
                    bool confirmed = Apply(result, opticalPose, now);
                    bool confirmAgain = !fixtureAttempt && anchor.AwaitingConfirmation &&
                        !confirmed && !repeatingForConfirmation;
                    attempt = confirmed || fixtureAttempt ? CampusAttempt.Full : confirmAgain ? capturedAttempt :
                        CampusRetry.Next(capturedAttempt, capture.HasAlternateFraming, capture.HasZoomFraming);
                    repeatingForConfirmation = confirmAgain;
                    nextAttempt = now + CampusRetry.DelaySeconds(attempt, confirmed, confirmAgain,
                        anchor.HasPose, PowerLimited, now - pointedSince);
                    stillUntil = now + CampusRetry.StillSeconds;
                }
                else RecordDiscardedAttempt();
                if (finished.IsFaulted) Debug.LogException(finished.Exception);
            }
            if (anchor.HasPose)
            {
                UpdateEicVisibility();
                LoadNearbyModels();
            }
            UpdateOcclusion();
            UpdateRecording(now);
        }

        // Without a model on screen there is nothing to hide, so ARCore need not compute depth.
        void UpdateOcclusion()
        {
            if (recordingOcclusion == null) return;
            bool drawn = false;
            foreach (var building in buildings) drawn |= building.HasModelOnScreen;
            recordingOcclusion.SuspendForNothing(!drawn);
        }

        bool Apply(CampusResult result, Pose atCapture, float now)
        {
#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
            // The lab never moves the campus it placed; it only counts, with the cadence the result would have had.
            if (LabMode)
            {
                LabRecord(result);
                return result.accepted && anchor.HasPose;
            }
#endif
            last = result;
            lastAttempt = capturedAttempt;
            reason = result.reason ?? "";
            verticalError = -1;
            var candidate = default(Pose);
            bool valid = result.accepted && CampusPose.TryCampusToWorld(result.T_camera_map_row_major, registration.MapToCampus,
                atCapture, out candidate);
            if (result.accepted && !valid)
                reason = "Transformación de pose inválida.";
            if (valid && !replayMode)
            {
                valid = CampusPose.TryLevelCampus(candidate, atCapture.position, arOrigin.up, out var level, out verticalError);
                if (valid) candidate = level;
                else reason = $"La pose difiere {verticalError:F1}° de la vertical de ARCore.";
            }
            bool wasAligned = anchor.HasPose;
            float visibleDisplacement = valid && wasAligned && !replayMode
                ? VisibleBoxesDisplacement(candidate) : 0f;
            bool applied = false;
            if (!valid)
                anchor.ClearPending();
            else if (replayMode)
            {
                anchor.Place(candidate);
                applied = true;
            }
            else if (CampusObservation.TryCreate(result.support, result.focal_px, registration.MapToCampus, atCapture,
                candidate, result.HasStrongSupport, out var seen))
                applied = anchor.TryAdd(seen, arOrigin.up, out reason);
            else
            {
                anchor.ClearPending();
                reason = "La pose no trae puntos de apoyo.";
            }
            if (applied)
            {
                lastAnchorSector = result.candidate;
                if (!wasAligned)
                {
                    campusRoot.SetPositionAndRotation(anchor.Target.position, anchor.Target.rotation);
                    Show(true);
                    firstPoseMs = replayMode ? 0f : (now - pointedSince) * 1000f;
                    firstSector = result.candidate;
                    LoadNearbyModels();
                }
                state = "Pose confirmada";
            }
            else if (result.engine_error) state = "No se pudo localizar. Intenta otra vez";
            else state = wasAligned ? "Pose confirmada" : "Coincidencia insuficiente";
            RecordAttemptResult(result, candidate, valid, applied, visibleDisplacement, now);

            Debug.Log($"[AncoRA Offline] {State} · {Candidate} · {result.inliers} inliers · " +
                $"encuadre={(replayMode ? "reproducción" : AttemptName(capturedAttempt))} método={result.method ?? "general"} " +
                $"captura={captureMs:F1} extracción={result.extract_ms:F1} búsqueda={result.retrieval_ms:F1} " +
                $"carga={result.load_ms:F1} matching={result.match_ms:F1} pose={result.pose_ms:F1} " +
                $"intento={(now - started) * 1000f:F1} primera={firstPoseMs:F1} sectorPrimera={firstSector} " +
                $"inclinación={verticalError:F1}° · {reason}");
            return applied;
        }

        void Show(bool shown)
        {
            foreach (var b in buildings)
                b.SetVisible(shown && b.Placed && (b != eic || replayMode));
            if (shown) UpdateEicVisibility();
        }

        void UpdateEicVisibility()
        {
            if (eic == null || replayMode) return;
            var cameraInBox = eic.transform.InverseTransformPoint(arCamera.transform.position);
            bool visible = eic.Placed && ShouldShowEic(lastAnchorSector, eic.Box.HorizontalDistanceSquared(cameraInBox));
            if (eic.IsDrawn != visible) eic.SetVisible(visible);
        }

        public static bool ShouldShowEic(string latestSector, float distanceSquared) =>
            latestSector == "EIC" && distanceSquared <= 22f * 22f;

        float VisibleBoxesDisplacement(Pose candidate)
        {
            GeometryUtility.CalculateFrustumPlanes(arCamera, viewPlanes);
            var target = anchor.Target;
            float maximum = 0f;
            foreach (var building in buildings)
            {
                if (!building.IsDrawn ||
                    !GeometryUtility.TestPlanesAABB(viewPlanes,
                        new Bounds(building.transform.position, Vector3.one * building.SizeMeters.magnitude)))
                    continue;
                Vector3 half = building.SizeMeters * .5f;
                for (int corner = 0; corner < 8; corner++)
                {
                    Vector3 offset = new((corner & 1) == 0 ? -half.x : half.x,
                        (corner & 2) == 0 ? -half.y : half.y, (corner & 4) == 0 ? -half.z : half.z);
                    Vector3 local = building.LocalPosition + building.transform.localRotation * offset;
                    Vector3 point = target.position + target.rotation * local;
                    maximum = Mathf.Max(maximum, CampusAnchor.Displacement(target, candidate, point));
                }
            }
            return maximum;
        }

        void LoadNearbyModels()
        {
            float start = Time.realtimeSinceStartup;
            for (int i = 0; i < buildings.Length; i++)
            {
                if (modelsLoaded[i]) continue;
                var b = buildings[i];
                if (modelRequests[i] == null)
                {
                    var offset = b.transform.position - arCamera.transform.position;
                    bool inView = Vector3.Dot(offset.normalized, arCamera.transform.forward) > .45f;
                    if (offset.sqrMagnitude <= 22f * 22f || inView && offset.sqrMagnitude <= 55f * 55f)
                        modelRequests[i] = Resources.LoadAsync<GameObject>($"CampusModelos/{b.BuildingId}");
                    continue;
                }
                if (!modelRequests[i].isDone) continue;
                modelsLoaded[i] = true;
                if (modelRequests[i].asset is not GameObject prefab) continue;
                var instance = Instantiate(prefab, b.transform, false);
                SetModel(b, instance.transform.Find("1950"), PaseoEpoch.Y1950);
                SetModel(b, instance.transform.Find("1980"), PaseoEpoch.Y1980);
                SetModel(b, instance.transform.Find("2000"), PaseoEpoch.Y2000);
                b.SetDiagnosticBox(boxOutlines);
                modelRequests[i] = null;
                loadedModelsMs += (Time.realtimeSinceStartup - start) * 1000f;
                Debug.Log($"[AncoRA Offline] Modelo {b.BuildingId} listo; CPU acumulada={loadedModelsMs:F1} ms.");
            }
        }

        static void SetModel(PaseoMapContent b, Transform model, PaseoEpoch value)
        {
            if (model == null) return;
            model.SetParent(b.transform, false);
            if (value == PaseoEpoch.Y2000) b.SetBuildingModel(model, b.ModelStyle);
            else b.SetEpochModel(value, model);
        }

        public void ReplayNext()
        {
            if (IsRecording) return;
            if (registration?.Valid != true) return;
            if (replay?.frames == null || replay.frames.Length == 0)
            {
                try
                {
                    string json = File.Exists(ReplayPath) ? File.ReadAllText(ReplayPath) : bundledReplay?.text;
                    replay = string.IsNullOrEmpty(json) ? null : JsonUtility.FromJson<CampusReplay>(json);
                }
                catch (Exception e)
                {
                    reason = $"Reproducción inválida: {e.Message}";
                    return;
                }
                if (replay?.frames == null || replay.frames.Length == 0) return;
                replayIndex = -1;
            }
            if (!replayMode) EnterReplay();
            ResetSearch();
            replayIndex = (replayIndex + 1) % replay.frames.Length;
            var result = replay.frames[replayIndex];
            if (result == null) return;
            started = Time.realtimeSinceStartup;
            Apply(result, new Pose(arCamera.transform.position, arCamera.transform.rotation), started);
        }

        void EnterReplay()
        {
            replayMode = true;
            // Before the session stops, so no depth is left running without it.
            if (arCamera.TryGetComponent<PaseoOcclusion>(out var occlusion)) occlusion.SuspendForReplay(true);
            session.enabled = false;
            cameraManager.enabled = false;
            if (arCamera.TryGetComponent<ARCameraBackground>(out var background)) background.enabled = false;
            var driver = arCamera.GetComponent<UnityEngine.InputSystem.XR.TrackedPoseDriver>();
            if (driver != null) driver.enabled = false;
            arCamera.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            arCamera.ResetProjectionMatrix();
            arCamera.fieldOfView = 54f;
        }

        public void SolveFixture()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            if (IsRecording) return;
            if (registration?.Valid != true || work != null || !EnsureEngine()) return;
            try
            {
                using var input = new BinaryReader(File.OpenRead(FixturePath));
                if (input.BaseStream.Length != gray.Length + 4 * sizeof(float))
                    throw new InvalidDataException("La consulta debe tener intrínsecos y luminancia 640×480.");
                for (int i = 0; i < intrinsics.Length; i++) intrinsics[i] = input.ReadSingle();
                int offset = 0;
                while (offset < gray.Length)
                {
                    int n = input.Read(gray, offset, gray.Length - offset);
                    if (n == 0) throw new EndOfStreamException();
                    offset += n;
                }
                if (!replayMode) EnterReplay();
                ResetSearch();
                Array.Fill(hints, double.NaN);
                opticalPose = new Pose(arCamera.transform.position, arCamera.transform.rotation);
                capturedGeneration = generation;
                capturedAttempt = CampusAttempt.Full;
                captureMs = 0f;
                StartAttempt(Time.realtimeSinceStartup, true);
            }
            catch (IOException error) { reason = error.Message; }
#endif
        }

        public void ResumeLive()
        {
            if (!replayMode) return;
            replayMode = false;
            if (arCamera.TryGetComponent<ARCameraBackground>(out var background)) background.enabled = true;
            var driver = arCamera.GetComponent<UnityEngine.InputSystem.XR.TrackedPoseDriver>();
            if (driver != null) driver.enabled = true;
            cameraManager.enabled = true;
            session.enabled = true;
            session.Reset();
            if (arCamera.TryGetComponent<PaseoOcclusion>(out var occlusion)) occlusion.SuspendForReplay(false);
            if (!begun) Begin();
            wasTracking = false;
            ResetSearch();
        }

        void OnApplicationPause(bool value)
        {
            paused = value;
            if (value)
            {
                StopRecording("La app pasó a segundo plano.");
                CancelSample("Se pausó la cámara.");
                generation++;
                anchor.Reset();
                lastAnchorSector = "";
                attempt = CampusAttempt.Full;
                repeatingForConfirmation = false;
                firstPoseMs = 0;
                firstSector = "";
                Show(false);
                wasTracking = false;
                if (begun && !replayMode) state = "Seguimiento perdido";
            }
#if UNITY_ANDROID && !UNITY_EDITOR
            if (engine != null) engine.Call("enableHeading", !value);
#endif
        }

        void OnDestroy()
        {
            StopRecording("Se cerró la cámara.");
            ARSession.stateChanged -= OnTrackingStateChanged;
            if (cameraManager != null) cameraManager.frameReceived -= OnFrame;
            if (begun && Input.location.status != LocationServiceStatus.Stopped) Input.location.Stop();
#if UNITY_ANDROID && !UNITY_EDITOR
            var worker = engine;
            if (worker == null) return;
            (work ?? Task.FromResult("")).ContinueWith(_ =>
            {
                AndroidJNI.AttachCurrentThread();
                try { worker.Call("close"); }
                finally { worker.Dispose(); AndroidJNI.DetachCurrentThread(); }
            }, TaskScheduler.Default);
#endif
        }
    }
}
