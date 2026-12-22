#if UNITY_EDITOR || DEVELOPMENT_BUILD
using UnityEngine;

namespace AncorRA.AR
{
    internal static class PaseoPeriodRenderer
    {
        public enum Surface { Metal, Plaster, Street, Campus, Gallery }

        public static Material Finish(Vector3 metres, Surface surface)
        {
            var material = new Material(Resources.Load<Shader>("PaseoSteamMetal"));
            material.SetVector("_Meters", new Vector4(metres.x, metres.y, metres.z, (float)surface));
            return material;
        }

        public static Mesh Upload(PaseoPeriodMesh source, string name, Vector3 metres, bool detailed = false)
        {
            var vertices = new Vector3[source.Positions.Count];
            var normals = new Vector3[vertices.Length];
            var colors = new Color32[vertices.Length];
            for (int i = 0; i < vertices.Length; i++)
            {
                var p = source.Positions[i];
                var n = source.Normals[i];
                int c = source.Colors[i];
                vertices[i] = new Vector3(p.X / metres.x, p.Y / metres.y, p.Z / metres.z);
                normals[i] = new Vector3(n.X * metres.x, n.Y * metres.y, n.Z * metres.z).normalized;
                // Alpha selects the finish on opaque geometry.
                byte finish = (c & PaseoPeriodMesh.GlassFlag) != 0 ? (byte)255
                    : (c & PaseoPeriodMesh.BrickFlag) != 0 ? (byte)96 : (byte)0;
                colors[i] = new Color32((byte)(c >> 16), (byte)(c >> 8), (byte)c, finish);
            }
            var mesh = new Mesh { name = name };
            if (vertices.Length > 65535) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.normals = normals;
#if !ANCORA_CAPTURE
            if (detailed && source is PaseoPeriodBuilding facade)
            {
                var rooms = facade.RoomCoordinates();
                var uv = new Vector4[rooms.Length];
                for (int i = 0; i < uv.Length; i++)
                {
                    var r = rooms[i];
                    uv[i] = new Vector4(r.X, r.Y, r.Z, r.W);
                    colors[i].a = (byte)(source.Colors[i] >> 24);
                }
                mesh.SetUVs(0, uv);
            }
#endif
            mesh.colors32 = colors;
#if !ANCORA_CAPTURE
            if (source is PaseoPeriodBuilding building && building.ContactStart >= 0)
            {
                int split = building.ContactStart;
                mesh.subMeshCount = 2;
                mesh.SetTriangles(source.Indices, 0, split, 0);
                mesh.SetTriangles(source.Indices, split, source.Indices.Count - split, 1);
            }
            else
#endif
                mesh.SetTriangles(source.Indices, 0);
            mesh.UploadMeshData(true);
            return mesh;
        }
    }
}
#endif
