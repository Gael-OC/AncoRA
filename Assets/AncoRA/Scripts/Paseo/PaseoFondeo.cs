using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// The arithmetic of the Fondeo control (Docs/DISENO-INTERFAZ.md, «Fondeo»): the eras are depths in a column of water,
    /// today at the surface and 1950 on the sand. Dragging the anchor gives a depth; letting go sends it to the nearest
    /// era. Pure functions so EditMode tests can check them without a panel.
    /// </summary>
    public static class PaseoFondeo
    {
        /// <summary>The year «Hoy» stands for on the scale (the scale is fixed, so the marks do not move from year to year).</summary>
        public const int TodayYear = 2026;
        public const int OldestYear = 1950;

        /// <summary>Top to bottom: «Hoy», 2000, 1980, 1950.</summary>
        public static readonly PaseoEpoch[] TopDown = { PaseoEpoch.Actualidad, PaseoEpoch.Y2000, PaseoEpoch.Y1980, PaseoEpoch.Y1950 };

        // Spring of the anchor when it is let go: Material 3 «spatial default» (stiffness 380, damping ratio 0.8).
        public const float Stiffness = 380f;
        public const float DampingRatio = 0.8f;

        public static int Year(PaseoEpoch epoch) => epoch switch
        {
            PaseoEpoch.Y1950 => 1950,
            PaseoEpoch.Y1980 => 1980,
            PaseoEpoch.Y2000 => 2000,
            _ => TodayYear
        };

        /// <summary>0 at the surface (today) to 1 on the sand (1950), in proportion to the years.</summary>
        public static float Depth(PaseoEpoch epoch) => DepthOfYear(Year(epoch));

        public static float DepthOfYear(float year) => Mathf.Clamp01((TodayYear - year) / (TodayYear - OldestYear));

        /// <summary>The year a depth stands for, rounded (the counter while the anchor goes down).</summary>
        public static int YearAt(float depth) => Mathf.RoundToInt(TodayYear - Mathf.Clamp01(depth) * (TodayYear - OldestYear));

        /// <summary>The era whose mark is nearest to a depth.</summary>
        public static PaseoEpoch Nearest(float depth)
        {
            var best = TopDown[0];
            float bestDistance = float.MaxValue;
            foreach (var epoch in TopDown)
            {
                float distance = Mathf.Abs(Depth(epoch) - depth);
                if (distance < bestDistance)
                {
                    best = epoch;
                    bestDistance = distance;
                }
            }
            return best;
        }

        /// <summary>
        /// The eras whose mark lies between two depths (the first excluded, the second included): each one is a small tick
        /// under the finger while the anchor is dragged.
        /// </summary>
        public static int MarksCrossed(float from, float to)
        {
            int count = 0;
            float lo = Mathf.Min(from, to), hi = Mathf.Max(from, to);
            foreach (var epoch in TopDown)
            {
                float d = Depth(epoch);
                if (from < to ? d > lo && d <= hi : d >= lo && d < hi)
                    count++;
            }
            return count;
        }

        /// <summary>
        /// One step of the spring that brings the anchor to its target (positions in any unit). Small sub-steps keep it
        /// stable at 30 frames per second. Returns the new position; <paramref name="velocity"/> is updated in place.
        /// </summary>
        public static float Spring(float position, float target, ref float velocity, float dt) =>
            Spring(position, target, ref velocity, dt, Stiffness, DampingRatio);

        /// <summary>The same spring with its own stiffness and damping ratio (below 1 it overshoots and swings).</summary>
        public static float Spring(float position, float target, ref float velocity, float dt, float stiffness, float dampingRatio)
        {
            const int SubSteps = 4;
            float damping = 2f * dampingRatio * Mathf.Sqrt(stiffness);
            float h = Mathf.Max(0f, dt) / SubSteps;
            for (int i = 0; i < SubSteps; i++)
            {
                float force = -stiffness * (position - target) - damping * velocity;
                velocity += force * h;
                position += velocity * h;
            }
            return position;
        }

        /// <summary>The anchor swinging gently on its chain, in degrees (two waves, so it never looks mechanical).</summary>
        public static float Sway(float time, float amplitude = 2.4f) =>
            amplitude * (Mathf.Sin(time * 2f * Mathf.PI / 3.4f) * 0.75f + Mathf.Sin(time * 2f * Mathf.PI / 1.7f + 1f) * 0.25f);

        /// <summary>How far the anchor leans while it moves (degrees, from its speed in points per second).</summary>
        public static float Lean(float velocity) => Mathf.Clamp(velocity * 0.018f, -12f, 12f);

        /// <summary>The wavy edge of the water: horizontal offset at a height, at a time (points).</summary>
        public static float Wave(float y, float time, float amplitude) =>
            amplitude * (0.6f * Mathf.Sin(y * 0.045f + time * 1.6f) + 0.4f * Mathf.Sin(y * 0.11f - time * 2.3f));
    }
}
