#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using V = System.Numerics.Vector3;

namespace AncorRA.AR
{
    // Geometry in metres. +Z is the nose, Y=0 is the track datum.
    // Build each rigid assembly once; wheels and coaches share the resulting meshes.
    public sealed class PaseoSteamMesh : PaseoPeriodMesh
    {
        const int Coal = 0x201F1E, Iron = 0x383937, Rim = 0x736E60, Shell = 0x353C40;
        const int Rust = 0x704633, Brass = 0xB48C50, Steel = 0x988F7E, Glass = GlassFlag | 0x344550;
        const int Timber = 0x603427, Panel = 0x88472C, Cream = 0xC7AB77, Lamp = 0xFFEDAA;

        void Roof(double z, double length, double height)
        {
            for (int i = -10; i < 10; i++)
            {
                double a = i * 0.064, b = a + 0.064;
                var p = P(a, height - 0.37 * a * a, z);
                var q = P(b, height - 0.37 * b * b, z);
                var half = Z * (float)(length / 2);
                Face(i % 4 == 0 ? Iron : Shell, (p + q) / 2, half, (q - p) / 2);
                for (int k = -1; k <= 1; k += 2)
                    Face(Iron, (p + q) / 2 + k * half - Y * 0.04f, k * (q - p) / 2, Y * 0.04f);
            }
            for (int k = -1; k <= 1; k += 2)
                Box(Coal, k * 0.627, height - 0.165, z, 0.036, 0.054, length);
        }

        void Window(double z, double width, double height)
        {
            Box(Coal, 0, 1.235, z, 1.135, height + 0.06, width + 0.048);
            Box(Glass, 0, 1.235, z, 1.144, height, width);
            Box(GlassFlag | 0x708089, 0, 1.235 + height * 0.33, z, 1.148, height * 0.32, width);
            Box(Timber, 0, 1.235 + height * 0.16, z, 1.153, 0.02, width);
            Box(Rim, 0, 1.235 - height * 0.5, z, 1.17, 0.018, width + 0.06);
        }

        void Boiler()
        {
            var center = P(0, 1.066, 0);
            Turn(Shell, center, Z, 48, -0.83, 0.407, 0.75, 0.407, 0.79, 0.42);
            Turn(0x292B2A, center, Z, 48, 0.78, 0.421, 1.282, 0.421, 1.3, 0.401, 1.3, 0);
            foreach (double z in new[] { -0.72, -0.27, 0.24, 0.73, 0.82, 1.246 })
            {
                double r = z < 0.77 ? 0.41 : 0.425;
                Turn(Rim, center + Z * (float)z, Z, 40, -0.022, r - 0.01, -0.016, r + 0.006, 0.016, r + 0.006, 0.022, r - 0.01);
            }
            // Cast iron smokebox door, hinge straps, dogs and central locking wheel.
            Turn(Rim, center, Z, 48, 1.295, 0.39, 1.329, 0.379, 1.329, 0.335, 1.30, 0.327);
            Turn(Iron, center, Z, 48, 1.30, 0.33, 1.36, 0.30, 1.401, 0.15, 1.41, 0);
            for (int i = 0; i < 24; i++)
            {
                double a = Tau * i / 24;
                var offset = P(Math.Cos(a), Math.Sin(a), 0);
                Pipe(Steel, center + 0.362f * offset + Z * 1.325f, center + 0.362f * offset + Z * 1.348f, 0.011, 6);
                if (i % 3 == 0)
                    Pipe(Coal, center + 0.296f * offset + Z * 1.36f, center + 0.38f * offset + Z * 1.345f, 0.017);
                if (i % 4 == 0)
                    Pipe(Rim, center + Z * 1.444f, center + 0.104f * offset + Z * 1.444f, 0.008);
            }
            Turn(Rim, center, Z, 24, 1.435, 0.108, 1.455, 0.108, 1.455, 0.094, 1.435, 0.094);
            Pipe(Brass, center + Z * 1.40f, center + Z * 1.47f, 0.028);
            for (int k = -1; k <= 1; k += 2)
                Box(Coal, -0.267, 1.066 + k * 0.13, 1.361, 0.24, 0.03, 0.038);

            // Riveted hinge plates, hinge pin and grab rail around the smokebox door.
            Pipe(Rim, P(-0.357, 0.874, 1.377), P(-0.357, 1.258, 1.377), 0.017);
            for (int k = -1; k <= 1; k += 2)
            {
                double y = 1.066 + k * 0.13;
                Pipe(Iron, P(-0.357, y - 0.034, 1.377), P(-0.357, y + 0.034, 1.377), 0.027);
                for (int j = 0; j < 3; j++)
                    Pipe(Steel, P(-0.302 + j * 0.061, y, 1.372), P(-0.302 + j * 0.061, y, 1.393), 0.009, 6);
            }
            V last = center + P(0.403, 0, 1.356);
            for (int j = 1; j <= 24; j++)
            {
                double a = j * Math.PI / 24;
                V next = center + P(0.403 * Math.Cos(a), 0.403 * Math.Sin(a), 1.356);
                Pipe(Rim, last, next, 0.012);
                if (j % 4 == 0) Pipe(Iron, next, next - 0.082f * Z, 0.015);
                last = next;
            }

            // Funnel, steam dome, sand dome and lamp.
            Turn(Coal, P(0, 0, 1.01), Y, 32, 1.42, 0.179, 1.49, 0.155, 1.52, 0.103,
                1.77, 0.122, 1.85, 0.149, 1.89, 0.149, 1.89, 0.118, 1.76, 0.105);
            Turn(Rim, P(0, 0, 1.01), Y, 32, 1.843, 0.149, 1.86, 0.153);
            foreach (double z in new[] { -0.45, 0.41 })
                Turn(Shell, P(0, 0, z), Y, 24, 1.413, 0.21, 1.49, 0.162, 1.62, 0.158, 1.671, 0.13, 1.692, 0.08, 1.697, 0);
            Pipe(Brass, P(0, 1.45, -0.06), P(0, 1.688, -0.06), 0.036);
            Box(Coal, 0, 1.49, 1.289, 0.146, 0.14, 0.15);
            var lamp = P(0, 1.603, 0);
            Turn(Iron, lamp, Z, 32, 1.16, 0, 1.18, 0.12, 1.392, 0.128);
            Turn(Brass, lamp, Z, 32, 1.367, 0.135, 1.405, 0.135, 1.408, 0.113);
            Turn(Coal, lamp, Z, 32, 1.407, 0.113, 1.412, 0.101);
            Turn(Lamp, lamp, Z, 32, 1.412, 0.102, 1.432, 0.062, 1.437, 0);
            for (int j = 0; j < 12; j++)
            {
                V bolt = lamp + P(0.121 * Math.Cos(j * Tau / 12), 0.121 * Math.Sin(j * Tau / 12), 1.406);
                Pipe(Iron, bolt, bolt + 0.009f * Z, 0.006, 6);
            }
            // Bell on a cast yoke, whistle and steam feed.
            Turn(Brass, P(0, 0, -0.06), Y, 20, 1.525, 0.102, 1.55, 0.075, 1.63, 0.061, 1.656, 0.018);
            Pipe(Brass, P(0.12, 1.44, -0.68), P(0.12, 1.704, -0.68), 0.021);
            for (int side = -1; side <= 1; side += 2)
            {
                double x = side * 0.132;
                Pipe(Iron, P(x, 1.428, -0.06), P(x, 1.679, -0.06), 0.013);
                Pipe(Iron, P(x, 1.679, -0.06), P(0, 1.679, -0.06), 0.013);
            }
        }

        void Locomotive()
        {
            Box(Coal, 0, 0.572, -0.06, 0.41, 0.22, 3.07);
            Box(Iron, 0, 0.688, -0.07, 1.12, 0.054, 3.20);
            Box(Coal, 0, 0.637, -0.1, 1.096, 0.053, 3.19);
            Boiler();
            Box(Iron, 0, 1.14, -1.19, 1.12, 1.02, 0.92);
            Window(-1.21, 0.555, 0.465);
            Box(Rim, 0, 0.95, -1.19, 1.145, 0.022, 0.91);
            Box(Iron, 0, 1.678, -1.19, 0.96, 0.104, 0.923);
            Box(Iron, 0, 1.736, -1.19, 0.653, 0.06, 0.923);
            Roof(-1.19, 1.125, 1.828);
            for (int k = -1; k <= 1; k += 2)
            {
                double x = k * 0.464;
                // External steam pipes, unions and handrails framing the smokebox.
                Pipe(0x905D3E, P(x, 0.916, -0.74), P(x, 0.916, 0.94), 0.038, 12);
                Pipe(Iron, P(x, 0.916, 0.94), P(x, 0.665, 1.24), 0.041);
                for (int j = 0; j <= 4; j++)
                {
                    double z = -0.66 + j * 0.394;
                    Pipe(Rim, P(x, 0.916, z), P(x, 0.916, z + 0.032), 0.049);
                    Box(Iron, x, 0.805, z, 0.03, 0.185, 0.024);
                }
                Pipe(Rim, P(k * 0.53, 0.67, 1.48), P(k * 0.468, 1.178, 1.224), 0.014);
                Pipe(Iron, P(k * 0.35, 1.2, 1.256), P(k * 0.45, 0.705, 1.46), 0.019);
                Box(Rust, k * 0.447, 0.699, 1.49, 0.224, 0.064, 0.106);
                // Cast buffers and a drooping brake hose, kept clear of the pilot.
                Pipe(Coal, P(k * 0.386, 0.562, 1.60), P(k * 0.386, 0.562, 1.697), 0.049);
                Turn(Iron, P(k * 0.386, 0.562, 0), Z, 20, 1.681, 0, 1.69, 0.087, 1.713, 0.087, 1.721, 0);
                V end = P(k * 0.149, 0.55, 1.605);
                for (int j = 1; j <= 8; j++)
                {
                    double t = j * Math.PI / 8;
                    V next = P(k * (0.214 - 0.065 * Math.Cos(t)), 0.55 - 0.215 * Math.Sin(t), 1.605 + 0.088 * Math.Sin(t));
                    Pipe(j == 4 ? Brass : Coal, end, next, 0.014, 6);
                    end = next;
                }
                Box(Glass, k * 0.394, 1.414, -0.722, 0.24, 0.336, 0.028);
                Box(Iron, k * 0.583, 1.235, -1.21, 0.021, 0.465, 0.026);
                Box(Brass, k * 0.566, 0.838, -1.18, 0.022, 0.11, 0.274);
                Box(Coal, k * 0.58, 0.838, -1.18, 0.008, 0.091, 0.256);
                for (int j = -1; j <= 1; j += 2)
                    Pipe(Coal, P(k * 0.563, 0.272, -1.47 + 0.134 * j), P(k * 0.563, 0.67, -1.47 + 0.134 * j), 0.015);
                for (int i = 0; i < 3; i++)
                    Box(Rim, k * 0.533, 0.29 + i * 0.12, -1.47, 0.16, 0.027, 0.31);
                Pipe(Steel, P(k * 0.59, 0.56, -1.60), P(k * 0.59, 1.51, -1.60), 0.012);
                Pipe(Steel, P(x, 1.178, -0.82), P(x, 1.178, 1.27), 0.015);
                Pipe(Rust, P(x, 0.818, -0.73), P(x, 0.818, 0.77), 0.028);
                Pipe(Brass, P(x, 0.865, -0.73), P(x, 0.865, 0.38), 0.012);
                Pipe(Iron, P(x, 0.82, 0.77), P(x, 1.014, 0.88), 0.036);
                Pipe(Iron, P(x, 1.014, 0.88), P(x, 1.014, 1.16), 0.036);
                Pipe(Rim, P(x, 1.178, 1.27), P(x, 0.68, 1.42), 0.018);
                for (int i = 0; i < 5; i++)
                {
                    double z = -0.6 + i * 0.435;
                    Pipe(Iron, P(k * 0.38, 1.178, z), P(x, 1.178, z), 0.016);
                }
                for (int i = 0; i < 26; i++)
                    Pipe(Rim, P(k * 0.553, 0.68, -1.59 + i * 0.121), P(k * 0.569, 0.68, -1.59 + i * 0.121), 0.009, 6);
                for (int guide = -1; guide <= 1; guide += 2)
                    Pipe(Rim, P(x, 0.454 + guide * 0.064, 0.492), P(x, 0.454 + guide * 0.064, 1.17), 0.013);
                Box(Iron, x, 0.559, 0.506, 0.064, 0.14, 0.05);
                Pipe(Iron, P(x, 0.454, 1.146), P(x, 0.454, 1.468), 0.137, 20);
                Pipe(Rim, P(x, 0.454, 1.458), P(x, 0.454, 1.482), 0.115, 18);
                Pipe(Steel, P(x, 0.454, 1.48), P(x, 0.454, 1.514), 0.036);
            }
            // Buffer beam, coupler and swept pilot with individual bars.
            Box(Rust, 0, 0.565, 1.535, 1.196, 0.206, 0.142);
            Box(Coal, 0, 0.569, 1.637, 0.166, 0.111, 0.194);
            for (int i = -9; i <= 9; i++)
            {
                double nose = 1.794 - Math.Abs(i) * 0.023;
                Pipe(Iron, P(i * 0.053, 0.474, 1.547), P(i * 0.058, 0.206, nose), 0.014, 6);
                if (i % 2 == 0) Pipe(Rim, P(i * 0.068, 0.617, 1.60), P(i * 0.068, 0.617, 1.62), 0.016, 6);
            }
            for (int k = -1; k <= 1; k += 2)
                Pipe(Coal, P(0, 0.21, 1.794), P(k * 0.533, 0.21, 1.583), 0.026);
        }

        void Coach()
        {
            Box(Coal, 0, 0.473, 0, 0.41, 0.148, 2.41);
            Box(Timber, 0, 0.997, 0, 1.12, 0.97, 2.39);
            for (int j = -3; j <= 3; j++) Window(j * 0.311, 0.238, 0.387);
            for (int j = -18; j <= 18; j++)
                Box(j % 5 == 0 ? Timber : Panel, 0, 0.784, j * 0.063, 1.137, 0.362, 0.059);
            foreach (double height in new[] {0.589, 0.97, 1.478})
                Box(Cream, 0, height, 0, 1.16, 0.014, 2.396);
            Box(Timber, 0, 1.515, 0, 1.105, 0.08, 2.39);
            Box(Timber, 0, 1.571, 0, 0.78, 0.065, 2.39);
            Roof(0, 2.47, 1.675);
            Box(Iron, 0, 1.694, 0, 0.44, 0.106, 2.074);
            Box(Shell, 0, 1.751, 0, 0.498, 0.038, 2.135);
            for (int k = -1; k <= 1; k += 2)
            {
                Box(Coal, 0, 0.99, k * 1.204, 0.408, 0.95, 0.034);
                Box(Glass, 0, 1.236, k * 1.222, 0.272, 0.345, 0.02);
                Box(Iron, 0, 0.453, k * 0.805, 1.018, 0.092, 0.562);
                Box(Rim, 0, 0.366, k * 0.805, 1.025, 0.105, 0.127);
                for (int j = -4; j <= 4; j++)
                    Box(Coal, k * 0.224, 1.695, j * 0.212, 0.014, 0.055, 0.171);
                for (int side = -1; side <= 1; side += 2)
                {
                    double x = side * 0.362;
                    Box(Brass, side * 0.568, 1.23, k * 1.135, 0.039, 0.54, 0.025);
                    Box(Rim, side * 0.516, 0.376, k * 1.106, 0.167, 0.03, 0.205);
                    Pipe(Iron, P(side * 0.529, 0.376, k * 1.106), P(side * 0.529, 0.548, k * 1.106), 0.014);
                    for (int j = 0; j < 3; j++)
                        Box(j == 2 ? Rim : Coal, side * 0.512, 0.468 - 0.027 * j, k * 0.805, 0.044, 0.021, 0.55 - j * 0.089);
                    Box(Glass, x, 1.232, k * 1.197, 0.187, 0.383, 0.016);
                    Pipe(Brass, P(x, 0.534, k * 1.246), P(x, 1.03, k * 1.246), 0.012);
                }
            }
        }

        void Wheels(double r)
        {
            Pipe(Coal, P(-0.43, 0, 0), P(0.43, 0, 0), 0.041);
            for (int k = -1; k <= 1; k += 2)
            {
                var axis = k * X;
                Turn(Steel, V.Zero, axis, 36, 0.33, r, 0.437, r, 0.442, r - 0.018, 0.33, r - 0.018, 0.33, r);
                Turn(Coal, V.Zero, axis, 36, 0.34, r - 0.018, 0.443, r - 0.018, 0.443, r - 0.046, 0.34, r - 0.046, 0.34, r - 0.018);
                for (int i = 0; i < 14; i++)
                {
                    double a = Tau * i / 14;
                    var h = P(0.416 * k, 0, 0);
                    Pipe(Iron, h, h + P(0, Math.Cos(a) * (r - 0.033), Math.Sin(a) * (r - 0.033)), 0.014, 5);
                }
                Pipe(Rim, P(0.343 * k, 0, 0), P(0.463 * k, 0, 0), 0.069, 16);
                Pipe(Coal, P(0.455 * k, 0, 0), P(0.481 * k, 0, 0), 0.044, 12);
                if (r > 0.25)
                {
                    var pin = P(0.456 * k, k > 0 ? 0.155 : 0, k < 0 ? 0.155 : 0);
                    Pipe(Rim, P(0.456 * k, 0, 0), pin, 0.039);
                    Pipe(Brass, pin, pin + axis * 0.069f, 0.035);
                }
            }
        }

        // Unit stock for rods and couplers, sharing the engine's entry mask and metal finish.
        public static PaseoSteamMesh Bar(int color)
        {
            var mesh = new PaseoSteamMesh();
            mesh.Box(color, 0, 0, 0, 1, 1, 1);
            return mesh;
        }

        public const float AxleWidthScale = PaseoStreetTrack.RailOffset / 0.39f;

        // The body origin sits on the running surface. Axles have their own pivot.
        PaseoSteamMesh FullSize(bool axle)
        {
            const float scale = PaseoTrainPass.Scale;
            for (int i = 0; i < Positions.Count; i++)
            {
                V p = Positions[i];
                if (!axle) p.Y -= PaseoStreetTrack.RailHeight;
                p *= scale;
                if (axle) p.X *= AxleWidthScale / scale;
                Positions[i] = p;
                if (axle)
                {
                    V n = Normals[i];
                    n.X *= scale / AxleWidthScale;
                    Normals[i] = V.Normalize(n);
                }
            }
            return this;
        }

        public static PaseoSteamMesh Engine() { var m = new PaseoSteamMesh(); m.Locomotive(); return m.FullSize(false); }
        public static PaseoSteamMesh Carriage() { var m = new PaseoSteamMesh(); m.Coach(); return m.FullSize(false); }
        public static PaseoSteamMesh Axle(float radius)
        {
            var m = new PaseoSteamMesh();
            m.Wheels(radius / PaseoTrainPass.Scale);
            return m.FullSize(true);
        }
    }
}
#endif
