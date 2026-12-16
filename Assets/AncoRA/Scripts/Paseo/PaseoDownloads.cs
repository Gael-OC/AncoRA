#if UNITY_ANDROID && DEVELOPMENT_BUILD && !UNITY_EDITOR
using System;
using System.IO;
using UnityEngine;

namespace AncorRA.AR
{
    internal static class PaseoDownloads
    {
        public static void WriteFile(string path, AndroidJavaObject output)
        {
            using var input = File.OpenRead(path);
            var chunk = new byte[256 * 1024];
            var signed = new sbyte[chunk.Length];
            int read;
            while ((read = input.Read(chunk, 0, chunk.Length)) > 0)
            {
                Buffer.BlockCopy(chunk, 0, signed, 0, read);
                output.Call("write", signed, 0, read);
            }
            output.Call("close");
        }

        public static bool Exists(string path, string relativeDirectory)
        {
            var activity = UnityEngine.Android.AndroidApplication.currentActivity;
            using var resolver = activity.Call<AndroidJavaObject>("getContentResolver");
            using var downloads = new AndroidJavaClass("android.provider.MediaStore$Downloads");
            using var collection = downloads.GetStatic<AndroidJavaObject>("EXTERNAL_CONTENT_URI");
            using var cursor = resolver.Call<AndroidJavaObject>("query", collection, new[] { "_size", "is_pending" },
                "_display_name=? AND relative_path=?", new[] { Path.GetFileName(path), relativeDirectory.TrimEnd('/') + "/" }, null);
            return cursor != null && cursor.Call<bool>("moveToFirst") && cursor.Call<int>("getInt", 1) == 0 &&
                cursor.Call<long>("getLong", 0) == new FileInfo(path).Length;
        }

        // MediaStore.Downloads (API 29+), as PaseoShare: the app adds files of its own without a storage permission.
        public static void Copy(string path, string relativeDirectory)
        {
            string name = Path.GetFileName(path);
            // MediaStore appends the extension of the mime type when the name lacks it; octet-stream leaves the name alone.
            string mime = name.EndsWith(".png", StringComparison.Ordinal) ? "image/png" :
                name.EndsWith(".mp4", StringComparison.Ordinal) ? "video/mp4" : "application/octet-stream";
            // Unity owns currentActivity: it must not be disposed.
            var activity = UnityEngine.Android.AndroidApplication.currentActivity;
            using var resolver = activity.Call<AndroidJavaObject>("getContentResolver");
            using var values = new AndroidJavaObject("android.content.ContentValues");
            values.Call("put", "_display_name", name);
            values.Call("put", "mime_type", mime);
            values.Call("put", "relative_path", relativeDirectory);
            using var pending = new AndroidJavaObject("java.lang.Integer", 1);
            values.Call("put", "is_pending", pending);
            using var downloads = new AndroidJavaClass("android.provider.MediaStore$Downloads");
            using var collection = downloads.GetStatic<AndroidJavaObject>("EXTERNAL_CONTENT_URI");
            // Reuse the app-owned row on retry; leave no duplicate or partial file in Downloads.
            string[] args = { name, relativeDirectory.TrimEnd('/') + "/" };
            AndroidJavaObject existing = null;
            using (var cursor = resolver.Call<AndroidJavaObject>("query", collection, new[] { "_id" }, "_display_name=? AND relative_path=?", args, null))
                if (cursor != null && cursor.Call<bool>("moveToFirst"))
                {
                    using var contentUris = new AndroidJavaClass("android.content.ContentUris");
                    existing = contentUris.CallStatic<AndroidJavaObject>("withAppendedId", collection, cursor.Call<long>("getLong", 0));
                }
            using var uri = existing ?? resolver.Call<AndroidJavaObject>("insert", collection, values)
                            ?? throw new IOException("MediaStore no creó el archivo en Descargas.");
            try
            {
                resolver.Call<int>("update", uri, values, null, null);
                using (var output = resolver.Call<AndroidJavaObject>("openOutputStream", uri, "wt")
                    ?? throw new IOException("No se pudo abrir el archivo de Descargas."))
                    WriteFile(path, output);
                using var finished = new AndroidJavaObject("android.content.ContentValues");
                using var published = new AndroidJavaObject("java.lang.Integer", 0);
                finished.Call("put", "is_pending", published);
                resolver.Call<int>("update", uri, finished, null, null);
            }
            catch
            {
                resolver.Call<int>("delete", uri, null, null);
                throw;
            }
        }
    }
}
#endif
