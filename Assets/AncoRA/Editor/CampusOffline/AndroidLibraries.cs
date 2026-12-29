#if UNITY_EDITOR
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

namespace AncorRA.Editor
{
    /// <summary>
    /// Fetches the two Android libraries of the localizer. They are not in Git: opencv.aar is larger than GitHub allows.
    /// The APK build calls <see cref="Ensure"/>, so a new clone only needs a connection the first time.
    /// </summary>
    public static class AndroidLibraries
    {
        const string Folder = "Assets/Plugins/Android/";
        const string OpenCv = Folder + "opencv.aar";
        const string OnnxRuntime = Folder + "onnxruntime-android.aar";
        const string Maven = "https://repo.maven.apache.org/maven2/";
        const string OpenCvUrl = Maven + "org/opencv/opencv/4.12.0/opencv-4.12.0.aar";
        const string OpenCvSha = "f71846a313388d9da667a59be1e921669fcf792d1ba264b3898253ca789bc3f0";
        const string OnnxRuntimeUrl = Maven +
            "com/microsoft/onnxruntime/onnxruntime-android/1.22.0/onnxruntime-android-1.22.0.aar";
        const string OnnxRuntimeSha = "04a4617a9c797cf49225595e45b5546081cb34c86ac817581141577d3b7dbfe2";

        [MenuItem("AncoRA/Paseo/Descargar librerías de Android")]
        public static void Ensure()
        {
            Directory.CreateDirectory(Folder);
            if (!File.Exists(OnnxRuntime) || Sha256(OnnxRuntime) != OnnxRuntimeSha)
                Install(OnnxRuntimeUrl, OnnxRuntimeSha, OnnxRuntime, File.Copy);
            if (!OpenCvReady())
                Install(OpenCvUrl, OpenCvSha, OpenCv, CopyWithoutRuntime);
            Debug.Log("[AncoRA] Librerías de Android listas: OpenCV 4.12.0 y ONNX Runtime 1.22.0.");
        }

        static void Install(string url, string sha, string target, Action<string, string> copy)
        {
            string download = Path.Combine("Temp", Path.GetFileName(target) + ".descarga");
            string ready = download + ".lista";
            Directory.CreateDirectory("Temp");
            File.Delete(ready);
            try
            {
                Debug.Log($"[AncoRA] Descargando {url}");
                using (var client = new HttpClient { Timeout = TimeSpan.FromMinutes(20) })
                using (var source = client.GetStreamAsync(url).GetAwaiter().GetResult())
                using (var file = File.Create(download))
                    source.CopyTo(file);
                string found = Sha256(download);
                if (found != sha)
                    throw new InvalidDataException($"SHA-256 inesperado en {url}: {found}.");
                copy(download, ready);
                File.Delete(target);
                File.Move(ready, target);
            }
            catch (Exception e) when (e is HttpRequestException or OperationCanceledException or IOException)
            {
                throw new InvalidOperationException(
                    $"No se pudo obtener {target}. Revisa la conexión y repite «AncoRA > Paseo > Descargar librerías de Android». {e.Message}", e);
            }
            finally
            {
                File.Delete(download);
                File.Delete(ready);
            }
            AssetDatabase.ImportAsset(target, ImportAssetOptions.ForceSynchronousImport);
        }

        static bool IsCxxRuntime(string entry) =>
            entry.StartsWith("jni/", StringComparison.Ordinal) && entry.EndsWith("/libc++_shared.so", StringComparison.Ordinal);

        // Unity adds its own libc++_shared.so; a second copy makes Gradle fail.
        static void CopyWithoutRuntime(string source, string target)
        {
            using var original = ZipFile.OpenRead(source);
            using var output = ZipFile.Open(target, ZipArchiveMode.Create);
            foreach (var entry in original.Entries.Where(e => !IsCxxRuntime(e.FullName)))
            {
                var copy = output.CreateEntry(entry.FullName, System.IO.Compression.CompressionLevel.Fastest);
                copy.LastWriteTime = entry.LastWriteTime;
                using var from = entry.Open();
                using var to = copy.Open();
                from.CopyTo(to);
            }
        }

        static bool OpenCvReady()
        {
            if (!File.Exists(OpenCv)) return false;
            try
            {
                using var archive = ZipFile.OpenRead(OpenCv);
                return archive.GetEntry("jni/arm64-v8a/libopencv_java4.so") != null &&
                    !archive.Entries.Any(e => IsCxxRuntime(e.FullName));
            }
            catch (InvalidDataException) { return false; }
        }

        static string Sha256(string path)
        {
            using var hash = SHA256.Create();
            using var file = File.OpenRead(path);
            return BitConverter.ToString(hash.ComputeHash(file)).Replace("-", "").ToLowerInvariant();
        }
    }
}
#endif
