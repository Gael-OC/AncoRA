#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

namespace AncorRA.Editor
{
    /// <summary>
    /// Import settings for the brand pictures the interface draws as USS backgrounds (<c>Assets/AncoRA/Paseo/_Ui/Marca</c>:
    /// the level curves and the UCN logo). Thin lines on a transparent background need no mipmaps, no power-of-two scaling and
    /// no lossy compression, or they blur and show block artefacts. Acts only on PNGs under that folder.
    /// </summary>
    public sealed class PaseoMarcaImport : AssetPostprocessor
    {
        const string Folder = "/_Ui/Marca/";

        public static bool Applies(string assetPath) =>
            assetPath != null && assetPath.Contains(Folder) && assetPath.EndsWith(".png", System.StringComparison.OrdinalIgnoreCase);

        void OnPreprocessTexture()
        {
            if (!Applies(assetPath) || assetImporter is not TextureImporter importer)
                return;
            importer.textureType = TextureImporterType.Default;
            importer.textureShape = TextureImporterShape.Texture2D;
            importer.mipmapEnabled = false;
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.alphaSource = TextureImporterAlphaSource.FromInput;
            importer.alphaIsTransparency = true;
            importer.filterMode = FilterMode.Bilinear;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.isReadable = false;
            importer.sRGBTexture = true;
        }
    }
}
#endif
