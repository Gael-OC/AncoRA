#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    // Rail and paving share the same cross sections, including at the two tangent points.
    public sealed class PaseoStreetTrack : PaseoPeriodMesh
    {
        public const float RailHeight = 0.09f, RailOffset = 0.53f;
        const float Paving = 0.078f;
        const int Joint = 0x584D40, Groove = 0x2B2521, Rust = 0x79503B;
        static readonly int[] Stone = { 0xB4A58E, 0xBBAE9A, 0xC4B6A1, 0xB3A796, 0xADA08E, 0xC6B7A4 };

        readonly struct Section
        {
            readonly V center, right;
            public readonly float Base;

            public Section(float s)
            {
                var point = PaseoTrainPath.Point(s);
                var a = PaseoTrainPath.Point(s - 0.02f);
                var b = PaseoTrainPath.Point(s + 0.02f);
                center = P(point.east, PaseoTrainPath.Elevation(s), point.north);
                right = V.Normalize(P(b.north - a.north, 0, a.east - b.east));
                // The street crosses the lower court before meeting the higher promenade.
                float ground = -0.4f + 1.44f * Math.Clamp((s - 23) / 5, 0, 1)
                    - 1.58f * Math.Clamp(1 - s / 4, 0, 1);
                Base = Math.Min(-0.14f, ground - center.Y - 0.13f);
            }

            public V At(float x, float y) => center + x * right + y * Y;
        }

        public PaseoStreetTrack()
        {
            int count = (int)Math.Ceiling(PaseoTrainPath.Length / 0.21);
            float step = PaseoTrainPath.Length / count;
            var random = new Random(1950);
            var a = new Section(0);
            for (int i = 0; i < count; i++)
            {
                var b = new Section((i + 1) * step);
                // Side order keeps horizontal normals pointing up on both sides.
                void Strip(int color, float left, float y0, float right, float y1)
                {
                    PanelFace(color, a.At(left, y0), b.At(left, y0), b.At(right, y1), a.At(right, y1));
                }

                Strip(Joint, -1.46f, 0.069f, 1.46f, 0.069f);
                for (int side = -1; side <= 1; side += 2)
                {
                    void Band(int color, float x0, float y0, float x1, float y1)
                    {
                        if (side > 0) Strip(color, x0, y0, x1, y1);
                        else Strip(color, -x1, y1, -x0, y0);
                    }
                    // Flangeway, rusted shoulders and polished steel running surface.
                    Band(Groove, RailOffset - 0.095f, 0.072f, RailOffset + 0.07f, 0.072f);
                    Band(Rust, RailOffset - 0.048f, 0.072f, RailOffset - 0.03f, RailHeight);
                    Band(0xD2D1C7, RailOffset - 0.03f, RailHeight, RailOffset + 0.03f, RailHeight);
                    Band(Rust, RailOffset + 0.03f, RailHeight, RailOffset + 0.048f, 0.072f);
                    Band(0x867766, 1.43f, 0.07f, 1.47f, 0.111f);
                    Band(0xCCBDA6, 1.47f, 0.111f, 1.596f, 0.111f);
                    Band(0x968775, 1.596f, 0.111f, 1.61f, 0.087f);
                    float x = side * 1.61f;
                    V top = a.At(x, 0.087f), bottom = a.At(x, a.Base);
                    V farTop = b.At(x, 0.087f), farBottom = b.At(x, b.Base);
                    if (side > 0) PanelFace(0x897967, top, farTop, farBottom, bottom);
                    else PanelFace(0x897967, bottom, farBottom, farTop, top);
                }

                // Stagger the courses, keeping small mortar gaps and dark wear beside the rails.
                void Course(float left, float right)
                {
                    for (float x = left; x < right - 0.03f;)
                    {
                        float end = Math.Min(right, x + (x == left && i % 2 == 0 ? 0.176f : 0.344f));
                        float height = Paving + random.Next(4) * 0.001f;
                        var near = a.At(x + 0.004f, height);
                        var far = a.At(end - 0.004f, height);
                        PanelFace(Stone[random.Next(Stone.Length)], near, V.Lerp(near, b.At(x + 0.004f, height), 0.964f),
                            V.Lerp(far, b.At(end - 0.004f, height), 0.964f), far);
                        x = end;
                    }
                }
                Course(-1.44f, -0.578f);
                Course(-0.44f, 0.44f);
                Course(0.578f, 1.44f);
                a = b;
            }
            foreach (int side in new[] { -1, 1 })
            {
                var cap = new Section(side < 0 ? 0 : PaseoTrainPath.Length);
                float x = side * 1.61f;
                PanelFace(0x897967, cap.At(-x, cap.Base), cap.At(x, cap.Base), cap.At(x, Paving), cap.At(-x, Paving));
            }
        }
    }
}
#endif
