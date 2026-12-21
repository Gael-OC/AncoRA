#if UNITY_EDITOR
using System.IO;
using System.Linq;
using AncorRA.AR;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace AncorRA.Editor
{
    /// <summary>Renders the actual baked PBR meshes (from scene or CampusModelos prefabs) without starting AR.</summary>
    public static class PaseoDemoPreview
    {
        [MenuItem("AncoRA/Paseo/Exportar vista previa de edificios demo")]
        public static void Export()
        {
            const string folder = "Builds/Demo";
            Directory.CreateDirectory(folder);
            var source = EditorSceneManager.OpenScene("Assets/Scenes/PaseoIngenieria.unity");
            var contents = Object.FindObjectsByType<PaseoMapContent>(FindObjectsInactive.Include)
                .OrderBy(c => c.BuildingId).ToArray();
            var preview = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            UnityEngine.SceneManagement.SceneManager.SetActiveScene(preview);
            var groundMaterial = new Material(Shader.Find(PaseoBuildingModelBuilder.ShaderName)) { renderQueue = (int)RenderQueue.Geometry };
            groundMaterial.SetColor("_BaseColor", new Color(0.75f, 0.80f, 0.73f));
            try
            {
                var camera = new GameObject("Cámara de vista previa").AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.88f, 0.91f, 0.90f);
                camera.orthographic = true;
                camera.nearClipPlane = 0.1f;
                camera.farClipPlane = 200f;
                camera.allowHDR = false;
                camera.allowMSAA = false;
                camera.cullingMask = 1 << 31;
                var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
                ground.name = "Suelo de vista previa";
                ground.layer = 31;
                ground.transform.position = new Vector3(0f, -0.2f, 0f);
                ground.transform.localScale = new Vector3(150f, 0.3f, 150f);
                ground.GetComponent<Renderer>().sharedMaterial = groundMaterial;

                for (int i = 0; i < contents.Length; i++)
                {
                    var c = contents[i];
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Resources/CampusModelos/{c.BuildingId}.prefab");
                    Transform ModelForEpoch(PaseoEpoch e)
                    {
                        if (e == PaseoEpoch.Y2000 && c.BuildingModel != null) return c.BuildingModel;
                        if (e != PaseoEpoch.Y2000 && c.OwnEpochModel(e) != null) return c.OwnEpochModel(e);
                        return prefab != null ? prefab.transform.Find(PaseoEpochs.Key(e)) : null;
                    }

                    camera.orthographicSize = Mathf.Max(c.SizeMeters.x, c.SizeMeters.z) * 0.55f;
                    camera.transform.position = new Vector3(c.SizeMeters.x * 1.15f, c.SizeMeters.y * 2.1f, c.SizeMeters.x * 1.4f);
                    camera.transform.LookAt(new Vector3(0f, (c.SizeMeters.y + c.ModelMargin) / 2f, 0f));

                    var m2000 = ModelForEpoch(PaseoEpoch.Y2000);
                    if (m2000 != null)
                        RenderModel(camera, c, m2000, $"{folder}/{c.BuildingId}.png", 1f);
                    foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980 })
                    {
                        var m = ModelForEpoch(epoch);
                        if (m != null)
                        {
                            RenderModel(camera, c, m, $"{folder}/{c.BuildingId}-{PaseoEpochs.Key(epoch)}.png", 1f);
                            RenderModel(camera, c, m, $"{folder}/{c.BuildingId}-{PaseoEpochs.Key(epoch)}-a-medias.png", 0.5f);
                        }
                    }
                }

                foreach (var c in contents)
                {
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Resources/CampusModelos/{c.BuildingId}.prefab");
                    var model = c.BuildingModel != null ? c.BuildingModel : (prefab != null ? prefab.transform.Find(PaseoEpochs.Key(PaseoEpoch.Y2000)) : null);
                    if (model == null) continue;
                    var holder = new GameObject(c.BuildingId);
                    holder.transform.position = c.LocalPosition;
                    holder.transform.localRotation = Quaternion.Euler(0f, c.LocalYaw, 0f);
                    var clone = Object.Instantiate(model.gameObject, holder.transform, false);
                    clone.transform.localPosition = PaseoMapContent.ModelPosition(c.ModelMargin);
                    clone.transform.localScale = PaseoMapContent.ModelScale(c.SizeMeters, c.ModelMargin);
                    clone.layer = 31;
                    clone.SetActive(true);
                }
                camera.orthographicSize = 48f;
                camera.transform.position = new Vector3(70f, 65f, 60f);
                camera.transform.LookAt(new Vector3(0f, 2f, -10f));
                Render(camera, $"{folder}/Campus.png", 1600, 1100);
                Debug.Log($"[AncoRA] Vistas previas guardadas en {Path.GetFullPath(folder)}.");
            }
            finally
            {
                Object.DestroyImmediate(groundMaterial);
                EditorSceneManager.CloseScene(preview, true);
                UnityEngine.SceneManagement.SceneManager.SetActiveScene(source);
            }
        }

        static void RenderModel(Camera camera, PaseoMapContent c, Transform model, string file, float reveal)
        {
            var clone = Object.Instantiate(model.gameObject);
            clone.SetActive(true);
            clone.layer = 31;
            clone.transform.position = new Vector3(0f, (c.SizeMeters.y + c.ModelMargin) / 2f, 0f);
            clone.transform.rotation = Quaternion.identity;
            clone.transform.localScale = PaseoMapContent.ModelScale(c.SizeMeters, c.ModelMargin);
            if (reveal < 1f)
            {
                var block = new MaterialPropertyBlock();
                var bounds = clone.GetComponent<MeshFilter>().sharedMesh.bounds;
                block.SetVector("_RevealRange", new Vector4(bounds.min.y - 0.05f, bounds.max.y + 0.05f, 0f, 0f));
                block.SetFloat("_Reveal", reveal);
                clone.GetComponent<Renderer>().SetPropertyBlock(block);
            }
            Render(camera, file, 1280, 900);
            Object.DestroyImmediate(clone);
        }

        static void Render(Camera camera, string file, int width, int height)
        {
            var target = RenderTexture.GetTemporary(width, height, 24, RenderTextureFormat.ARGB32);
            var previous = RenderTexture.active;
            var texture = new Texture2D(width, height, TextureFormat.RGB24, false);
            try
            {
                camera.targetTexture = target;
                camera.Render();
                RenderTexture.active = target;
                texture.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                texture.Apply();
                File.WriteAllBytes(file, texture.EncodeToPNG());
            }
            finally
            {
                camera.targetTexture = null;
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
                Object.DestroyImmediate(texture);
            }
        }
    }
}
#endif
