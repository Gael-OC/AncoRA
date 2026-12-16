#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;

namespace AncorRA.AR
{
    // Arc length in metres. First axis points from the X towards the bend,
    // second axis points along the promenade between X1 and Teologia.
    public static class PaseoTrainPath
    {
        public const float Radius = 10.5f, Approach = 9.1f, Exit = 29f;
        public const float BendEnd = Approach + Radius * (float)Math.PI / 2;
        public const float Length = BendEnd + Exit;
        public const float Deck = 1.10f;
        const float East = 22.07666f, North = 5.57083f;
        const float C = 0.83867057f, S = 0.54463904f;

        public static (float east, float north) Point(float distance)
        {
            float arc = Math.Max(0, Math.Min(distance, BendEnd) - Approach) / Radius;
            float a = Math.Min(distance, Approach) + Radius * (float)Math.Sin(arc);
            float b = Radius * (1 - (float)Math.Cos(arc)) + Math.Max(0, distance - BendEnd);
            return (East - C * a - S * b, North + S * a - C * b);
        }

        public static float Clearance(float east, float north)
        {
            float a = -C * (east - East) + S * (north - North);
            float b = -S * (east - East) - C * (north - North);
            float x = a - Approach, y = b - Radius;
            float straight = Math.Max(0, -a) + Math.Max(0, x);
            float exit = Math.Max(0, -y) + Math.Max(0, y - Exit);
            double square = Math.Min(straight * straight + b * b, (x - Radius) * (x - Radius) + exit * exit);
            if (x >= 0 && y <= 0)
                return Math.Min((float)Math.Sqrt(square), Math.Abs((float)Math.Sqrt(x * x + y * y) - Radius));
            return (float)Math.Sqrt(square);
        }
    }

    public sealed class PaseoTrainPass
    {
        public const float Hold = 5f, Duration = 21f, Cooldown = 30f;
        public const float TrackLength = PaseoTrainPath.Length, TrainLength = 9.10f;
        public const float WheelRadius = 0.315f, CoachRadius = 0.20f;
        // Longitudinal offsets measured from the rear of the convoy, in travel order.
        internal static readonly float[] Centres = { 1.24f, 4.03f, 7.27f };
        internal static readonly float[] Axles = { 0.43f, 2.05f, 3.22f, 4.84f, 6.42f, 7.27f, 8.12f };
        public const float Travel = TrackLength - TrainLength;
        // Horizontal ellipse fitted to the yellow area. The AR camera is above the ground.
        public const float ViewEast = 4.9f, ViewNorth = 15.1f;
        public static bool InZone(float east, float north)
        {
            float dx = (east - ViewEast) / 1.25f;
            float dz = (north - ViewNorth) / 1.8f;
            return dx * dx + dz * dz <= 1f;
        }

        public float Progress => (float)(held / Hold);
        public bool Running { get; private set; }
        public bool Ready => !Running && cooldown <= 0 && !needsExit;
        public float Distance => DistanceAt((float)elapsed);
        public float Seconds => (float)elapsed;
        double held, elapsed, cooldown;
        bool needsExit;

        // Integrate a smooth velocity ramp at both ends; cruise through the bend.
        public static float DistanceAt(float seconds)
        {
            const double ramp = 3;
            double time = Math.Min(Duration, Math.Max(0, seconds));
            double edge = Math.Min(time, Duration - time);
            double u = edge / ramp;
            double area = edge < ramp ? ramp * u * u * u * (1 - u / 2) : edge - ramp / 2;
            double distance = Travel * area / (Duration - ramp);
            return (float)(time <= Duration / 2 ? distance : Travel - distance);
        }

        public void Tick(bool available, bool inZone, bool aimed, float dt)
        {
            // Do not count a stalled frame or time spent in the background as aiming.
            if (!available || dt < 0 || (!Running && dt > 0.25f))
            {
                held = 0;
                if (Running) Finish();
                return;
            }
            if (Running)
            {
                elapsed += dt;
                if (elapsed >= Duration) Finish();
                return;
            }
            cooldown = Math.Max(0, cooldown - dt);
            if (!inZone || !aimed) needsExit = false;
            held = Ready && inZone && aimed ? held + dt : 0;
            if (held + 1e-6 < Hold) return;
            held = elapsed = 0;
            Running = true;
        }

        void Finish()
        {
            Running = false;
            cooldown = Cooldown;
            needsExit = true;
        }
    }
}
#endif
