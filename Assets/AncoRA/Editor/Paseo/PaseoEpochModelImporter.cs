#if UNITY_EDITOR
using System;
using System.IO;
using AncorRA.AR;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace AncorRA.Editor
{
    /// <summary>Portable, normalized meshes exported by Tools/ConvertirModelosEpocas.py or Blender scripts.</summary>
    internal static class PaseoEpochModelImporter
    {
        internal const string SourceRoot = "Assets/AncoRA/Paseo/_FuentesModelos";

        [Serializable] sealed class ModelData
        {
            public string source;
            public bool pbr;
            public string textureRoot;
            public float[] vertices, normals, uv, colors;
            public SubmeshData[] submeshes;
            public MaterialData[] materials;
        }

        [Serializable] sealed class SubmeshData { public int[] triangles; }

        [Serializable] sealed class MaterialData
        {
            public string name, texture, normalMap;
            public float[] color, emissive;
            public float metallic, roughness, normalScale;
            public bool isGlass;
        }

        internal static bool HasCustomModel(string buildingId, PaseoEpoch epoch) =>
            !string.IsNullOrWhiteSpace(buildingId) &&
            (epoch == PaseoEpoch.Y1950 || epoch == PaseoEpoch.Y1980 || epoch == PaseoEpoch.Y2000) &&
            File.Exists(PathFor(epoch, buildingId));

        static string PathFor(PaseoEpoch epoch, string buildingId) =>
            !string.IsNullOrWhiteSpace(buildingId)
                ? $"{SourceRoot}/{buildingId}/{PaseoEpochs.Key(epoch)}/modelo.json"
                : $"{SourceRoot}/{PaseoEpochs.Key(epoch)}/modelo.json";

        static string TextureBaseFor(ModelData data, PaseoEpoch epoch) =>
            !string.IsNullOrWhiteSpace(data.textureRoot)
                ? (data.textureRoot.EndsWith("/") ? data.textureRoot : data.textureRoot + "/")
                : $"{SourceRoot}/{PaseoEpochs.Key(epoch)}/";

        static ModelData Load(PaseoEpoch epoch, string buildingId = null)
        {
            bool custom = HasCustomModel(buildingId, epoch);
            if (!custom && epoch != PaseoEpoch.Y1950 && epoch != PaseoEpoch.Y1980)
                throw new ArgumentException($"La época {epoch} no tiene modelo importado.");
            string path = custom ? PathFor(epoch, buildingId) : PathFor(epoch, null);
            var data = JsonUtility.FromJson<ModelData>(File.ReadAllText(path));
            if (data?.vertices == null || data.vertices.Length == 0 || data.vertices.Length % 3 != 0 ||
                data.normals == null || data.normals.Length != data.vertices.Length ||
                data.uv == null || data.uv.Length != data.vertices.Length / 3 * 2 ||
                data.submeshes == null || data.materials == null || data.submeshes.Length != data.materials.Length)
                throw new InvalidDataException($"Modelo de época incompleto: {path}");
            return data;
        }

        internal static Mesh CreateMesh(PaseoEpoch epoch, string buildingId = null)
        {
            var data = Load(epoch, buildingId);
            int count = data.vertices.Length / 3;
            var vertices = new Vector3[count];
            var normals = new Vector3[count];
            var uv = new Vector2[count];
            for (int i = 0; i < count; i++)
            {
                int p = i * 3;
                vertices[i] = new Vector3(data.vertices[p], data.vertices[p + 1], data.vertices[p + 2]);
                normals[i] = new Vector3(data.normals[p], data.normals[p + 1], data.normals[p + 2]);
                uv[i] = new Vector2(data.uv[i * 2], data.uv[i * 2 + 1]);
            }
            var mesh = new Mesh
            {
                name = data.source,
                indexFormat = count > ushort.MaxValue ? IndexFormat.UInt32 : IndexFormat.UInt16,
                vertices = vertices, normals = normals, uv = uv, subMeshCount = data.submeshes.Length
            };
            if (data.colors != null && data.colors.Length == count * 3)
            {
                var colors = new Color[count];
                for (int i = 0; i < count; i++)
                {
                    int p = i * 3;
                    colors[i] = new Color(data.colors[p], data.colors[p + 1], data.colors[p + 2], 1f);
                }
                mesh.colors = colors;
            }
            for (int i = 0; i < data.submeshes.Length; i++)
                mesh.SetTriangles(data.submeshes[i].triangles, i);
            mesh.RecalculateBounds();
            return mesh;
        }

        static Texture2D LoadConfiguredTexture(string path, bool normalMap)
        {
            var importer = AssetImporter.GetAtPath(path) as TextureImporter;
            if (importer != null)
            {
                bool dirty = false;
                var targetType = normalMap ? TextureImporterType.NormalMap : TextureImporterType.Default;
                if (importer.textureType != targetType) { importer.textureType = targetType; dirty = true; }
                if (importer.sRGBTexture == normalMap) { importer.sRGBTexture = !normalMap; dirty = true; }
                if (importer.wrapMode != TextureWrapMode.Repeat) { importer.wrapMode = TextureWrapMode.Repeat; dirty = true; }
                if (dirty) importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        internal static Material[] CreateMaterials(Shader shader, PaseoEpoch epoch, string buildingId = null)
        {
            var data = Load(epoch, buildingId);
            string texBase = TextureBaseFor(data, epoch);
            bool hasVertexAO = data.colors != null && data.colors.Length == data.vertices.Length;
            var materials = new Material[data.materials.Length];
            for (int i = 0; i < materials.Length; i++)
            {
                var source = data.materials[i];
                var material = new Material(shader) { name = source.name, renderQueue = (int)RenderQueue.Geometry };
                material.SetColor("_BaseColor", new Color(source.color[0], source.color[1], source.color[2], 1f));
                if (!string.IsNullOrEmpty(source.texture))
                {
                    string path = $"{texBase}{source.texture}";
                    var texture = data.pbr ? LoadConfiguredTexture(path, normalMap: false) : AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                    if (texture == null)
                        throw new InvalidDataException($"Falta la textura del modelo de {PaseoEpochs.Label(epoch)}: {path}");
                    material.SetTexture("_BaseMap", texture);
                }
                if (data.pbr)
                {
                    material.SetFloat("_Metallic", Mathf.Clamp01(source.metallic));
                    material.SetFloat("_Smoothness", Mathf.Clamp01(1f - source.roughness));
                    material.SetFloat("_BumpScale", source.normalScale > 0f ? source.normalScale : 1f);
                    material.SetFloat("_UseVertexAO", hasVertexAO ? 1f : 0f);
                    material.SetFloat("_IsGlass", source.isGlass ? 1f : 0f);
                    if (source.emissive != null && source.emissive.Length >= 3)
                        material.SetColor("_EmissionColor", new Color(source.emissive[0], source.emissive[1], source.emissive[2], 1f));
                    if (!string.IsNullOrEmpty(source.normalMap))
                    {
                        string nrmPath = $"{texBase}{source.normalMap}";
                        var nrm = LoadConfiguredTexture(nrmPath, normalMap: true);
                        if (nrm == null)
                            throw new InvalidDataException($"Falta el mapa normal del modelo de {PaseoEpochs.Label(epoch)}: {nrmPath}");
                        material.SetTexture("_BumpMap", nrm);
                    }
                }
                materials[i] = material;
            }
            return materials;
        }
    }
}
#endif
