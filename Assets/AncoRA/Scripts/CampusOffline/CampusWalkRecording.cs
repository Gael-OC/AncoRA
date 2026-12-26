using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using CompressionLevel = System.IO.Compression.CompressionLevel;

namespace AncorRA.AR
{
    [Serializable]
    public sealed class CampusWalkBox
    {
        public CampusBoxValues caja;
        public bool visible;
        public EdificioFacadeFrame.Section[] secciones_normalizadas;
    }

    [Serializable]
    public sealed class CampusWalkEntry
    {
        public string tipo, utc, app, dispositivo, firma_campus, estado, tracking, edificio_inicial,
            edificio_ancla, motivo, encuadre, epoca, oclusion, consulta;
        public float segundos, inclinacion_grados, max_desplazamiento_cajas_visibles_m;
        public int sesion_ar, intento, ancho, alto;
        public long sensor_ns;
        public bool alineado, aplicado;
        public float[] camara_world, proyeccion, campus_world, objetivo_world, propuesta_world, intrinsecos;
        public int[] limites_imagen;
        public CampusResult resultado;
        public CampusWalkBox[] cajas;
    }

    public sealed class CampusWalkRecording
    {
        public const float Interval = 1f;
        const float MaxSeconds = 20 * 60;
        const long MaxBytes = 240L * 1024 * 1024;
        readonly float started;
        readonly string directory;
        Task frameWrite = Task.CompletedTask;
        int frames;
        long bytes;

        public bool Active { get; private set; } = true;
        public string DirectoryPath => directory;
        public Task PendingWrite => frameWrite;
        public int Frames => frameWrite.IsCompletedSuccessfully ? frames : Mathf.Max(0, frames - 1);
        public bool ReadyForFrame => frameWrite.IsCompleted;
        public bool ReachedLimit(float now) => now - started >= MaxSeconds || bytes >= MaxBytes;

        public CampusWalkRecording(string root, float now, CampusWalkEntry metadata)
        {
            started = now;
            directory = Path.Combine(root, $"recorrido-{DateTime.UtcNow:yyyyMMdd-HHmmss-fffffff}-{Guid.NewGuid():N}");
            Directory.CreateDirectory(directory);
            metadata.tipo = "inicio";
            Write(metadata, now);
        }

        void Stamp(CampusWalkEntry entry, float now)
        {
            entry.utc = DateTime.UtcNow.ToString("o");
            entry.segundos = now - started;
        }

        public void Write(CampusWalkEntry entry, float now)
        {
            Stamp(entry, now);
            File.AppendAllText(Path.Combine(directory, "eventos.jsonl"), JsonUtility.ToJson(entry) + "\n");
        }

        public void SaveQuery(CampusWalkEntry entry, float now, byte[] pixels)
        {
            string folder = Path.Combine(directory, "consultas");
            Directory.CreateDirectory(folder);
            string name = $"{entry.intento:D5}.pgm";
            string path = Path.Combine(folder, name);
            CampusBoxCalibration.WriteGrayImage(path + ".pendiente", entry.ancho, entry.alto, pixels);
            File.Move(path + ".pendiente", path);
            Interlocked.Add(ref bytes, pixels.Length);
            entry.consulta = "consultas/" + name;
            Write(entry, now);
        }

        public void SaveFrame(CampusWalkEntry entry, float now, byte[] jpeg) => SaveFrame(entry, now, () => jpeg);

        /// <summary><paramref name="encode"/> runs with the write, off the main thread.</summary>
        public void SaveFrame(CampusWalkEntry entry, float now, Func<byte[]> encode)
        {
            if (!Active || !ReadyForFrame) return;
            frameWrite.GetAwaiter().GetResult();
            Stamp(entry, now);
            string json = JsonUtility.ToJson(entry, true);
            string folder = Path.Combine(directory, "fotos");
            string target = Path.Combine(folder, $"{++frames:D5}");
            frameWrite = Task.Run(() =>
            {
                byte[] jpeg = encode();
                Interlocked.Add(ref bytes, jpeg.Length);
                string pending = target + ".pendiente";
                Directory.CreateDirectory(pending);
                File.WriteAllBytes(Path.Combine(pending, "pantalla.jpg"), jpeg);
                File.WriteAllText(Path.Combine(pending, "vista.json"), json);
                Directory.Move(pending, target);
            });
        }

        public void Stop(CampusWalkEntry entry, float now)
        {
            if (!Active) return;
            Active = false;
            entry.tipo = "fin";
            Write(entry, now);
        }

        public static string Latest(string root) => Directory.Exists(root)
            ? Directory.EnumerateDirectories(root, "recorrido-*")
                .Where(path => File.Exists(Path.Combine(path, "eventos.jsonl")))
                .OrderByDescending(path => path, StringComparer.Ordinal).FirstOrDefault()
            : null;

        public static void Export(string directory, string zip)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(zip));
            string partial = zip + ".pendiente";
            try
            {
                using (var stream = new FileStream(partial, FileMode.CreateNew))
                using (var archive = new ZipArchive(stream, ZipArchiveMode.Create))
                {
                    foreach (var path in Directory.EnumerateFiles(directory, "*", SearchOption.AllDirectories))
                    {
                        string relative = Path.GetRelativePath(directory, path).Replace('\\', '/');
                        if (relative.Split('/').Any(part => part.EndsWith(".pendiente", StringComparison.Ordinal))) continue;
                        archive.CreateEntryFromFile(path, relative,
                            relative.EndsWith(".jpg", StringComparison.Ordinal) ? CompressionLevel.NoCompression : CompressionLevel.Fastest);
                    }
                }
                File.Move(partial, zip);
            }
            finally
            {
                if (File.Exists(partial)) File.Delete(partial);
            }
        }
    }
}
