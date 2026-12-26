using System;
using System.Collections.Generic;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// Sides of a building that nobody sees from the walk (edificio.json «carasOcultas»). Their facade is left out of
    /// the drawn meshes; the source models are never changed. Model space is a unit box centred on the origin.
    /// </summary>
    public static class PaseoHiddenSides
    {
        public static readonly string[] Names = { "+x", "-x", "+z", "-z" };
        static readonly Vector3[] Outward = { Vector3.right, Vector3.left, Vector3.forward, Vector3.back };

        // How deep a facade reaches into the building, and how much is kept next to the sides that are seen.
        const float BandMetres = 1.5f, CornerMetres = 0.6f;

        public static int Parse(IEnumerable<string> names)
        {
            int mask = 0;
            if (names != null)
                foreach (var name in names)
                {
                    int side = Array.IndexOf(Names, name);
                    if (side < 0) throw new FormatException($"Cara desconocida: «{name}» (válidas: {string.Join(", ", Names)}).");
                    mask |= 1 << side;
                }
            return mask;
        }

        /// <summary>The triangles that stay. Positions are in metres, centred on a box of the given size.</summary>
        public static int[] Visible(IReadOnlyList<Vector3> positions, IReadOnlyList<int> indices, Vector3 metres, int mask)
        {
            var kept = new List<int>(indices.Count);
            for (int i = 0; i + 2 < indices.Count; i += 3)
            {
                if (Hidden(positions[indices[i]], positions[indices[i + 1]], positions[indices[i + 2]], metres, mask)) continue;
                kept.Add(indices[i]);
                kept.Add(indices[i + 1]);
                kept.Add(indices[i + 2]);
            }
            return kept.ToArray();
        }

        static bool Hidden(Vector3 a, Vector3 b, Vector3 c, Vector3 metres, int mask)
        {
            var normal = Vector3.Cross(b - a, c - a).normalized;
            for (int side = 0; side < Outward.Length; side++)
            {
                if ((mask & (1 << side)) == 0 || Deepest(a, b, c, side, metres) > BandMetres) continue;
                // Looks out of the hidden side: it faces away from everyone who can see the building.
                if (Vector3.Dot(normal, Outward[side]) > 0.5f) return true;
                // Anything else goes only if it stays clear of the sides that are seen.
                bool clear = true;
                for (int other = 0; other < Outward.Length; other++)
                    if ((mask & (1 << other)) == 0 && other / 2 != side / 2 &&
                        Shallowest(a, b, c, other, metres) < CornerMetres)
                        clear = false;
                if (clear) return true;
            }
            return false;
        }

        // Distance in metres from a point to the plane of one side of the box, measured inwards.
        static float Depth(Vector3 p, int side, Vector3 metres) =>
            (side < 2 ? metres.x : metres.z) * 0.5f - Vector3.Dot(p, Outward[side]);

        static float Deepest(Vector3 a, Vector3 b, Vector3 c, int side, Vector3 metres) =>
            Mathf.Max(Depth(a, side, metres), Depth(b, side, metres), Depth(c, side, metres));

        static float Shallowest(Vector3 a, Vector3 b, Vector3 c, int side, Vector3 metres) =>
            Mathf.Min(Depth(a, side, metres), Depth(b, side, metres), Depth(c, side, metres));

        /// <summary>A copy of an imported model without the hidden sides and without the vertices only they used.</summary>
        public static Mesh Trim(Mesh source, Vector3 metres, int mask)
        {
            var positions = source.vertices;
            var scaled = Array.ConvertAll(positions, p => Vector3.Scale(p, metres));
            var normals = source.normals;
            var tangents = source.tangents;
            var colors = source.colors;
            var uv = source.uv;

            var map = new int[positions.Length];
            Array.Fill(map, -1);
            var order = new List<int>(positions.Length);
            var submeshes = new int[source.subMeshCount][];
            for (int s = 0; s < submeshes.Length; s++)
            {
                var kept = Visible(scaled, source.GetTriangles(s), metres, mask);
                for (int i = 0; i < kept.Length; i++)
                {
                    int old = kept[i];
                    if (map[old] < 0)
                    {
                        map[old] = order.Count;
                        order.Add(old);
                    }
                    kept[i] = map[old];
                }
                submeshes[s] = kept;
            }

            var mesh = new Mesh
            {
                name = source.name,
                indexFormat = order.Count > ushort.MaxValue
                    ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16,
            };
            mesh.SetVertices(order.ConvertAll(i => positions[i]));
            if (normals.Length == positions.Length) mesh.SetNormals(order.ConvertAll(i => normals[i]));
            if (tangents.Length == positions.Length) mesh.SetTangents(order.ConvertAll(i => tangents[i]));
            if (colors.Length == positions.Length) mesh.SetColors(order.ConvertAll(i => colors[i]));
            if (uv.Length == positions.Length) mesh.SetUVs(0, order.ConvertAll(i => uv[i]));
            mesh.subMeshCount = submeshes.Length;
            for (int s = 0; s < submeshes.Length; s++)
                mesh.SetTriangles(submeshes[s], s, false);
            // The same bounds as the whole model, so the build-from-the-ground animation does not change.
            mesh.bounds = source.bounds;
            return mesh;
        }
    }
}
