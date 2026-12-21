#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using System;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    public sealed partial class PaseoPeriodBuilding
    {
        const int Concrete = ConcreteFlag | 0xB8B0A0;
        const int Aluminium = MetalFlag | 0xC3C8C5, Steel = MetalFlag | 0x425767;
        const int Brick = BrickFlag | 0xA75B40;
        readonly bool theology, pavilion;

        PaseoPeriodBuilding(float width, float h, float depth, string id, PaseoEpoch epoch)
        {
            height = h;
            roofTop = h + RoofLift;
            modern = epoch == PaseoEpoch.Y2000;
            theology = id == "Teologia";
            pavilion = id == "X1";
            wall = theology ? 0xF0E2CC : pavilion ? 0xE3CFAC : 0xE3E2D9;
            trim = modern ? Aluminium : ConcreteFlag | 0xDFD8C6;
            accent = theology ? WoodFlag | 0x884330 : MetalFlag | (pavilion ? 0x39645E : 0x255673);

            // Glass and spandrels sit at different depths inside a continuous shell.
            bool pitched = !modern && (theology || pavilion);
            double roof = pitched ? 0.72 : 0.38;
            Box(Shadow, 0, -roof / 2, 0, width - 0.64, h - roof, depth - 0.64);
            Facades(width, depth, span => CampusElevation(span, h - roof));
            // Close the band between the original wall head and the lifted eaves.
            if (pitched)
            {
                Box(wall, 0, h / 2 - roof + RoofLift / 2, 0, width, RoofLift, depth);
                Gable(width, depth, roof);
            }
            else
            {
                double band = roof + RoofLift - 0.092;
                Box(0x777675, 0, h / 2 - roof + band / 2, 0, width, band, depth);
                Box(modern ? Steel : Stone, 0, roofTop - h / 2 - 0.046, 0, width + 0.28, 0.092, depth + 0.28);
            }
        }

        void CampusElevation(double span, double top)
        {
            bool front = outward.Z != 0;
            int floors = height >= 6 ? 2 : 1;
            double storey = top / floors;
            int count = Math.Max(1, (int)Math.Round((span - 0.32) / (pavilion ? 3.65 : 3.25)));
            if (front && count % 2 == 0) count++;
            // Keep the central glazed lobby. Classrooms use solid returns and raised sills.
            double pier = modern ? (front ? 0.39 : 0.68) : (front ? 0.52 : 0.77);
            double step = (span - pier) / count;
            double opening = step - pier;
            int middle = count / 2;

            for (int k = 0; k <= count; k++)
            {
                double x = (k - count * 0.5) * step;
                bool jamb = front && (k == middle || k == middle + 1);
                int color = jamb && modern ? accent : modern || theology ? wall : Concrete;
                Block(color, x, top / 2, -0.083, pier, top, 0.49);
                if (!modern)
                    Block(Stone, x, 0.185, 0.034, pier + 0.048, 0.37, 0.294);
                if (modern && front && !theology && !jamb && k > 0 && k < count)
                    Block(trim, x, top / 2, 0.244, 0.066, top, 0.29);
            }
            for (int floor = 0; floor < floors; floor++)
            {
                double y = floor * storey;
                for (int j = 0; j < count; j++)
                {
                    double x = (j - (count - 1) * 0.5) * step;
                    bool entrance = front && j == middle;
                    bool door = entrance && floor == 0;
                    double sill = door ? 0.12 : entrance && modern ? 0.04 : modern ? 0.89 : 1.14;
                    double head = storey - (entrance ? 0.42 : modern ? 0.68 : 0.89);
                    int apron = modern ? (theology ? Brick : wall) : theology ? wall : Brick;
                    Block(door ? Stone : apron, x, y + sill / 2, -0.16, opening, sill, 0.346);
                    Block(modern ? wall : trim, x, y + (head + storey) / 2, -0.16, opening, storey - head, 0.346);
                    if (door) Entrance(opening, head);
                    else
                    {
                        Glazing(x, y + sill, y + head, opening, j + 3 * floor, entrance);
                        Block(trim, x, y + sill - 0.042, -0.026, opening, 0.084, 0.385);
                        if (modern && front && !entrance)
                            SunScreen(x, y + head, opening);
                    }
                    Block(Shadow, x, y + head - 0.042, -0.074, opening, 0.084, 0.265);
                }
                Block(modern ? accent : Concrete, 0, y + storey - 0.147, 0.07, span + 0.12, 0.212, 0.27);
                Block(modern ? Aluminium : Stone, 0, y + storey - 0.255, 0.116, span, 0.035, 0.2);
            }

            if (front && !modern) Gallery(step, count, storey);
            if (front && modern)
            {
                // Glazed entrance visor suspended from the wall on diagonal steel stays.
                Block(GlassFlag | 0x679399, 0, 2.81, 0.71, step + 0.84, 0.067, 1.55);
                Block(Steel, 0, 2.79, 1.48, step + 0.91, 0.113, 0.085);
                for (int k = -1; k <= 1; k += 2)
                {
                    double x = k * (step / 2 - 0.08);
                    Block(Steel, x, 2.739, 0.713, 0.069, 0.119, 1.54);
                    Pipe(Aluminium, At(x, Math.Min(top - 0.08, 3.67), 0.05), At(x, 2.86, 1.39), 0.024);
                }
            }
            // Rainwater pipe with wall clamps.
            double pipe = span / 2 - 0.19;
            Pipe(modern ? Aluminium : Stone, At(pipe, 0.08, 0.275), At(pipe, top, 0.275), 0.056);
            for (double y = 0.27; y < top; y += 1.87)
                Block(Iron, pipe, y, 0.217, 0.124, 0.045, 0.231);
        }

        void Glazing(double x, double bottom, double top, double w, int index, bool entrance)
        {
            double h = top - bottom, y = (top + bottom) / 2;
            int frame = modern ? Steel : theology ? accent : Iron;
            int panes = modern ? (entrance ? 3 : 2) : 4;
            int glass = modern ? 0x31566A : 0x3C4A4D;
            Block(GlassFlag | glass, x, y, -0.203, w, h, 0.045);
            // Vary the depth of blinds between rooms, leaving some completely open.
            if (!entrance && index % 3 != 0)
            {
                double drop = h * (index % 3 == 1 ? 0.22 : 0.48);
                Block(ClothFlag | (modern ? 0x91A6AB : 0xAC9E83), x, top - drop / 2, -0.17, w, drop, 0.012);
                Block(frame, x, top - drop, -0.151, w, 0.029, 0.032);
            }
            for (int i = 0; i <= panes; i++)
                Block(frame, x + (w - 0.055) * ((double)i / panes - 0.5), y, -0.115, 0.055, h, 0.15);
            Block(frame, x, top - (modern ? 0.48 : 0.42), -0.114, w, 0.052, 0.134);
            Block(frame, x, bottom + 0.044, -0.116, w, 0.088, 0.14);
            if (!modern)
                Block(frame, x, bottom + 0.44 * h, -0.119, w, 0.036, 0.12);
        }

        void Entrance(double w, double head)
        {
            double leaf = Math.Min(0.96, w * 0.44);
            int frame = modern ? Aluminium : Wood;
            double lintel = Math.Min(head - 0.07, 2.47);
            Block(GlassFlag | 0x203F4A, 0, (head + 0.1) / 2, -0.233, w, head - 0.1, 0.074);
            Block(frame, 0, lintel, -0.095, w, 0.107, 0.205);
            Block(frame, 0, lintel / 2, -0.105, 0.076, lintel, 0.18);
            for (int side = -1; side <= 1; side += 2)
            {
                Block(frame, side * leaf, head / 2, -0.105, 0.094, head, 0.18);
                Block(frame, side * leaf / 2, modern ? 0.21 : 0.51, -0.118, leaf, modern ? 0.21 : 0.8, 0.115);
                Block(frame, side * leaf / 2, 1, -0.096, leaf, 0.09, 0.179);
                Block(modern ? Iron : MetalFlag | 0xC6A265, side * 0.14, 1.19, 0.051, 0.038, 0.51, 0.119);
            }
            Block(Concrete, 0, 0.046, 0.336, w + 0.22, 0.092, 0.738);
        }

        void Gallery(double step, int count, double storey)
        {
            double y = Math.Min(3.02, storey - 0.32), width = step * count;
            Block(Stone, 0, 0.024, 0.69, width + 0.29, 0.048, 1.38);
            Block(theology ? accent : Concrete, 0, y, 0.64, width + 0.39, 0.158, 1.51);
            Block(theology ? Wood : accent, 0, y - 0.089, 1.373, width + 0.41, 0.124, 0.094);
            for (int i = 0; i <= count; i++)
            {
                double x = (i - count * 0.5) * step;
                Block(theology ? trim : Concrete, x, y / 2, 1.135, 0.173, y, 0.173);
                Block(Stone, x, 0.188, 1.135, 0.249, 0.376, 0.249);
                if (theology)
                {
                    Block(Wood, x, y - 0.172, 1.135, 0.386, 0.197, 0.247);
                    for (int side = -1; side <= 1; side += 2)
                        if (side < 0 ? i > 0 : i < count)
                            Pipe(accent, At(x, y - 0.65, 1.135), At(x + side * 0.66, y - 0.111, 1.135), 0.051);
                }
            }
        }

        void SunScreen(double x, double head, double w)
        {
            if (theology)
            {
                // Timber fins on one side of each window.
                for (int k = 0; k < 6; k++)
                    Block(WoodFlag | (k % 2 == 0 ? 0x925133 : 0xAC6942), x - w / 2 + 0.09 + 0.147 * k,
                        head - 1.048, 0.119, 0.068, 2.18, 0.268);
            }
            else
            {
                for (int k = 0; k < 4; k++)
                    Block(trim, x, head - 0.136 * k, 0.212 - 0.049 * k, w, 0.045, 0.465);
                for (int sign = -1; sign <= 1; sign += 2)
                    Block(Steel, x + sign * (w / 2 - 0.13), head - 0.199, 0.198, 0.036, 0.48, 0.043);
            }
        }

        void Gable(double width, double depth, double rise)
        {
            double y = roofTop - height / 2;
            var ridge = P(0, y - 0.045, 0);
            var x = X * (float)(width / 2 + 0.34);
            for (int k = -1; k <= 1; k += 2)
            {
                var eave = P(0, y - rise, k * (depth / 2 + 0.43));
                var slope = eave - ridge;
                Face(theology ? 0xB55F3E : 0x647677, (ridge + eave) / 2, x, -k * slope / 2);
                Face(theology ? Wood : Steel, eave - 0.066f * Y, k * x, 0.066f * Y);
                for (double a = -width / 2; a < width / 2; a += theology ? 0.213 : 0.48)
                    Pipe(theology ? 0x96492E : 0x778888, ridge + P(a, 0, 0), eave + P(a, 0, 0), theology ? 0.036 : 0.022, 5);
            }
            Pipe(theology ? 0xBE7250 : Steel, ridge - x, ridge + x, 0.045);
            for (int side = -1; side <= 1; side += 2)
            {
                var p = P(side * width / 2, y - rise, 0);
                var half = Z * (float)(depth / 2);
                int first = Positions.Count;
                Vertex(p + side * half, side * X, wall);
                Vertex(p - side * half, side * X, wall);
                Vertex(p + Y * (float)(rise - 0.045), side * X, wall);
                Indices.Add(first); Indices.Add(first + 1); Indices.Add(first + 2);
            }
        }
    }
}
#endif
