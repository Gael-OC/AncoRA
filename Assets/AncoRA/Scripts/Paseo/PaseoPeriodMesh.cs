using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    // Local metres and sRGB colours. Keep the generators independent of Unity.
    public abstract class PaseoPeriodMesh
    {
        public const int GlassFlag = 1 << 24;
        public const int BrickFlag = 1 << 25;
        protected const double Tau = 2 * Math.PI;
        public readonly List<V> Positions = new();
        public readonly List<V> Normals = new();
        public readonly List<int> Colors = new();
        public readonly List<int> Indices = new();

        protected static V P(double x, double y, double z) => new V((float)x, (float)y, (float)z);
        protected static readonly V X = V.UnitX, Y = V.UnitY, Z = V.UnitZ;

        protected void Vertex(V p, V n, int color)
        {
            Positions.Add(p);
            Normals.Add(n);
            Colors.Add(color);
        }

        protected void Quad(int a, int b, int c, int d)
        {
            Indices.Add(a); Indices.Add(b); Indices.Add(c);
            Indices.Add(c); Indices.Add(d); Indices.Add(a);
        }

        protected void Face(int color, V center, V u, V v)
        {
            PanelFace(color, center - u - v, center + u - v, center + u + v, center - u + v);
        }

        protected void Box(int color, double x, double y, double z, double width, double height, double depth)
        {
            V p = P(x, y, z), a = X * (float)(width / 2), b = Y * (float)(height / 2), c = Z * (float)(depth / 2);
            for (int k = -1; k <= 1; k += 2)
            {
                Face(color, p + k * a, k * b, c);
                Face(color, p + k * b, k * c, a);
                Face(color, p + k * c, k * a, b);
            }
        }

        // Turn an axial profile on a lathe. Consecutive pairs are (offset, radius).
        protected void Turn(int color, V p, V axis, int count, params double[] profile)
        {
            var o = Math.Abs(axis.Y) > 0.9 ? Z : Y;
            V u = V.Normalize(V.Cross(o, axis)), v = V.Cross(axis, u);
            for (int j = 0; j + 3 < profile.Length; j += 2)
            {
                float a = (float)profile[j], b = (float)profile[j + 2];
                float r = (float)profile[j + 1], s = (float)profile[j + 3];
                int start = Positions.Count;
                for (int i = 0; i < count; i++)
                {
                    double angle = Tau * i / count;
                    var dir = u * (float)Math.Cos(angle) + v * (float)Math.Sin(angle);
                    var normal = V.Normalize((b - a) * dir + (r - s) * axis);
                    Vertex(p + a * axis + r * dir, normal, color);
                    Vertex(p + b * axis + s * dir, normal, color);
                }
                for (int i = 0; i < count; i++)
                {
                    int l = start + 2 * i, m = start + 2 * ((i + 1) % count);
                    if (r > 0) { Indices.Add(l); Indices.Add(m); Indices.Add(m + 1); }
                    if (s > 0) { Indices.Add(m + 1); Indices.Add(l + 1); Indices.Add(l); }
                }
            }
        }

        protected void Pipe(int color, V from, V to, double r, int count = 8)
        {
            V axis = to - from;
            Turn(color, from, V.Normalize(axis), count, 0, 0, 0, r, axis.Length(), r, axis.Length(), 0);
        }

        // Sheets with no thickness are also seen from behind, and only front faces are drawn: repeat every triangle
        // added since «from» the other way round, with the same vertices, so that both sides look as they did.
        protected void ShowBothSides(int from)
        {
            for (int i = from, end = Indices.Count; i < end; i += 3)
            {
                Indices.Add(Indices[i]);
                Indices.Add(Indices[i + 2]);
                Indices.Add(Indices[i + 1]);
            }
        }

        protected void PanelFace(int color, V a, V b, V c, V d)
        {
            var n = V.Normalize(V.Cross(b - a, d - a));
            int i = Positions.Count;
            Vertex(a, n, color);
            Vertex(b, n, color);
            Vertex(c, n, color);
            Vertex(d, n, color);
            Quad(i, i + 1, i + 2, i + 3);
        }
    }
}
