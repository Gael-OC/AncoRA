using AncorRA.AR;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.Editor
{
    // Assign references only on the temporary scene Unity processes for Play or a DEV player.
    // Nothing in Resources, no manual scene changes, no dependency in a non-development build.
    public sealed class PaseoFacadeBuild : IProcessSceneWithReport
    {
        // extraScriptingDefines applies to the player, not to the running Editor assembly.
        internal static bool Capture { get; set; }
        public int callbackOrder => 0;

        public void OnProcessScene(Scene scene, BuildReport report)
        {
#if !ANCORA_CAPTURE
            if (Capture || (report != null && (report.summary.options & BuildOptions.Development) == 0)) return;
            const string path = "Assets/AncoRA/Paseo/_Materiales/";
            Shader facade = null;
            Texture2D[] textures = null;
            var roots = scene.GetRootGameObjects();
            foreach (var root in roots)
            foreach (var content in root.GetComponentsInChildren<PaseoMapContent>(true))
            {
                if (content.BuildingId != "X1" && content.BuildingId != "Teologia" &&
                    content.BuildingId != "CienciasBasicas") continue;
                if (textures == null)
                {
                    facade = AssetDatabase.LoadAssetAtPath<Shader>(path + "Fachadas/PaseoFacade.shader");
                    if (!facade || ShaderUtil.ShaderHasError(facade))
                        throw new BuildFailedException("El shader de fachadas no está disponible.");
                    textures = new Texture2D[PaseoPeriodBuilding.TextureCount];
                    int index = 0;
                    foreach (var sample in PaseoPeriodBuilding.Samples)
                    foreach (var channel in PaseoPeriodBuilding.Channels)
                    {
                        string file = $"{path}Fachadas/{sample}_{channel}_1k.jpg";
                        var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(file);
                        if (!texture) throw new BuildFailedException($"Falta la textura {file}.");
                        textures[index++] = texture;
                    }
                    textures[index] = AssetDatabase.LoadAssetAtPath<Texture2D>(path + "Fachadas/Interiores.jpg");
                    if (!textures[index]) throw new BuildFailedException("Falta la textura de interiores.");
                }
                content.SetFacadeAssets(facade, textures);
            }
            if (textures == null) return;
            foreach (var root in roots)
            foreach (var camera in root.GetComponentsInChildren<ARCameraManager>(true))
                if (!camera.GetComponent<PaseoFacadeLight>()) camera.gameObject.AddComponent<PaseoFacadeLight>();
#endif
        }
    }
}
