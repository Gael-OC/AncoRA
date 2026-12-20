using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    public enum PaseoGlyphKind
    {
        Viewfinder,
        Clock
    }

    /// <summary>
    /// Small white line glyphs for the step boxes (no emoji, no font): a viewfinder with a dot, and a clock face. Drawn
    /// with Painter2D in a 24 × 24 box scaled to the element.
    /// </summary>
    public sealed class PaseoGlyph : VisualElement
    {
        public const float Size = 24f;
        const float Stroke = 2.4f;
        const int CircleSegments = 28;

        static readonly Vector2[][] ViewfinderStrokes =
        {
            new[] { new Vector2(3, 8), new Vector2(3, 3), new Vector2(8, 3) },
            new[] { new Vector2(16, 3), new Vector2(21, 3), new Vector2(21, 8) },
            new[] { new Vector2(21, 16), new Vector2(21, 21), new Vector2(16, 21) },
            new[] { new Vector2(8, 21), new Vector2(3, 21), new Vector2(3, 16) },
            Circle(new Vector2(12, 12), 2.2f)
        };

        static readonly Vector2[][] ClockStrokes =
        {
            Circle(new Vector2(12, 12), 9f),
            new[] { new Vector2(12, 7), new Vector2(12, 12), new Vector2(15.5f, 14) }
        };

        readonly PaseoGlyphKind kind;

        public PaseoGlyph(PaseoGlyphKind kind)
        {
            this.kind = kind;
            pickingMode = PickingMode.Ignore;
            AddToClassList("paseo-glyph");
            generateVisualContent += Draw;
        }

        public static int StrokeCount(PaseoGlyphKind kind) => Strokes(kind).Length;

        static Vector2[][] Strokes(PaseoGlyphKind kind) => kind switch
        {
            PaseoGlyphKind.Viewfinder => ViewfinderStrokes,
            PaseoGlyphKind.Clock => ClockStrokes,
            _ => throw new ArgumentOutOfRangeException(nameof(kind))
        };

        static Vector2[] Circle(Vector2 center, float radius)
        {
            var points = new Vector2[CircleSegments + 1];
            for (int i = 0; i <= CircleSegments; i++)
            {
                float angle = i * Mathf.PI * 2f / CircleSegments;
                points[i] = center + new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * radius;
            }
            return points;
        }

        void Draw(MeshGenerationContext context)
        {
            Rect rect = contentRect;
            float size = Mathf.Min(rect.width, rect.height);
            if (!(size > 0f)) return;
            float scale = size / Size;
            Vector2 origin = rect.position + new Vector2((rect.width - size) * 0.5f, (rect.height - size) * 0.5f);
            var painter = context.painter2D;
            painter.lineWidth = Stroke * scale;
            painter.lineCap = LineCap.Round;
            painter.lineJoin = LineJoin.Round;
            painter.strokeColor = Color.white;
            foreach (Vector2[] stroke in Strokes(kind))
            {
                painter.BeginPath();
                painter.MoveTo(origin + stroke[0] * scale);
                for (int i = 1; i < stroke.Length; i++) painter.LineTo(origin + stroke[i] * scale);
                painter.Stroke();
            }
        }
    }
}
