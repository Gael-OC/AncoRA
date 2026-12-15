using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace AncorRA.AR
{
    [Serializable]
    public sealed class CampusBoxValues
    {
        public string id;
        public float[] posicion, tamano;
        public float giro;

        public Vector3 Position => new(posicion[0], posicion[1], posicion[2]);
        public Vector3 Size => new(tamano[0], tamano[1], tamano[2]);

        public bool Valid => !string.IsNullOrEmpty(id) && Coordinates(posicion) && Coordinates(tamano) &&
            tamano.All(x => x > 0) && float.IsFinite(giro);

        static bool Coordinates(float[] v) => v?.Length == 3 && v.All(float.IsFinite);

        public static CampusBoxValues Read(PaseoMapContent building) =>
            new() { id = building.BuildingId, posicion = Pack(building.LocalPosition),
                tamano = Pack(building.SizeMeters), giro = building.LocalYaw };

        static float[] Pack(Vector3 v) => new[] { v.x, v.y, v.z };

        public void Apply(PaseoMapContent building)
        {
            building.SetPose(Position, giro, true);
            building.SetSize(Size, building.Box.Solid);
        }
    }

    [Serializable]
    public sealed class CampusBoxSet { public CampusBoxValues[] cajas; }

    [Serializable]
    public sealed class CampusBoxObservation
    {
        public int version = 1;
        public string instante_utc, dispositivo, app, vista, anclaje, firma_campus;
        public int sesion_ar;
        public long sensor_ns;
        public float[] intrinsecos_fx_fy_cx_cy, campus_world, optical_world, render_camera_world, render_projection;
        public int ancho_imagen, alto_imagen, ancho_pantalla, alto_pantalla;
        public CampusBoxValues original, anterior, ajustada;
    }

    public sealed class CampusBoxCalibration
    {
        public const string ExportFolder = "CampusCalibracionExport";
        readonly string folder;
        readonly Dictionary<string, CampusBoxValues> original;
        readonly Dictionary<string, CampusBoxValues> saved;
        public string Signature { get; }
        public int Count { get; private set; }

        public CampusBoxCalibration(string directory, string registration, PaseoMapContent[] buildings)
        {
            original = buildings.Select(CampusBoxValues.Read).ToDictionary(b => b.id, StringComparer.Ordinal);
            Signature = SignatureFor(registration, original.Values);
            folder = Path.Combine(directory, Signature);
            saved = new Dictionary<string, CampusBoxValues>(original, StringComparer.Ordinal);
            foreach (var entry in Observations())
            {
                try
                {
                    var record = JsonUtility.FromJson<CampusBoxObservation>(File.ReadAllText(Path.Combine(entry, "ajuste.json")));
                    if (record?.version != 1 || record.firma_campus != Signature || record.ajustada?.Valid != true ||
                        !saved.ContainsKey(record.ajustada.id)) continue;
                    saved[record.ajustada.id] = record.ajustada;
                    Count++;
                }
                catch (Exception error)
                {
                    Debug.LogWarning($"[AncoRA Calibración] Registro omitido: {error.Message}");
                }
            }
            foreach (var b in buildings)
                if (!ReferenceEquals(saved[b.BuildingId], original[b.BuildingId])) saved[b.BuildingId].Apply(b);
        }

        static string SignatureFor(string registration, IEnumerable<CampusBoxValues> values)
        {
            using var sha = SHA256.Create();
            var data = registration + JsonUtility.ToJson(new CampusBoxSet { cajas = values.OrderBy(v => v.id, StringComparer.Ordinal).ToArray() });
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(data))).Replace("-", "").ToLowerInvariant();
        }

        IEnumerable<string> Observations() =>
            Directory.Exists(folder)
                ? Directory.EnumerateDirectories(folder, "vista-*").OrderBy(p => p, StringComparer.Ordinal)
                : Enumerable.Empty<string>();

        public CampusBoxValues Original(string id) => original[id];
        public CampusBoxValues Saved(string id) => saved[id];

        public static Vector3 MoveFromView(Vector3 box, Matrix4x4 worldToCampus, Vector3 cameraForward,
            Vector3 cameraRight, float right, float away, float up)
        {
            Vector3 forward = Vector3.ProjectOnPlane(worldToCampus.MultiplyVector(cameraForward), Vector3.up);
            if (forward.sqrMagnitude < .04f)
                forward = Vector3.Cross(worldToCampus.MultiplyVector(cameraRight), Vector3.up);
            forward.y = 0f;
            forward.Normalize();
            return box + Vector3.Cross(Vector3.up, forward) * right + forward * away + Vector3.up * up;
        }

        public void Save(CampusBoxObservation observation, byte[] raw, byte[] screenshot)
        {
            if (observation?.ajustada?.Valid != true || !original.ContainsKey(observation.ajustada.id) ||
                observation.firma_campus != Signature || string.IsNullOrWhiteSpace(observation.vista) ||
                raw == null || raw.Length != observation.ancho_imagen * observation.alto_imagen ||
                screenshot == null || screenshot.Length == 0)
                throw new ArgumentException("La muestra está incompleta.");
            Directory.CreateDirectory(folder);
            string stamp = DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff", CultureInfo.InvariantCulture);
            string id = $"{stamp}-{Guid.NewGuid():N}";
            string temporary = Path.Combine(folder, "pendiente-" + id);
            Directory.CreateDirectory(temporary);
            try
            {
                File.WriteAllText(Path.Combine(temporary, "ajuste.json"), JsonUtility.ToJson(observation, true));
                WriteGrayImage(Path.Combine(temporary, "camara.pgm"), observation.ancho_imagen, observation.alto_imagen, raw);
                File.WriteAllBytes(Path.Combine(temporary, "pantalla.jpg"), screenshot);
                Directory.Move(temporary, Path.Combine(folder, "vista-" + id));
            }
            finally
            {
                if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
            }
            saved[observation.ajustada.id] = observation.ajustada;
            Count++;
        }

        public string CommittedBoxesJson() => JsonUtility.ToJson(new CampusBoxSet
            { cajas = saved.Values.OrderBy(v => v.id, StringComparer.Ordinal).ToArray() }, true);

        internal static void WriteGrayImage(string path, int width, int height, byte[] pixels)
        {
            using var file = File.Create(path);
            var header = Encoding.ASCII.GetBytes($"P5\n{width} {height}\n255\n");
            file.Write(header, 0, header.Length);
            file.Write(pixels, 0, pixels.Length);
        }

        public Action<string> PrepareExport()
        {
            var observations = Observations().ToArray();
            string boxesJson = CommittedBoxesJson();
            return zip => WriteZip(zip, boxesJson, observations);
        }

        static void WriteZip(string zip, string boxesJson, string[] observations)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(zip));
            using var stream = new FileStream(zip, FileMode.CreateNew);
            using var archive = new ZipArchive(stream, ZipArchiveMode.Create);
            using (var output = new StreamWriter(archive.CreateEntry("cajas.json").Open()))
                output.Write(boxesJson);
            foreach (var observation in observations)
                foreach (string name in new[] { "ajuste.json", "camara.pgm", "pantalla.jpg" })
                    archive.CreateEntryFromFile(Path.Combine(observation, name),
                        $"vistas/{Path.GetFileName(observation)}/{name}", System.IO.Compression.CompressionLevel.Fastest);
        }

        public static string ExportDirectory()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            var activity = UnityEngine.Android.AndroidApplication.currentActivity;
            using var cache = activity.Call<AndroidJavaObject>("getCacheDir");
            return Path.Combine(cache.Call<string>("getAbsolutePath"), ExportFolder);
#else
            return Path.Combine(Application.temporaryCachePath, ExportFolder);
#endif
        }

        public static void Share(string zip, string title = "Compartir calibración")
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            var activity = UnityEngine.Android.AndroidApplication.currentActivity;
            using var provider = new AndroidJavaClass("androidx.core.content.FileProvider");
            using var file = new AndroidJavaObject("java.io.File", zip);
            string authority = Application.identifier + ".campus.calibracion";
            using var uri = provider.CallStatic<AndroidJavaObject>("getUriForFile", activity, authority, file);
            using var clipClass = new AndroidJavaClass("android.content.ClipData");
            using var clip = clipClass.CallStatic<AndroidJavaObject>("newRawUri", title, uri);
            using var send = new AndroidJavaObject("android.content.Intent", "android.intent.action.SEND");
            using var mime = send.Call<AndroidJavaObject>("setType", "application/zip");
            using var extra = send.Call<AndroidJavaObject>("putExtra", "android.intent.extra.STREAM", uri);
            send.Call("setClipData", clip);
            using var grant = send.Call<AndroidJavaObject>("addFlags", 1);
            using var intent = new AndroidJavaClass("android.content.Intent");
            using var chooser = intent.CallStatic<AndroidJavaObject>("createChooser", send, title);
            activity.Call("startActivity", chooser);
#endif
        }
    }
}
