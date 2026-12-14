using System;
using System.Collections.Generic;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// Geometry of the app logo (an anchor inside a camera viewfinder) as stroke-only polylines in a 100x100 box,
    /// y down. Pure data so EditMode tests can check it without a panel.
    /// </summary>
    public static class PaseoLogoShape
    {
        public const float StrokeWidth = 6f;
        public const float Size = 100f;

        const int RingSegments = 32;
        const int ArmSegments = 24;

        static readonly Vector2[][] Built =
        {
            // Viewfinder corners.
            new[] { new Vector2(12, 26), new Vector2(12, 12), new Vector2(26, 12) },
            new[] { new Vector2(74, 12), new Vector2(88, 12), new Vector2(88, 26) },
            new[] { new Vector2(88, 74), new Vector2(88, 88), new Vector2(74, 88) },
            new[] { new Vector2(26, 88), new Vector2(12, 88), new Vector2(12, 74) },
            // Ring.
            Arc(new Vector2(50, 28), 5f, 0f, 360f, RingSegments),
            // Shaft and stock.
            new[] { new Vector2(50, 33), new Vector2(50, 74) },
            new[] { new Vector2(39, 42), new Vector2(61, 42) },
            // Arms: lower half circle, from the right end through the bottom to the left end.
            Arc(new Vector2(50, 56), 19f, 0f, 180f, ArmSegments),
            // Fluke tips.
            new[] { new Vector2(27, 60), new Vector2(31, 56), new Vector2(35, 60) },
            new[] { new Vector2(65, 60), new Vector2(69, 56), new Vector2(73, 60) }
        };

        /// <summary>Every stroke of the logo, each a polyline in the 100-unit box.</summary>
        public static IReadOnlyList<Vector2[]> Strokes => Built;

        /// <summary>Index of the arms half circle inside <see cref="Strokes"/>.</summary>
        public const int ArmsIndex = 7;

        // y = cy + r sin(theta), so angles 0..180 bulge downward in y-down space.
        static Vector2[] Arc(Vector2 center, float radius, float fromDeg, float toDeg, int segments)
        {
            var points = new Vector2[segments + 1];
            for (int i = 0; i <= segments; i++)
            {
                float t = fromDeg + (toDeg - fromDeg) * i / segments;
                float rad = t * Mathf.Deg2Rad;
                points[i] = new Vector2(center.x + radius * Mathf.Cos(rad), center.y + radius * Mathf.Sin(rad));
            }
            // Close a full circle exactly on its first point.
            if (Mathf.Approximately(Mathf.Abs(toDeg - fromDeg), 360f)) points[segments] = points[0];
            return points;
        }
    }
}
