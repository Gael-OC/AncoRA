using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>A bubble rising in the water: position in the element, radius, rise speed (points per second) and wobble phase.</summary>
    public struct PaseoBubble
    {
        public Vector2 Position;
        public float Radius;
        public float Speed;
        public float Phase;
    }

    /// <summary>
    /// Drawing helpers of the Fondeo water (UI Toolkit has no gradients): vertical colour ramps and light shafts as meshes
    /// with vertex colours, bubbles, the sand and the weed with Painter2D. All positions are in the element's own points.
    /// </summary>
    public static class PaseoSeaDraw
    {
        static readonly List<Vertex> Vertices = new();
        static readonly List<ushort> Indices = new();

        /// <summary>
        /// A band filled with a vertical colour ramp (<paramref name="stops"/> at 0..1 of the height) whose left edge waves
        /// (<see cref="PaseoFondeo.Wave"/>); a flat edge with amplitude 0. Alpha is multiplied by <paramref name="alpha"/>.
        /// </summary>
        public static void Ramp(MeshGenerationContext context, Rect rect, Color[] stops, float alpha, float waveAmplitude, float time, float rowStep = 12f)
        {
            if (rect.width <= 0f || rect.height <= 0f || stops == null || stops.Length == 0)
                return;
            int rows = Mathf.Clamp(Mathf.CeilToInt(rect.height / rowStep) + 1, 2, 160);
            Vertices.Clear();
            Indices.Clear();
            for (int i = 0; i < rows; i++)
            {
                float t = i / (float)(rows - 1);
                float y = rect.yMin + t * rect.height;
                float left = rect.xMin + (waveAmplitude > 0f ? waveAmplitude + PaseoFondeo.Wave(y, time, waveAmplitude) : 0f);
                Color32 color = Tint(Sample(stops, t), alpha);
                Vertices.Add(new Vertex { position = new Vector3(left, y, Vertex.nearZ), tint = color });
                Vertices.Add(new Vertex { position = new Vector3(rect.xMax, y, Vertex.nearZ), tint = color });
            }
            for (int i = 0; i < rows - 1; i++)
            {
                ushort a = (ushort)(i * 2);
                Indices.Add(a); Indices.Add((ushort)(a + 1)); Indices.Add((ushort)(a + 2));
                Indices.Add((ushort)(a + 1)); Indices.Add((ushort)(a + 3)); Indices.Add((ushort)(a + 2));
            }
            Write(context);
        }

        /// <summary>
        /// A soft shade that darkens towards the right edge of <paramref name="rect"/> and fades to nothing on the left,
        /// along a slow irregular line (no straight edge): it sits behind the years of the Fondeo drawer so they read on
        /// any camera image without a box around them.
        /// </summary>
        public static void Fade(MeshGenerationContext context, Rect rect, Color color, float time)
        {
            if (rect.width <= 0f || rect.height <= 0f)
                return;
            int rows = Mathf.Clamp(Mathf.CeilToInt(rect.height / 10f) + 1, 2, 200);
            Vertices.Clear();
            Indices.Clear();
            var clear = new Color(color.r, color.g, color.b, 0f);
            for (int i = 0; i < rows; i++)
            {
                float y = rect.yMin + i / (float)(rows - 1) * rect.height;
                float wobble = Mathf.Sin(y * 0.011f + time * 0.35f) * 16f + Mathf.Sin(y * 0.029f - time * 0.6f) * 7f;
                float left = rect.xMin + rect.width * 0.18f + wobble;
                float middle = Mathf.Lerp(left, rect.xMax, 0.45f);
                Vertices.Add(new Vertex { position = new Vector3(left, y, Vertex.nearZ), tint = clear });
                Vertices.Add(new Vertex { position = new Vector3(middle, y, Vertex.nearZ), tint = Tint(color, 0.75f) });
                Vertices.Add(new Vertex { position = new Vector3(rect.xMax, y, Vertex.nearZ), tint = color });
            }
            for (int i = 0; i < rows - 1; i++)
            {
                ushort a = (ushort)(i * 3);
                for (ushort k = 0; k < 2; k++)
                {
                    Indices.Add((ushort)(a + k)); Indices.Add((ushort)(a + k + 1)); Indices.Add((ushort)(a + k + 3));
                    Indices.Add((ushort)(a + k + 1)); Indices.Add((ushort)(a + k + 4)); Indices.Add((ushort)(a + k + 3));
                }
            }
            Write(context);
        }

        /// <summary>A thin bright line along the waving left edge of the water.</summary>
        public static void Edge(MeshGenerationContext context, Rect rect, Color color, float width, float waveAmplitude, float time)
        {
            if (rect.height <= 0f)
                return;
            int rows = Mathf.Clamp(Mathf.CeilToInt(rect.height / 8f) + 1, 2, 220);
            Vertices.Clear();
            Indices.Clear();
            for (int i = 0; i < rows; i++)
            {
                float y = rect.yMin + i / (float)(rows - 1) * rect.height;
                float x = rect.xMin + waveAmplitude + PaseoFondeo.Wave(y, time, waveAmplitude);
                Vertices.Add(new Vertex { position = new Vector3(x - width * 0.5f, y, Vertex.nearZ), tint = color });
                Vertices.Add(new Vertex { position = new Vector3(x + width * 0.5f, y, Vertex.nearZ), tint = color });
            }
            for (int i = 0; i < rows - 1; i++)
            {
                ushort a = (ushort)(i * 2);
                Indices.Add(a); Indices.Add((ushort)(a + 1)); Indices.Add((ushort)(a + 2));
                Indices.Add((ushort)(a + 1)); Indices.Add((ushort)(a + 3)); Indices.Add((ushort)(a + 2));
            }
            Write(context);
        }

        /// <summary>A shaft of light from the surface: bright on top, gone at <paramref name="length"/>, a little wider below.</summary>
        public static void Shaft(MeshGenerationContext context, float x, float top, float width, float length, float spread, Color color)
        {
            Vertices.Clear();
            Indices.Clear();
            var clear = new Color(color.r, color.g, color.b, 0f);
            Vertices.Add(new Vertex { position = new Vector3(x, top, Vertex.nearZ), tint = color });
            Vertices.Add(new Vertex { position = new Vector3(x + width, top, Vertex.nearZ), tint = color });
            Vertices.Add(new Vertex { position = new Vector3(x - spread, top + length, Vertex.nearZ), tint = clear });
            Vertices.Add(new Vertex { position = new Vector3(x + width + spread, top + length, Vertex.nearZ), tint = clear });
            Indices.Add(0); Indices.Add(1); Indices.Add(2);
            Indices.Add(1); Indices.Add(3); Indices.Add(2);
            Write(context);
        }

        /// <summary>A soft round light: <paramref name="color"/> in the middle, gone at <paramref name="radius"/>.</summary>
        public static void Glow(MeshGenerationContext context, Vector2 center, float radius, Color color, int segments = 28)
        {
            if (!(radius > 0f))
                return;
            Vertices.Clear();
            Indices.Clear();
            var clear = new Color(color.r, color.g, color.b, 0f);
            Vertices.Add(new Vertex { position = new Vector3(center.x, center.y, Vertex.nearZ), tint = color });
            for (int i = 0; i < segments; i++)
            {
                float a = i * Mathf.PI * 2f / segments;
                Vertices.Add(new Vertex { position = new Vector3(center.x + Mathf.Cos(a) * radius, center.y + Mathf.Sin(a) * radius, Vertex.nearZ), tint = clear });
            }
            for (int i = 0; i < segments; i++)
            {
                Indices.Add(0);
                Indices.Add((ushort)(1 + (i + 1) % segments));
                Indices.Add((ushort)(1 + i));
            }
            Write(context);
        }

        /// <summary>Rising bubbles: thin rings with a small highlight.</summary>
        public static void Bubbles(Painter2D painter, IReadOnlyList<PaseoBubble> bubbles, float time, float alpha)
        {
            painter.lineWidth = 1f;
            painter.strokeColor = new Color(1f, 1f, 1f, 0.7f * alpha);
            foreach (var b in bubbles)
            {
                var c = b.Position + new Vector2(Mathf.Sin(time * 3f + b.Phase) * 1.6f, 0f);
                painter.BeginPath();
                painter.Arc(c, b.Radius, Angle.Degrees(0f), Angle.Degrees(360f));
                painter.Stroke();
            }
        }

        /// <summary>
        /// The sea floor across the bottom of a rect: two rows of dunes (not a straight line), pebbles, a few grains and
        /// two strands of weed that sway. <paramref name="height"/> is the depth of the sand at its highest dune.
        /// </summary>
        public static void Sand(Painter2D painter, Rect rect, float height, float time, float alpha)
        {
            float w = rect.width, bottom = rect.yMax, x0 = rect.xMin;
            // Weed behind the sand.
            painter.lineCap = LineCap.Round;
            Weed(painter, new Vector2(x0 + w * 0.72f, bottom - height * 0.55f), height * 1.5f, time, 0f, new Color(0.31f, 0.42f, 0.29f, 0.85f * alpha), 2.6f);
            Weed(painter, new Vector2(x0 + w * 0.82f, bottom - height * 0.45f), height * 1.05f, time, 1.7f, new Color(0.38f, 0.5f, 0.33f, 0.75f * alpha), 2f);

            // Back dune, darker.
            painter.fillColor = new Color(0.63f, 0.54f, 0.38f, alpha);
            painter.BeginPath();
            painter.MoveTo(new Vector2(x0, bottom));
            painter.LineTo(new Vector2(x0, bottom - height * 0.62f));
            painter.BezierCurveTo(new Vector2(x0 + w * 0.3f, bottom - height * 1.05f), new Vector2(x0 + w * 0.55f, bottom - height * 0.35f),
                new Vector2(x0 + w, bottom - height * 0.9f));
            painter.LineTo(new Vector2(x0 + w, bottom));
            painter.ClosePath();
            painter.Fill();

            // Front dune, lighter, with its crest lit.
            painter.fillColor = new Color(0.73f, 0.64f, 0.49f, alpha);
            painter.BeginPath();
            painter.MoveTo(new Vector2(x0, bottom));
            painter.LineTo(new Vector2(x0, bottom - height * 0.42f));
            painter.BezierCurveTo(new Vector2(x0 + w * 0.25f, bottom - height * 0.2f), new Vector2(x0 + w * 0.6f, bottom - height * 0.78f),
                new Vector2(x0 + w, bottom - height * 0.38f));
            painter.LineTo(new Vector2(x0 + w, bottom));
            painter.ClosePath();
            painter.Fill();
            painter.lineWidth = 1f;
            painter.strokeColor = new Color(1f, 0.96f, 0.85f, 0.45f * alpha);
            painter.BeginPath();
            painter.MoveTo(new Vector2(x0, bottom - height * 0.42f));
            painter.BezierCurveTo(new Vector2(x0 + w * 0.25f, bottom - height * 0.2f), new Vector2(x0 + w * 0.6f, bottom - height * 0.78f),
                new Vector2(x0 + w, bottom - height * 0.38f));
            painter.Stroke();

            // Pebbles and grains (fixed places: they do not flicker from frame to frame).
            Disc(painter, new Vector2(x0 + w * 0.26f, bottom - height * 0.18f), height * 0.11f, new Color(0.55f, 0.48f, 0.36f, alpha));
            Disc(painter, new Vector2(x0 + w * 0.68f, bottom - height * 0.14f), height * 0.08f, new Color(0.6f, 0.53f, 0.41f, alpha));
            Disc(painter, new Vector2(x0 + w * 0.47f, bottom - height * 0.08f), height * 0.05f, new Color(0.5f, 0.43f, 0.32f, alpha));
            for (int i = 0; i < 9; i++)
            {
                float gx = x0 + w * Frac(i * 0.618f + 0.13f);
                float gy = bottom - height * (0.05f + 0.25f * Frac(i * 0.414f + 0.37f));
                Disc(painter, new Vector2(gx, gy), 0.7f, new Color(0.42f, 0.36f, 0.26f, 0.7f * alpha));
            }
        }

        static void Weed(Painter2D painter, Vector2 root, float length, float time, float phase, Color color, float width)
        {
            float sway = Mathf.Sin(time * 1.3f + phase) * length * 0.22f;
            painter.lineWidth = width;
            painter.strokeColor = color;
            painter.BeginPath();
            painter.MoveTo(root);
            painter.BezierCurveTo(root + new Vector2(-length * 0.15f, -length * 0.35f), root + new Vector2(sway, -length * 0.7f),
                root + new Vector2(sway * 1.3f, -length));
            painter.Stroke();
        }

        static void Disc(Painter2D painter, Vector2 center, float radius, Color color)
        {
            painter.fillColor = color;
            painter.BeginPath();
            painter.Arc(center, radius, Angle.Degrees(0f), Angle.Degrees(360f));
            painter.Fill();
        }

        static float Frac(float v) => v - Mathf.Floor(v);

        /// <summary>The colour at <paramref name="t"/> (0..1) of evenly spaced stops.</summary>
        public static Color Sample(Color[] stops, float t)
        {
            if (stops.Length == 1)
                return stops[0];
            float scaled = Mathf.Clamp01(t) * (stops.Length - 1);
            int i = Mathf.Min(Mathf.FloorToInt(scaled), stops.Length - 2);
            return Color.Lerp(stops[i], stops[i + 1], scaled - i);
        }

        static Color32 Tint(Color color, float alpha) => new Color(color.r, color.g, color.b, color.a * alpha);

        static void Write(MeshGenerationContext context)
        {
            var mesh = context.Allocate(Vertices.Count, Indices.Count);
            mesh.SetAllVertices(Vertices.ToArray());
            mesh.SetAllIndices(Indices.ToArray());
        }
    }
}
