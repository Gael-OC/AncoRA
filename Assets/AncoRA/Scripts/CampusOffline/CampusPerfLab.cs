#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.Rendering.Universal;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    [Serializable]
    public sealed class CampusLabStep
    {
        public string name;
        /// <summary>PaseoEpoch: 0 1950, 1 1980, 2 2000, 3 Hoy (no models).</summary>
        public int epoch;
        public bool align, localize, light, shadows, ui, record, train, filter, depth, smoke, moving;
        /// <summary>PaseoOcclusionMode.</summary>
        public int occlusion;
        public float scale, warmup, seconds;
    }

    [Serializable]
    public sealed class CampusLabPlan
    {
        public float brightness;
        /// <summary>Only runs the engine on every query and writes what it recognised.</summary>
        public bool verify;
        public bool unplugged;
        /// <summary>Recorded camera in the campus frame, row-major 4×4: where the models are placed around the phone.</summary>
        public float[] view;
        public CampusLabStep[] steps;
        public CampusLabQuery[] queries;
    }

    /// <summary>
    /// DEV only, and only when the team has pushed «perf-lab.json» to the app folder: places the campus in front of the
    /// camera and changes one thing at a time while it writes battery current, temperature, frame times and CPU per thread.
    /// </summary>
    public sealed class CampusPerfLab : MonoBehaviour
    {
        static string Root => Application.persistentDataPath;
        static string PlanPath => Path.Combine(Root, "perf-lab.json");
        public static bool Requested => PaseoDebug.Enabled && File.Exists(PlanPath);

        CampusOfflineTour tour;
        CampusOfflineUi ui;
        CampusLabPlan plan;
        CampusLabStep step;
        PaseoTrainModel train;
        float trainStart;
        readonly Dictionary<string, long> threadTicks = new();
        long processTicks;
        int frames;
        float frameMax, lastSample;
        double cpuFrame, gpuFrame;
        int frameTimings;
        readonly FrameTiming[] timing = new FrameTiming[1];
        StreamWriter samples, threads;
        float headroom = float.NaN, nextHeadroom, nextThreads;

        internal void Configure(CampusOfflineTour controller, CampusOfflineUi screens)
        {
            tour = controller;
            ui = screens;
        }

        IEnumerator Start()
        {
            try
            {
                plan = JsonUtility.FromJson<CampusLabPlan>(File.ReadAllText(PlanPath));
                CampusOfflineTour.LoadLabQueries(Path.Combine(Root, "perf-lab"), plan.queries);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                yield break;
            }
            if (plan.verify)
            {
                yield return Verify();
                yield break;
            }
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            SetBrightness(plan.brightness);
            yield return new WaitForSecondsRealtime(2f);
            ui.LabBegin();
            while (!tour.HasCameraImage) yield return null;
            yield return new WaitForSecondsRealtime(3f);
            tour.LabStart(plan.queries);
            tour.LabLocalizes = false;

            string folder = Path.Combine(Root, "perf-lab-resultados", DateTime.Now.ToString("yyyyMMdd-HHmmss"));
            Directory.CreateDirectory(folder);
            int away = 0;
            while (plan.unplugged && away < 5)
            {
                away = Battery("plugged") == 0 ? away + 1 : 0;
                ui.LabToast("Medición lista: desconecta el cable y deja el teléfono quieto.");
                yield return new WaitForSecondsRealtime(1f);
            }
            for (int left = plan.unplugged ? 20 : 0; left > 0; left--)
            {
                ui.LabToast($"Déjalo en su lugar. La medición empieza en {left} s.");
                yield return new WaitForSecondsRealtime(1f);
            }
            // The models are placed from the camera pose, which means nothing until ARCore follows.
            while (ARSession.state != ARSessionState.SessionTracking)
            {
                ui.LabToast("Para medir, apunta a un lugar con detalles.");
                yield return new WaitForSecondsRealtime(1f);
            }

            var occlusion = tour.Camera.GetComponent<PaseoOcclusion>();
            var light = tour.Camera.GetComponent<PaseoFacadeLight>();
            var cameraData = tour.Camera.GetUniversalAdditionalCameraData();
            var pipeline = UniversalRenderPipeline.asset;
            var initialOcclusion = occlusion != null ? occlusion.Preferred : PaseoOcclusionMode.Off;
            string previousWalk = tour.LabLastWalk;
            float initialScale = pipeline.renderScale;
            bool initialDepth = pipeline.supportsCameraDepthTexture;

            samples = new StreamWriter(Path.Combine(folder, "muestras.csv"));
            samples.WriteLine("paso,nombre,t,calentando,corriente_ua,voltaje_mv,bateria_c,nivel,enchufado,estado_termico," +
                "margen_termico,fps,cuadro_max_ms,cpu_cuadro_ms,gpu_cuadro_ms,cpu_proceso_pct,cur0,cur4,cur7," +
                "intentos,aceptados,intento_ms,extraccion_ms,emparejar_ms,pose_ms,memoria_unity_mb,pss_mb,carga_ua_h," +
                "seguimiento,mallas_visibles");
            threads = new StreamWriter(Path.Combine(folder, "hilos.csv"));
            threads.WriteLine("paso,nombre,t,hilo,cpu_pct");

            for (int i = 0; i < plan.steps.Length; i++)
            {
                step = plan.steps[i];
                tour.LabForget();
                tour.LabLocalizes = step.localize;
                ui.LabSetEpoch((PaseoEpoch)step.epoch);
                ui.LabSetUiVisible(step.ui);
                if (step.record) tour.StartRecording();
                trainStart = Time.realtimeSinceStartup;
                float from = Time.realtimeSinceStartup;
                bool measuring = false;
                lastSample = from;
                frames = 0;
                frameMax = 0f;
                tour.LabResetCounters();
                SampleThreads(i, 0f, false);
                while (Time.realtimeSinceStartup - from < step.warmup + step.seconds)
                {
                    // Settings the walk could undo are put back every second.
                    if (step.moving) tour.LabIgnoreStillness();
                    if (step.align && !tour.Aligned && ARSession.state == ARSessionState.SessionTracking)
                        tour.LabPlace(View());
                    if (occlusion != null && occlusion.Preferred != (PaseoOcclusionMode)step.occlusion)
                        occlusion.Preview((PaseoOcclusionMode)step.occlusion);
                    if (light != null && light.enabled != step.light) light.enabled = step.light;
                    foreach (var shadow in FindObjectsByType<PaseoFacadeShadow>(FindObjectsInactive.Include))
                        if (shadow.enabled != step.shadows) shadow.enabled = step.shadows;
                    cameraData.renderPostProcessing = step.filter && step.epoch != (int)PaseoEpoch.Actualidad;
                    pipeline.supportsCameraDepthTexture = step.depth && initialDepth;
                    pipeline.renderScale = step.scale > 0f ? step.scale : 1f;
                    if (!measuring && Time.realtimeSinceStartup - from >= step.warmup)
                    {
                        measuring = true;
                        tour.LabResetCounters();
                        SampleThreads(i, 0f, false);
                        nextThreads = Time.realtimeSinceStartup + 10f;
                        lastSample = Time.realtimeSinceStartup;
                        frames = 0;
                        frameMax = 0f;
                    }
                    yield return new WaitForSecondsRealtime(1f);
                    Sample(i, Time.realtimeSinceStartup - from, !measuring);
                    if (measuring && Time.realtimeSinceStartup >= nextThreads)
                    {
                        SampleThreads(i, Time.realtimeSinceStartup - from, true);
                        nextThreads = Time.realtimeSinceStartup + 10f;
                    }
                }
                SampleThreads(i, Time.realtimeSinceStartup - from, true);
                if (step.record)
                {
                    tour.StopRecording("Fin del paso de medición.");
                    tour.LabDiscardRecording(previousWalk);
                }
                samples.Flush();
                threads.Flush();
            }

            step = null;
            train?.Dispose();
            train = null;
            if (occlusion != null) occlusion.Preview(initialOcclusion);
            if (light != null) light.enabled = true;
            pipeline.renderScale = initialScale;
            pipeline.supportsCameraDepthTexture = initialDepth;
            foreach (var shadow in FindObjectsByType<PaseoFacadeShadow>(FindObjectsInactive.Include))
                shadow.enabled = true;
            ui.LabSetUiVisible(true);
            ui.LabSetEpoch(PaseoEpochs.Default);
            tour.LabStop();
            samples.Dispose();
            threads.Dispose();
            samples = threads = null;
            File.WriteAllText(Path.Combine(folder, "listo.txt"), "ok\n");
            // One run per push of the plan: the next opening of the app is a normal one.
            File.Delete(PlanPath);
            SetBrightness(-1f);
            ui.LabToast("Medición terminada. Ya puedes conectar el cable.");
            PaseoHaptics.Settle();
        }

        Matrix4x4 View()
        {
            var m = new Matrix4x4();
            for (int r = 0; r < 4; r++)
                for (int c = 0; c < 4; c++)
                    m[r, c] = plan.view[r * 4 + c];
            return m;
        }

        void Update()
        {
            frames++;
            frameMax = Mathf.Max(frameMax, Time.unscaledDeltaTime);
            FrameTimingManager.CaptureFrameTimings();
            if (FrameTimingManager.GetLatestTimings(1, timing) == 1)
            {
                cpuFrame += timing[0].cpuFrameTime;
                gpuFrame += timing[0].gpuFrameTime;
                frameTimings++;
            }
            if (step == null || !step.train) { train?.Hide(); return; }
            train ??= new PaseoTrainModel(tour.CampusRoot);
            train.PrepareAudio();
            float seconds = (Time.realtimeSinceStartup - trainStart) % PaseoTrainPass.Duration;
            train.Move(PaseoTrainPass.RearAt(seconds), seconds, tour.Camera);
            // Smoke on its own, to tell its cost apart from the coaches'.
            foreach (var plume in tour.CampusRoot.GetComponentsInChildren<ParticleSystemRenderer>(true))
                plume.enabled = step.smoke;
        }

        IEnumerator Verify()
        {
            string folder = Path.Combine(Root, "perf-lab-resultados", DateTime.Now.ToString("yyyyMMdd-HHmmss"));
            Directory.CreateDirectory(folder);
            yield return new WaitForSecondsRealtime(3f);
            using (var output = new StreamWriter(Path.Combine(folder, "verificacion.jsonl")))
                foreach (var query in plan.queries)
                {
                    var work = tour.LabSolve(query);
                    if (work == null) break;
                    while (!work.IsCompleted) yield return null;
                    string json = work.Status == System.Threading.Tasks.TaskStatus.RanToCompletion
                        ? work.Result : "{\"engine_error\":true}";
                    output.WriteLine($"{{\"consulta\":\"{query.file}\",\"resultado\":{json}}}");
                    output.Flush();
                }
            File.WriteAllText(Path.Combine(folder, "listo.txt"), "listo");
            File.Delete(PlanPath);
        }

        static string F(double value) => value.ToString("0.###", CultureInfo.InvariantCulture);

        void Sample(int index, float time, bool warming)
        {
            float now = Time.realtimeSinceStartup;
            float span = Mathf.Max(.001f, now - lastSample);
            lastSample = now;
            long ticks = Ticks("/proc/self/stat", out _);
            // Android counts CPU time in hundredths of a second.
            double processPct = processTicks > 0 ? (ticks - processTicks) / span : 0;
            processTicks = ticks;
            if (now >= nextHeadroom)
            {
                nextHeadroom = now + 10f;
                headroom = Headroom();
            }
            int attempts = tour.LabAttempts;
            float per = attempts > 0 ? 1f / attempts : 0f;
            var line = new StringBuilder();
            line.Append(index).Append(',').Append(step.name).Append(',').Append(F(time)).Append(',').Append(warming ? 1 : 0)
                .Append(',').Append(Current(2)).Append(',').Append(Battery("voltage"))
                .Append(',').Append(F(Battery("temperature") / 10.0)).Append(',').Append(Battery("level"))
                .Append(',').Append(Battery("plugged")).Append(',').Append(ThermalStatus()).Append(',').Append(F(headroom))
                .Append(',').Append(F(frames / span)).Append(',').Append(F(frameMax * 1000f))
                .Append(',').Append(F(frameTimings > 0 ? cpuFrame / frameTimings : 0))
                .Append(',').Append(F(frameTimings > 0 ? gpuFrame / frameTimings : 0))
                .Append(',').Append(F(processPct));
            // The app may read the current clock of each cluster, but not the thermal cap.
            foreach (int core in new[] { 0, 4, 7 })
                line.Append(',').Append(ReadText($"/sys/devices/system/cpu/cpu{core}/cpufreq/scaling_cur_freq"));
            line.Append(',').Append(attempts).Append(',').Append(tour.LabAccepted)
                .Append(',').Append(F(tour.LabTotalMs * per)).Append(',').Append(F(tour.LabExtractMs * per))
                .Append(',').Append(F(tour.LabMatchMs * per)).Append(',').Append(F(tour.LabPoseMs * per))
                .Append(',').Append(F(Profiler.GetTotalAllocatedMemoryLong() / 1048576.0))
                .Append(',').Append(F(Pss() / 1024.0)).Append(',').Append(Current(1))
                .Append(',').Append(ARSession.state == ARSessionState.SessionTracking ? 1 : 0)
                .Append(',').Append(VisibleMeshes());
            samples.WriteLine(line.ToString());
            frames = frameTimings = 0;
            frameMax = 0f;
            cpuFrame = gpuFrame = 0;
        }

        // Says what each step really drew.
        int VisibleMeshes()
        {
            int count = 0;
            foreach (var mesh in tour.CampusRoot.GetComponentsInChildren<MeshRenderer>())
                if (mesh.isVisible) count++;
            return count;
        }

        void SampleThreads(int index, float time, bool write)
        {
            var current = new Dictionary<string, long>();
            var spent = new Dictionary<string, double>();
            string[] tasks;
            try { tasks = Directory.GetDirectories("/proc/self/task"); }
            catch (Exception) { return; }
            foreach (var task in tasks)
            {
                long ticks = Ticks(task + "/stat", out string name);
                if (name == null) continue;
                string key = Path.GetFileName(task) + "|" + name;
                current[key] = ticks;
                if (threadTicks.TryGetValue(key, out long before) && ticks > before)
                    spent[name] = (spent.TryGetValue(name, out var sum) ? sum : 0) + ticks - before;
            }
            float since = Time.realtimeSinceStartup - threadsSampled;
            threadsSampled = Time.realtimeSinceStartup;
            threadTicks.Clear();
            foreach (var pair in current) threadTicks[pair.Key] = pair.Value;
            if (!write || since <= 0f) return;
            foreach (var pair in spent)
                if (pair.Value / since >= .5)
                    threads.WriteLine($"{index},{step.name},{F(time)},{pair.Key.Replace(',', ' ')},{F(pair.Value / since)}");
        }

        float threadsSampled;

        static long Ticks(string path, out string name)
        {
            name = null;
            try
            {
                string stat = File.ReadAllText(path);
                int open = stat.IndexOf('('), close = stat.LastIndexOf(')');
                name = stat.Substring(open + 1, close - open - 1);
                var fields = stat.Substring(close + 2).Split(' ');
                return long.Parse(fields[11]) + long.Parse(fields[12]);
            }
            catch (Exception)
            {
                name = null;
                return 0;
            }
        }

        static string ReadText(string path)
        {
            try { return File.ReadAllText(path).Trim(); }
            catch (Exception) { return ""; }
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        static int Battery(string extra)
        {
            using var filter = new AndroidJavaObject("android.content.IntentFilter", "android.intent.action.BATTERY_CHANGED");
            using var intent = UnityEngine.Android.AndroidApplication.currentActivity
                .Call<AndroidJavaObject>("registerReceiver", null, filter);
            return intent?.Call<int>("getIntExtra", extra, -1) ?? -1;
        }

        static int Current(int property)
        {
            using var manager = UnityEngine.Android.AndroidApplication.currentActivity
                .Call<AndroidJavaObject>("getSystemService", "batterymanager");
            return manager.Call<int>("getIntProperty", property);
        }

        static int ThermalStatus()
        {
            using var power = UnityEngine.Android.AndroidApplication.currentActivity
                .Call<AndroidJavaObject>("getSystemService", "power");
            try { return power.Call<int>("getCurrentThermalStatus"); }
            catch (AndroidJavaException) { return -1; }
        }

        static float Headroom()
        {
            using var power = UnityEngine.Android.AndroidApplication.currentActivity
                .Call<AndroidJavaObject>("getSystemService", "power");
            try { return power.Call<float>("getThermalHeadroom", 0); }
            catch (AndroidJavaException) { return float.NaN; }
        }

        static long Pss()
        {
            using var debug = new AndroidJavaClass("android.os.Debug");
            return debug.CallStatic<long>("getPss");
        }

        static void SetBrightness(float value)
        {
            var activity = UnityEngine.Android.AndroidApplication.currentActivity;
            UnityEngine.Android.AndroidApplication.InvokeOnUIThread(() =>
            {
                using var window = activity.Call<AndroidJavaObject>("getWindow");
                using var attributes = window.Call<AndroidJavaObject>("getAttributes");
                attributes.Set("screenBrightness", value);
                window.Call("setAttributes", attributes);
            });
        }
#else
        static int Battery(string extra) => 0;
        static int Current(int property) => 0;
        static int ThermalStatus() => 0;
        static float Headroom() => float.NaN;
        static long Pss() => 0;
        static void SetBrightness(float value) { }
#endif

        void OnDestroy()
        {
            samples?.Dispose();
            threads?.Dispose();
            train?.Dispose();
        }
    }
}
#endif
