#if !ANCORA_CAPTURE
using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    // Illustrative street and campus architecture. The fitted box supplies the orientation and size.
    public sealed partial class PaseoPeriodBuilding : PaseoPeriodMesh
    {
        // Upper byte is a surface code. Values 1 and 2 are glass and masonry.
        public const int WoodFlag = 4 << 24, ConcreteFlag = 8 << 24, MetalFlag = 16 << 24, ContactFlag = 64 << 24;
        const int Stone = ConcreteFlag | 0x837364, Shadow = 0x52473D;
        const int Iron = MetalFlag | 0x303F44, Wood = WoodFlag | 0x623D2D;

        // Store panel coordinates only for framed openings. The renderer expands them to UV0.
        public readonly List<(int first, float width, float height, float center, float sill, V axis)> Windows = new();
        public static readonly string[] Samples = { "worn_plaster_wall", "concrete_wall_005", "red_brick", "wood_table_001" };
        public static readonly string[] Channels = { "diff", "nor_gl", "arm" };

        public static int TextureCount => Samples.Length * Channels.Length + 1;

        readonly int wall, trim, accent;
        readonly bool modern;
        // Only the roof extends above the fitted box. Keep the base, floors and openings fixed.
        const float RoofLift = 0.25f;
        readonly float height, roofTop;
        float halfDepth;
        V along, outward;

        public static PaseoPeriodBuilding Create(string id, float width, float height, float depth,
            PaseoEpoch epoch = PaseoEpoch.Y1950)
        {
            if (width < 3 || height < 3 || depth < 3) return null;
            if (id != "CienciasBasicas" && id != "Teologia" && id != "X1" &&
                !(id == "EIC" && epoch == PaseoEpoch.Y1950)) return null;
            return epoch switch
            {
                PaseoEpoch.Y1950 => new PaseoPeriodBuilding(width, height, depth, id),
                PaseoEpoch.Y1980 or PaseoEpoch.Y2000 => new PaseoPeriodBuilding(width, height, depth, id, epoch),
                _ => null
            };
        }

        PaseoPeriodBuilding(float width, float h, float depth, string id)
        {
            theology = id == "Teologia";
            pavilion = id == "X1";
            wall = theology ? 0xBD8063 : pavilion ? 0xCFBC98 : 0xD4BE9D;
            trim = theology ? 0xF2D9B4 : 0xEBDCC5;
            accent = theology ? 0x354F43 : pavilion ? 0x674131 : 0x472F27;
            height = h;
            roofTop = id == "EIC" ? h : h + RoofLift;
            // Place the glazing behind the piers.
            Box(Shadow, 0, -0.26, 0, width - 0.42, h - 0.52, depth - 0.42);
            Box(ConcreteFlag | 0x89796B, 0, roofTop - h / 2 - 0.51, 0, width - 0.32, 0.132, depth - 0.32);
            for (double x = -width / 2 + 0.6; x < width / 2 - 0.2; x += 0.61)
                Box(MetalFlag | 0x79695C, x, roofTop - h / 2 - 0.437, 0, 0.027, 0.038, depth - 0.39);
            Facades(width, depth, Elevation);
        }

        void Facades(float width, float depth, Action<double> build)
        {
            foreach (var normal in new[] { Z, X, -Z, -X })
            {
                outward = normal;
                along = V.Cross(Y, normal);
                halfDepth = (normal.Z == 0 ? width : depth) / 2;
                build(normal.Z == 0 ? depth : width);
            }
        }

        V At(double x, double y, double z) =>
            along * (float)x + Y * ((float)y - height / 2) + outward * (halfDepth + (float)z);

        // Facade coordinates run left to right as seen from the street. Depth is signed from the plaster.
        void Block(int color, double x, double y, double z, double w, double h, double d)
        {
            if ((color & GlassFlag) != 0 && h > 0.5)
                Windows.Add((Positions.Count, (float)w, (float)h, (float)x, (float)(y - h / 2) - height / 2, along));
            var p = At(x, y, z);
            Box(color, p.X, p.Y, p.Z, along.X == 0 ? d : w, h, along.X == 0 ? w : d);
        }

        // The foundation follows measured grade without tilting the windows. The outer
        // strip is a separate transparent submesh, never part of the depth caster.
        public int ContactStart { get; private set; } = -1;

        // Leaves out the facades nobody sees. The ground contact strip, appended afterwards, is not touched.
        public void RemoveHidden(int mask, UnityEngine.Vector3 metres)
        {
            if (mask == 0) return;
            var positions = Positions.ConvertAll(p => new UnityEngine.Vector3(p.X, p.Y, p.Z));
            int walls = ContactStart >= 0 ? ContactStart : Indices.Count;
            var kept = PaseoHiddenSides.Visible(positions, Indices.GetRange(0, walls), metres, mask);
            Indices.RemoveRange(0, walls);
            Indices.InsertRange(0, kept);
            if (ContactStart >= 0) ContactStart = kept.Length;
        }

        public void AddGroundContact(float width, float depth, float left, float right)
        {
            if (ContactStart >= 0) return;
            var footprint = new[] { X + Z, X - Z, -X - Z, -X + Z };
            V Corner(int i, float extra, bool grade)
            {
                var c = footprint[i % 4];
                float offset = grade ? (c.X < 0 ? left : right) : 0;
                return P(c.X * (width / 2 + extra), -height / 2 + offset, c.Z * (depth / 2 + extra));
            }
            // A short overlap hides the seam even where the measured slope starts at zero.
            if (left < 0 || right < 0)
                for (int i = 0; i < 4; i++)
                    PanelFace(Stone, Corner(i, 0, true), Corner(i + 1, 0, true),
                        Corner(i + 1, 0, false) + Y * 0.035f, Corner(i, 0, false) + Y * 0.035f);
            ContactStart = Indices.Count;
            for (int i = 0; i < 4; i++)
                PanelFace(ContactFlag, Corner(i, 0, true), Corner(i, 1.35f, true),
                    Corner(i + 1, 1.35f, true), Corner(i + 1, 0, true));
        }

        public System.Numerics.Vector4[] RoomCoordinates()
        {
            var result = new System.Numerics.Vector4[Positions.Count];
            foreach (var win in Windows)
            {
                // Each Box consists of six quads. All panes behind its mullions share a room.
                for (int i = win.first; i < win.first + 24; i++)
                {
                    var p = Positions[i];
                    result[i] = new System.Numerics.Vector4(V.Dot(p, win.axis) - win.center,
                        p.Y - win.sill, win.width, win.height);
                }
            }
            return result;
        }

        // Blender exports unit reliefs. Recompute flat normals after fitting each nonuniform opening.
        void Relief(V[] points, int[] faces, double x, double y, double z, double w, double h, double d)
        {
            V Fit(V p) => At(x + w * p.X, y + h * p.Y, z + d * p.Z);
            for (int i = 0; i < faces.Length; i += 3)
            {
                var a = Fit(points[faces[i]]);
                var b = Fit(points[faces[i + 1]]);
                var c = Fit(points[faces[i + 2]]);
                var n = V.Normalize(V.Cross(b - a, c - a));
                int start = Positions.Count;
                Vertex(a, n, trim);
                Vertex(b, n, trim);
                Vertex(c, n, trim);
                Indices.Add(start);
                Indices.Add(start + 1);
                Indices.Add(start + 2);
            }
        }

        void Elevation(double width)
        {
            bool front = outward.Z != 0;
            int floors = height >= 6 ? 2 : 1;
            double top = height - (pavilion ? 0.82 : 0.69);
            double storey = top / floors;
            int count = Math.Clamp((int)Math.Round((width - 0.84) / (theology ? 3.35 : 3.76)), 1, front ? 9 : 5);
            if (front && count % 2 == 0) count--;
            double bay = (width - 0.84) / count;
            for (int floor = 0; floor < floors; floor++)
            {
                double y = floor * storey;
                for (int j = 0; j < count; j++)
                {
                    double x = (j - (count - 1) * 0.5) * bay;
                    bool middle = front && j == count / 2;
                    bool door = floor == 0 && middle;
                    bool balcony = floor == 1 && middle && count >= 3 && !theology;
                    bool gable = !pavilion && (theology ? middle : floor == 1 || door);
                    double sill = y + (door ? 0.045 : balcony ? 0.16 : floor == 0 ? 0.74 : 0.69);
                    double lintel = y + storey - (gable ? 0.79 : 0.65);
                    double opening = Math.Min(Math.Min(bay * 0.52, door ? 1.91 : balcony ? 1.84 : theology ? 1.21 : 1.36),
                        (lintel - sill) * 0.66);
                    double pier = (bay - opening) * 0.5;
                    for (int k = -1; k <= 1; k += 2)
                        Block(wall, x + k * (opening + pier) / 2, y + storey / 2, -0.115, pier, storey, 0.23);
                    Block(wall, x, (y + storey + lintel) / 2, -0.115, opening, y + storey - lintel, 0.23);
                    Block(wall, x, (y + sill) / 2, -0.115, opening, sill - y, 0.23);
                    if (floor == 0)
                    {
                        if (!door) Block(Stone, x, 0.235, 0.012, bay, 0.47, 0.046);
                        else for (int k = -1; k <= 1; k += 2)
                            Block(Stone, x + k * (opening + pier) / 2, 0.235, 0.012, pier, 0.47, 0.046);
                    }
                    Opening(x, sill, lintel, opening, door, j + floor);
                    if (gable)
                        Relief(PedimentPoints, PedimentFaces, x, lintel + 0.12, -0.008,
                            balcony ? bay * 0.97 : opening + 0.57, balcony ? 0.58 : 0.38, balcony ? 0.93 : 0.194);
                    else
                        Block(trim, x, lintel + 0.154, 0.062, opening + 0.48, 0.073, 0.184);
                    if (balcony) Balcony(x, y, bay * 0.91, lintel);
                    if (floor == 0 && !door) Grille(x, sill, lintel, opening);
                    if (front && theology && floor > 0 && !middle && j % 2 == 0)
                        Shutters(x, sill, lintel, opening);
                    if (pavilion || theology)
                    {
                        // Pilasters and string courses on the longer Aldunate elevations.
                        if (j != 0) Block(trim, x - bay / 2, y + storey / 2, 0.018, 0.23, storey, 0.086);
                        for (int k = -1; k <= 1; k += 2)
                            for (int level = 1; level <= 3; level++)
                                Block(wall, x + k * (opening + pier) / 2, y + storey * level / 4,
                                    0.008, pier, 0.043, 0.025);
                    }
                }
                if (floor == 1)
                {
                    Block(Stone, 0, y - 0.16, 0.009, width, 0.15, 0.034);
                    Block(trim, 0, y - 0.042, 0.049, width, 0.104, 0.13);
                }
            }

            for (int k = -1; k <= 1; k += 2)
            {
                double x = k * (width / 2 - 0.21);
                Block(wall, x, top / 2, -0.11, 0.42, top, 0.22);
                int courses = (int)Math.Ceiling(top / 0.39);
                for (int i = 0; i < courses; i++)
                {
                    double length = i % 2 == 0 ? 0.445 : 0.59;
                    Block(trim, k * (width - length) / 2, (i + 0.5) * top / courses,
                        0.034, length, top / courses - 0.024, 0.091);
                }
                Block(Stone, x, 0.244, 0.05, 0.46, 0.488, 0.12);
                // One return per corner covers both perpendicular string courses.
                if (front)
                {
                    Block(trim, k * (width / 2 - 0.121), (roofTop + top) / 2, -0.121,
                        0.456, roofTop - top - 0.15, 0.456);
                    if (floors == 2) Block(trim, k * (width / 2 - 0.143), storey - 0.062, -0.143,
                        0.54, 0.19, 0.54);
                }
            }
            Block(wall, 0, (roofTop + top) / 2, -0.11, width, roofTop - top, 0.22);
            Relief(CornicePoints, CorniceFaces, 0, top - 0.05, -0.012, width + 0.4, 0.24, 0.25);
            Block(trim, 0, roofTop - 0.062, -0.03, width + 0.22, 0.124, 0.31);
            for (int i = 1; i < count; i++)
                Block(trim, (width - 0.4) * ((double)i / count - 0.5), (roofTop + top) / 2, 0.028, 0.231,
                    roofTop - top - 0.13, 0.127);
            if (pavilion && front)
            {
                // Recessed panels in the parapet over the street doors.
                for (int i = 0; i < count; i++)
                {
                    double x = (i - (count - 1) * 0.5) * bay;
                    Block(Stone, x, (top + roofTop) / 2 + 0.039, 0.015, bay - 0.56, 0.338, 0.051);
                    Block(wall, x, (top + roofTop) / 2 + 0.039, 0.041, bay - 0.67, 0.252, 0.024);
                }
            }
            if (front)
            {
                int n = (int)(width / 0.45);
                for (int i = 0; i < n; i++)
                    Block(trim, (i + 0.5) * width / n - width / 2, top - 0.113, 0.062, 0.128, 0.14, 0.146);
            }
        }

        void Shutters(double x, double bottom, double top, double w)
        {
            double h = top - bottom - 0.41;
            for (int side = -1; side <= 1; side += 2)
            {
                double center = x + side * (w * 0.75 + 0.16);
                Block(WoodFlag | accent, center, bottom + h / 2, 0.045, w * 0.47, h, 0.074);
                for (int i = 0; i < 2; i++)
                    Block(WoodFlag | 0x253B35, center, bottom + h * (0.25 + i * 0.5),
                        0.082, w * 0.47 - 0.11, h * 0.5 - 0.106, 0.018);
                for (int j = 1; j < 12; j++)
                    Block(WoodFlag | accent, center, bottom + h * j / 12, 0.098, w * 0.47 - 0.11, 0.067, 0.025);
            }
        }

        void Grille(double x, double bottom, double top, double w)
        {
            double h = top - bottom - 0.39;
            for (int i = -3; i <= 3; i++)
                Block(Iron, x + w * i / 8, bottom + h / 2, -0.004, 0.024, h, 0.029);
            for (int i = 0; i < 2; i++)
                Block(Iron, x, bottom + (i == 0 ? 0.24 : h - 0.24), 0.008, w, 0.042, 0.038);
        }

        void Opening(double x, double bottom, double top, double w, bool door, int index)
        {
            double h = top - bottom, y = (top + bottom) / 2;
            int frame = WoodFlag | accent;
            int glass = index % 3 == 0 ? 0x45585D : index % 3 == 1 ? 0x334750 : 0x526269;
            Block(GlassFlag | glass, x, y, -0.196, w, h, 0.022);
            Block(frame, x, top - 0.031, -0.11, w, 0.062, 0.09);
            Block(frame, x, top - 0.41, -0.114, w, 0.058, 0.089);
            Block(frame, x, y, -0.11, 0.073, h, 0.09);
            if (door) Block(Stone, x, bottom - 0.024, -0.03, w + 0.26, 0.042, 0.32);
            else Relief(SillPoints, SillFaces, x, bottom - 0.105, -0.203, w + 0.32, 0.116, 0.414);
            Block(trim, x, top + 0.062, 0.032, w + 0.32, 0.124, 0.105);
            Block(frame, x, bottom + 0.03, -0.108, w, 0.06, 0.094);
            for (int k = -1; k <= 1; k += 2)
            {
                if (door) Block(Stone, x + k * (w + 0.118) / 2, bottom + 0.094, 0.033, 0.154, 0.188, 0.111);
                Block(trim, x + k * (w + 0.118) / 2, y, 0.021, 0.118, h, 0.068);
                Block(frame, x + k * (w - 0.095) / 2, y, -0.107, 0.095, h, 0.113);
                double leaf = x + k * w / 4;
                if (door)
                {
                    Block(Wood, leaf, y - 0.203, -0.124, w / 2 - 0.026, h - 0.412, 0.084);
                    Block(WoodFlag | 0x39251D, leaf, y + 0.248, -0.075, w / 2 - 0.208, h - 1.56, 0.025);
                    Block(WoodFlag | 0x845337, leaf, bottom + 0.492, -0.061, w / 2 - 0.18, 0.708, 0.05);
                    for (int edge = -1; edge <= 1; edge += 2)
                        Block(WoodFlag | 0x906144, leaf + edge * (w / 4 - 0.098),
                            y - 0.215, -0.034, 0.054, h - 0.752, 0.041);
                    Block(WoodFlag | 0x75452C, leaf, y + 0.131, -0.045, w / 2 - 0.25, h - 1.68, 0.064);
                    // Recessed door panels, narrow raised mouldings and a tarnished brass backplate.
                    foreach (double level in new[] { bottom + 0.16, bottom + 0.86, top - 0.59 })
                        Block(WoodFlag | 0x906144, leaf, level, -0.032, w / 2 - 0.13, 0.051, 0.039);
                    Block(MetalFlag | 0x765530, x + k * 0.085, bottom + 1.047, -0.036, 0.084, 0.308, 0.024);
                    Block(MetalFlag | 0xBD9051, x + k * 0.085, bottom + 1.047, -0.023, 0.038, 0.214, 0.066);
                }
                else
                {
                    Block(frame, leaf, y, -0.118, 0.034, h, 0.05);
                    for (int i = 1; i <= 2; i++)
                        Block(frame, leaf, bottom + (h - 0.41) * i / 3, -0.109, w / 2, 0.04, 0.058);
                }
            }
        }

        void Balcony(double x, double y, double w, double lintel)
        {
            Block(Stone, x, y + 0.047, 0.36, w, 0.165, 0.8);
            Block(trim, x, y + 0.096, 0.744, w, 0.104, 0.074);
            for (int k = -1; k <= 1; k += 2)
            {
                double side = x + k * (w / 2 - 0.038);
                Block(trim, side, (lintel + y) / 2 + 0.09, 0.696, 0.158, lintel - y, 0.158);
                Block(trim, side, lintel, 0.696, 0.25, 0.24, 0.25);
                Block(Stone, side, y + 0.33, 0.696, 0.23, 0.42, 0.23);
                Pipe(Iron, At(side, y - 0.512, 0), At(side, y - 0.023, 0.645), 0.034);
                Block(Iron, side, y + 1.078, 0.367, 0.057, 0.065, 0.744);
                for (int j = 1; j <= 4; j++) Block(Iron, side, y + 0.592, 0.142 * j, 0.032, 0.949, 0.032);
            }
            int n = (int)Math.Ceiling(w / 0.144);
            for (int i = 0; i <= n; i++)
                Block(Iron, x + (w - 0.076) * ((double)i / n - 0.5), y + 0.596, 0.71, 0.032, 0.95, 0.032);
            foreach (double level in new[] { 0.26, 0.916, 1.076 })
                Block(Iron, x, y + level, 0.71, w, 0.052, 0.062);
        }
    }
}
#endif
