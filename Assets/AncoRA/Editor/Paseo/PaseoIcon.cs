#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Android;
using UnityEditor.Build;
using UnityEngine;

namespace AncorRA.Editor
{
    /// <summary>
    /// Assigns the Android launcher icon (the «5E» anchor-in-viewfinder logo, white on #0062CC; see Docs/DISENO-INTERFAZ.md)
    /// from the PNGs in <c>Assets/AncoRA/Paseo/_Icono</c>, which <c>Tools/GenerarIcono.js</c> draws from the same geometry as
    /// <c>PaseoLogoShape</c>. Only the adaptive kind is set (background + foreground): Unity 6 marks the round and legacy kinds
    /// obsolete, and the app's minSdk is 26, where launchers use the adaptive icon. One source texture serves every size: Unity
    /// scales it at build time. Idempotent; <c>PaseoSetup.BuildAndroidTo</c> calls it.
    /// </summary>
    public static class PaseoIcon
    {
        const string Folder = "Assets/AncoRA/Paseo/_Icono/";
        const string Background = Folder + "icono-adaptivo-fondo.png";
        const string Foreground = Folder + "icono-adaptivo-frente.png";

        [MenuItem("AncoRA/Paseo/Aplicar ícono de la app")]
        public static void Apply()
        {
            foreach (var path in new[] { Background, Foreground })
                if (!File.Exists(path)) throw new FileNotFoundException($"Falta {path}. Genéralo con: node Tools/GenerarIcono.js");
            AssetDatabase.Refresh();
            var background = Import(Background);
            var foreground = Import(Foreground);

            var target = NamedBuildTarget.Android;
            Fill(target, AndroidPlatformIconKind.Adaptive, background, foreground);
            AssetDatabase.SaveAssets();
            Debug.Log("[Paseo] Ícono de la app asignado (adaptivo).");
        }

        static void Fill(NamedBuildTarget target, PlatformIconKind kind, params Texture2D[] textures)
        {
            var icons = PlayerSettings.GetPlatformIcons(target, kind);
            foreach (var icon in icons) icon.SetTextures(textures);
            PlayerSettings.SetPlatformIcons(target, kind, icons);
        }

        // Plain 2D texture, no mip maps, uncompressed: launcher icons must stay sharp and keep their alpha.
        static Texture2D Import(string path)
        {
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            if (importer == null) { AssetDatabase.ImportAsset(path); importer = (TextureImporter)AssetImporter.GetAtPath(path); }
            if (importer == null) throw new InvalidOperationException($"Unity no pudo importar {path}.");
            importer.textureType = TextureImporterType.Default;
            importer.alphaSource = TextureImporterAlphaSource.FromInput;
            importer.alphaIsTransparency = true;
            importer.mipmapEnabled = false;
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.maxTextureSize = 1024;
            importer.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
#endif
