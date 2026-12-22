#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

namespace AncorRA.Editor
{
    /// <summary>
    /// Import settings for the brand pictures the interface draws as USS backgrounds (<c>Assets/AncoRA/Paseo/_Ui/Marca</c>:
    /// the level curves and the UCN logo). Thin lines on a transparent background need no mipmaps, no power-of-two scaling and
    /// no lossy compression, or they blur and show block artefacts. Acts only on PNGs under that folder and on the
    /// pictures of design «Enlozado» (<c>_Ui/Enlozado</c>: PNGs the same way, the two drawn backgrounds compressed).
    /// </summary>
    public sealed class PaseoMarcaImport : AssetPostprocessor
    {
        const string Folder = "/_Ui/Marca/";
        const string Enamel = "/_Ui/Enlozado/";

        public static bool Applies(string assetPath) =>
            assetPath != null && (assetPath.Contains(Folder) || assetPath.Contains(Enamel)) &&
            assetPath.EndsWith(".png", System.StringComparison.OrdinalIgnoreCase);

        static bool IsBackground(string assetPath) =>
            assetPath != null && assetPath.Contains(Enamel) && assetPath.EndsWith(".jpg", System.StringComparison.OrdinalIgnoreCase);

        void OnPreprocessTexture()
        {
            bool background = IsBackground(assetPath);
            if ((!Applies(assetPath) && !background) || assetImporter is not TextureImporter importer)
                return;
            importer.textureType = TextureImporterType.Default;
            importer.textureShape = TextureImporterShape.Texture2D;
            importer.mipmapEnabled = false;
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.alphaSource = TextureImporterAlphaSource.FromInput;
            importer.alphaIsTransparency = true;
            importer.filterMode = FilterMode.Bilinear;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.textureCompression = background ? TextureImporterCompression.CompressedHQ : TextureImporterCompression.Uncompressed;
            importer.maxTextureSize = background ? 4096 : 2048;
            importer.isReadable = false;
            importer.sRGBTexture = true;
        }
    }
}
#endif
