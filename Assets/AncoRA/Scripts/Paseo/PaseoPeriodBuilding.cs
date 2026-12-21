#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using System;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    // Illustrative street and campus architecture. The fitted box supplies the orientation and size.
    public sealed partial class PaseoPeriodBuilding : PaseoPeriodMesh
    {
        const int Stone = 0x837364, Shadow = 0x52473D, Iron = 0x303F44, Wood = 0x623D2D;
        readonly int wall, trim, accent;
        readonly bool modern;
        readonly float height;
        float halfDepth;
        V along, outward;

        public static PaseoPeriodBuilding Create(string id, float width, float height, float depth,
            PaseoEpoch epoch = PaseoEpoch.Y1950)
        {
            if (width < 3 || height < 3 || depth < 3) return null;
            if (epoch == PaseoEpoch.Y1980 || epoch == PaseoEpoch.Y2000)
            {
                if (id != "CienciasBasicas" && id != "Teologia" && id != "X1") return null;
                return new PaseoPeriodBuilding(width, height, depth, id, epoch);
            }
            if (epoch != PaseoEpoch.Y1950) return null;
            return id switch
            {
                "CienciasBasicas" => new(width, height, depth, 0xD0BDA0, 0xF3E6CE, 0x36657A, true),
                "Teologia" => new(width, height, depth, 0xD59871, 0xFFE9C4, 0x446256, false),
                "X1" => new(width, height, depth, 0xDAB473, 0xF4E5C7, 0x854333, false),
                "EIC" => new(width, height, depth, 0xAABDBA, 0xF0E5D4, 0x374B52, true),
                _ => null
            };
        }

        PaseoPeriodBuilding(float width, float h, float depth, int plaster, int stone, int paint, bool modern)
        {
            wall = plaster;
            trim = stone;
            accent = paint;
            this.modern = modern;
            height = h;
            // Place the glazing behind the piers.
            Box(Shadow, 0, 0, 0, width - 0.42, h - 0.12, depth - 0.42);
            Box(0x957B66, 0, h / 2 - 0.24, 0, width - 0.12, 0.16, depth - 0.12);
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
            var p = At(x, y, z);
            Box(color, p.X, p.Y, p.Z, along.X == 0 ? d : w, h, along.X == 0 ? w : d);
        }

        void Elevation(double width)
        {
            int floors = height >= 6 ? 2 : 1;
            double storey = (height - (modern ? 0.58 : 0.72)) / floors;
            int count = Math.Max(1, (int)Math.Round((width - 0.6) / (modern ? 3.5 : 3.05)));
            double bay = (width - 0.6) / count;
            for (int floor = 0; floor < floors; floor++)
            {
                double y = floor * storey;
                for (int j = 0; j < count; j++)
                {
                    double x = (j - (count - 1) * 0.5) * bay;
                    bool door = floor == 0 && j == count / 2;
                    bool balcony = floor == 1 && count >= 3 && (modern ? j > 0 && j < count - 1 : j % 2 == 0);
                    double opening = bay * (modern ? 0.76 : door ? 0.64 : 0.57);
                    double sill = y + (door ? 0.045 : balcony ? 0.16 : floor == 0 ? 0.58 : 0.78);
                    double lintel = y + storey - (modern ? 0.49 : 0.62);
                    double pier = (bay - opening) * 0.5;
                    foreach (int k in new[] { -1, 1 })
                        Block(wall, x + k * (opening + pier) / 2, y + storey / 2, -0.115, pier, storey, 0.23);
                    Block(wall, x, (y + storey + lintel) / 2, -0.115, opening, y + storey - lintel, 0.23);
                    Block(wall, x, (y + sill) / 2, -0.115, opening, sill - y, 0.23);
                    if (floor == 0 && !door)
                        Block(Stone, x, 0.193, 0.012, bay, 0.386, 0.046);
                    Opening(x, sill, lintel, opening, door, j + floor);
                    if (balcony) Balcony(x, y, modern ? bay : opening + 0.51);
                    if (floor == 0 && !modern && j % 3 == 0 && !door)
                        Awning(x, lintel + 0.18, opening + 0.38);
                }
                if (floor == 1)
                {
                    Block(Stone, 0, y - 0.16, 0.009, width, 0.15, 0.034);
                    Block(trim, 0, y - 0.042, 0.049, width, 0.104, 0.13);
                }
            }
            for (int k = -1; k <= 1; k += 2)
            {
                double x = k * (width / 2 - 0.15);
                Block(trim, x, height / 2, -0.09, 0.302, height, 0.254);
                Block(Stone, x, 0.244, 0, 0.31, 0.488, 0.118);
                if (k == 1)
                {
                    Pipe(0x635B50, At(x, 0.09, 0.094), At(x, height - 0.26, 0.094), 0.054);
                    for (double y = 0.6; y < height - 0.35; y += 1.85)
                        Block(Iron, x, y, 0.095, 0.122, 0.038, 0.125);
                }
            }
            double top = floors * storey;
            Block(wall, 0, (height + top) / 2, -0.11, width, height - top, 0.22);
            Block(Stone, 0, top + 0.01, 0.014, width, 0.13, 0.066);
            Block(trim, 0, top + 0.12, 0.043, width + 0.2, 0.14, 0.19);
            Block(trim, 0, height - 0.07, -0.048, width + 0.24, 0.14, 0.35);
            if (!modern)
            {
                // Repeated modillions cast a broken shadow beneath the cornice.
                int n = (int)(width / 0.42);
                for (int i = 0; i < n; i++)
                    Block(trim, (i + 0.5) * width / n - width / 2, top - 0.016, 0.057, 0.122, 0.14, 0.118);
            }
        }

        void Opening(double x, double bottom, double top, double w, bool door, int index)
        {
            double h = top - bottom, y = (top + bottom) / 2;
            int frame = modern && !door ? accent : Wood;
            int glass = index % 3 == 0 ? 0x45585D : index % 3 == 1 ? 0x334750 : 0x526269;
            Block(GlassFlag | glass, x, y, -0.171, w, h, 0.028);
            Block(GlassFlag | 0x7D9398, x, top - 0.204, -0.15, w, 0.407, 0.02);
            // A few partially drawn fabric blinds behind the muntins.
            if (!door && index % 3 == 1)
            {
                double drop = Math.Min(h * 0.52, 0.54 + 0.16 * (index % 4));
                Block(0xB7A58A, x, top - 0.41 - drop / 2, -0.147, w, drop, 0.008);
                Block(0x78664F, x, top - 0.41 - drop, -0.136, w, 0.032, 0.016);
            }
            Block(frame, x, top - 0.41, -0.114, w, 0.058, 0.089);
            Block(frame, x, y, -0.11, 0.073, h, 0.09);
            Block(door ? Stone : trim, x, bottom - 0.024, -0.03, w + 0.26, door ? 0.042 : 0.105, 0.32);
            Block(trim, x, top + 0.062, 0.032, w + 0.32, 0.124, 0.105);
            if (!modern) Block(Stone, x, top + 0.14, 0.05, w + 0.43, 0.049, 0.14);
            for (int k = -1; k <= 1; k += 2)
            {
                Block(trim, x + k * (w + 0.118) / 2, y, 0.021, 0.118, h, 0.068);
                Block(frame, x + k * (w - 0.095) / 2, y, -0.107, 0.095, h, 0.113);
                double leaf = x + k * w / 4;
                if (door)
                {
                    Block(Wood, leaf, y - 0.203, -0.124, w / 2 - 0.026, h - 0.412, 0.084);
                    Block(0x39251D, leaf, y + 0.248, -0.075, w / 2 - 0.208, h - 1.56, 0.025);
                    Block(0x845337, leaf, bottom + 0.492, -0.061, w / 2 - 0.18, 0.708, 0.05);
                    Block(0xBD9051, x + k * 0.085, bottom + 1.047, -0.023, 0.038, 0.214, 0.066);
                }
                else
                {
                    Block(frame, leaf, y, -0.118, 0.034, h, 0.05);
                    Block(frame, leaf, y - 0.114, -0.12, w / 2, 0.04, 0.058);
                }
            }
        }

        void Balcony(double x, double y, double w)
        {
            Block(Stone, x, y + 0.047, 0.36, w, 0.165, 0.8);
            Block(trim, x, y + 0.096, 0.744, w, 0.104, 0.074);
            for (int k = -1; k <= 1; k += 2)
            {
                double side = x + k * (w / 2 - 0.038);
                if (!modern) Pipe(Iron, At(side, y - 0.512, 0), At(side, y - 0.023, 0.645), 0.034);
                Block(accent, side, y + 1.078, 0.367, 0.057, 0.065, 0.744);
                for (int j = 1; j <= 4; j++) Block(accent, side, y + 0.592, 0.142 * j, 0.032, 0.949, 0.032);
            }
            int n = (int)Math.Ceiling(w / 0.144);
            for (int i = 0; i <= n; i++)
                Block(accent, x + (w - 0.076) * ((double)i / n - 0.5), y + 0.596, 0.71, 0.032, 0.95, 0.032);
            foreach (double level in new[] { 0.26, 0.916, 1.076 })
                Block(accent, x, y + level, 0.71, w, 0.052, 0.062);
        }

        void Awning(double x, double y, double w)
        {
            for (int i = 0; i < 9; i++)
            {
                int cloth = i % 2 == 0 ? accent : trim;
                double a = x - w / 2 + i * w / 9, b = a + w / 9;
                PanelFace(cloth, At(a, y, 0), At(a, y - 0.41, 0.88), At(b, y - 0.41, 0.88), At(b, y, 0));
                Block(cloth, (a + b) / 2, y - 0.486, 0.878, w / 9, 0.156, 0.02);
            }
            for (int k = -1; k <= 1; k += 2)
                Pipe(Iron, At(x + k * w * 0.46, y - 0.86, 0), At(x + k * w * 0.46, y - 0.41, 0.87), 0.019);
        }
    }
}
#endif
