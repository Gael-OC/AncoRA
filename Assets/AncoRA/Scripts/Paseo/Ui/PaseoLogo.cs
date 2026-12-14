using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>Draws <see cref="PaseoLogoShape"/> with Painter2D, scaled to the element's content box.</summary>
    public sealed class PaseoLogo : VisualElement
    {
        public static readonly Color DefaultColor = new Color32(0, 98, 204, 255);

        Color color = DefaultColor;

        public Color Color
        {
            get => color;
            set
            {
                if (color == value) return;
                color = value;
                MarkDirtyRepaint();
            }
        }

        public PaseoLogo()
        {
            name = "logo";
            pickingMode = PickingMode.Ignore;
            AddToClassList("paseo-logo");
            generateVisualContent += Draw;
        }

        void Draw(MeshGenerationContext context)
        {
            Rect rect = contentRect;
            float size = Mathf.Min(rect.width, rect.height);
            if (!(size > 0f)) return;
            float scale = size / PaseoLogoShape.Size;
            // Center the square box inside the content rect.
            Vector2 origin = rect.position + new Vector2((rect.width - size) * 0.5f, (rect.height - size) * 0.5f);

            var painter = context.painter2D;
            painter.lineWidth = PaseoLogoShape.StrokeWidth * scale;
            painter.lineCap = LineCap.Round;
            painter.lineJoin = LineJoin.Round;
            painter.strokeColor = color;
            foreach (Vector2[] stroke in PaseoLogoShape.Strokes)
            {
                painter.BeginPath();
                painter.MoveTo(origin + stroke[0] * scale);
                for (int i = 1; i < stroke.Length; i++) painter.LineTo(origin + stroke[i] * scale);
                painter.Stroke();
            }
        }
    }
}
