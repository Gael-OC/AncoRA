using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The column of water of the Fondeo control: a waving left edge, a colour that darkens with the depth, light from the
    /// surface, a tick every ten years with a longer one at each era, the sand with its dunes and weed, and the bubbles.
    /// It only draws; <see cref="PaseoAnchorGauge"/> moves it.
    /// </summary>
    public sealed class PaseoWater : VisualElement
    {
        public const float WaveAmplitude = 3.5f;
        public const float SandHeight = 58f;

        static readonly Color[] Stops =
        {
            new(0.42f, 0.74f, 0.84f, 0.5f),
            new(0.1f, 0.42f, 0.58f, 0.66f),
            new(0.03f, 0.22f, 0.34f, 0.8f),
            new(0.02f, 0.1f, 0.16f, 0.9f)
        };
        static readonly Color Signal = new Color32(242, 183, 5, 255);

        readonly List<PaseoBubble> bubbles = new();

        public float Time { get; set; }
        /// <summary>1 = clear water (a building is located), lower = dim (searching).</summary>
        public float Alpha { get; set; } = 1f;
        /// <summary>The surface and the floor of the era scale, in the element's points (set by the gauge after layout).</summary>
        public float ScaleTop { get; set; }
        public float ScaleBottom { get; set; }
        /// <summary>Depth (0..1) of the era on show, highlighted across the water; negative for none.</summary>
        public float ActiveDepth { get; set; } = -1f;
        public List<PaseoBubble> Bubbles => bubbles;
        /// <summary>Middle of the anchor (element points): a warm light there keeps the brass visible in deep water.</summary>
        public Vector2? Light { get; set; }

        public PaseoWater()
        {
            name = "fondeo-agua";
            AddToClassList("paseo-water");
            generateVisualContent += Draw;
        }

        public float YOf(float depth) => Mathf.Lerp(ScaleTop, ScaleBottom, depth);

        public float DepthOf(float y) => ScaleBottom > ScaleTop ? Mathf.Clamp01((y - ScaleTop) / (ScaleBottom - ScaleTop)) : 0f;

        void Draw(MeshGenerationContext context)
        {
            var rect = contentRect;
            if (!(rect.width > 0f) || !(rect.height > 0f))
                return;
            float a = Mathf.Clamp01(Alpha);
            PaseoSeaDraw.Ramp(context, rect, Stops, a, WaveAmplitude, Time);
            // Two shafts of light drifting slowly from the surface.
            float drift = Mathf.Sin(Time * 0.35f) * rect.width * 0.12f;
            PaseoSeaDraw.Shaft(context, rect.xMin + rect.width * 0.28f + drift, rect.yMin, rect.width * 0.16f, rect.height * 0.5f, rect.width * 0.1f, new Color(1f, 1f, 1f, 0.16f * a));
            PaseoSeaDraw.Shaft(context, rect.xMin + rect.width * 0.62f - drift * 0.6f, rect.yMin, rect.width * 0.1f, rect.height * 0.36f, rect.width * 0.06f, new Color(1f, 1f, 1f, 0.11f * a));
            PaseoSeaDraw.Edge(context, rect, new Color(1f, 1f, 1f, 0.5f * a), 1.2f, WaveAmplitude, Time);
            if (Light is Vector2 light)
            {
                float breathe = 0.85f + 0.15f * Mathf.Sin(Time * 1.3f);
                PaseoSeaDraw.Glow(context, light, rect.width * 0.62f, new Color(0.98f, 0.82f, 0.45f, (0.18f + 0.16f * a) * breathe));
                PaseoSeaDraw.Glow(context, light, rect.width * 0.32f, new Color(1f, 0.93f, 0.72f, 0.16f * a * breathe));
            }

            var painter = context.painter2D;
            // Surface line.
            painter.lineWidth = 1.5f;
            painter.strokeColor = new Color(1f, 1f, 1f, 0.85f * a);
            painter.BeginPath();
            painter.MoveTo(new Vector2(rect.xMin + WaveAmplitude, rect.yMin + 0.75f));
            painter.LineTo(new Vector2(rect.xMax, rect.yMin + 0.75f));
            painter.Stroke();

            if (ScaleBottom > ScaleTop)
            {
                // A tick every ten years; the eras get a longer one, the era on show a line across.
                painter.lineCap = LineCap.Butt;
                for (int year = PaseoFondeo.TodayYear - PaseoFondeo.TodayYear % 10; year > PaseoFondeo.OldestYear; year -= 10)
                    Tick(painter, rect, YOf(PaseoFondeo.DepthOfYear(year)), 7f, 1f, new Color(1f, 1f, 1f, 0.55f * a));
                foreach (var epoch in PaseoFondeo.TopDown)
                    Tick(painter, rect, YOf(PaseoFondeo.Depth(epoch)), 15f, 1.5f, new Color(1f, 1f, 1f, 0.95f * a));
                if (ActiveDepth >= 0f)
                    Tick(painter, rect, YOf(ActiveDepth), rect.width, 2f, Signal);
            }

            PaseoSeaDraw.Sand(painter, new Rect(rect.xMin + WaveAmplitude * 0.5f, rect.yMin, rect.width - WaveAmplitude * 0.5f, rect.height), SandHeight, Time, Mathf.Max(0.6f, a));
            PaseoSeaDraw.Bubbles(painter, bubbles, Time, a);
        }

        void Tick(Painter2D painter, Rect rect, float y, float length, float width, Color color)
        {
            // From the waving edge, so the ticks ride the water.
            float x = rect.xMin + WaveAmplitude + PaseoFondeo.Wave(y, Time, WaveAmplitude);
            painter.lineWidth = width;
            painter.strokeColor = color;
            painter.BeginPath();
            painter.MoveTo(new Vector2(x, y));
            painter.LineTo(new Vector2(Mathf.Min(rect.xMax, x + length), y));
            painter.Stroke();
        }
    }
}
