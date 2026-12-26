using System;

namespace AncorRA.AR
{
    // Plan stations in metres. First axis points from the lower court towards the bend,
    // second axis points along the promenade between X1 and Teologia.
    public static class PaseoTrainPath
    {
        public const float Radius = 10.5f, Approach = 18.1f, Exit = 29f;
        public const float BendEnd = Approach + Radius * (float)Math.PI / 2;
        public const float Length = BendEnd + Exit;
        // Extend the tangent behind the longer train without moving the bend or promenade.
        const float East = 22.07666f + 9 * C, North = 5.57083f - 9 * S;
        public const float TargetEast = 16f, TargetNorth = 8.8f, TargetHeight = 1.56f;
        public const float Lower = -0.44f, Upper = 1.01f;
        const float RampStart = 11f, RampEnd = 29f, Ease = 3f;
        const int Steps = 180;
        const float Step = (RampEnd - RampStart) / Steps;
        static readonly float[] ramp = BuildRamp();
        public static readonly float RailLength = Length + (ramp[Steps] - RampEnd);

        // Quadratic vertical transitions avoid pitch jumps at the foot and crest.
        public static float Elevation(float station)
        {
            if (station <= RampStart) return Lower;
            if (station >= RampEnd) return Upper;
            float a = station - RampStart, b = RampEnd - station;
            float span = RampEnd - RampStart - Ease;
            float run = a < Ease ? a * a / (2 * Ease)
                : b < Ease ? span - b * b / (2 * Ease) : a - Ease * 0.5f;
            return Lower + (Upper - Lower) * run / span;
        }

        // Invert measured rail distance so wheel rotation, speed and sound include the climb.
        static float[] BuildRamp()
        {
            var result = new float[Steps + 1];
            result[0] = RampStart;
            for (int i = 1; i <= Steps; i++)
            {
                float s = RampStart + i * Step;
                float dy = Elevation(s) - Elevation(s - Step);
                result[i] = result[i - 1] + (float)Math.Sqrt(Step * Step + dy * dy);
            }
            return result;
        }

        public static float Station(float distance)
        {
            if (distance <= RampStart) return distance;
            if (distance >= ramp[Steps]) return RampEnd + (distance - ramp[Steps]);
            int i = Array.BinarySearch(ramp, distance);
            if (i >= 0) return RampStart + i * Step;
            i = ~i;
            return RampStart + Step * (i - 1 + (distance - ramp[i - 1]) / (ramp[i] - ramp[i - 1]));
        }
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
        public const float Hold = 2f, Duration = 35f;
        /// <summary>Seconds of looking at 1950 before the train comes without being called.</summary>
        public const float Patience = 20f;
        /// <summary>Seconds between one pass and the next, while 1950 stays on show.</summary>
        public const float Pause = 25f;
        /// <summary>Seconds until the next pass when the last one was cut short or 1950 is chosen again.</summary>
        public const float Again = 6f;
        /// <summary>How long a pass goes on unseen when the campus or the free track is lost; back in time, it fades in again.</summary>
        public const float Grace = 4f;
        public const float FadeSeconds = 0.7f;
        public const float Travel = Duration - 1.25f;
        public const float Scale = 1.95f;
        public static readonly float TrackLength = PaseoTrainPath.RailLength;
        public const float TrainLength = 9.48f * Scale;
        public const float WheelRadius = 0.315f * Scale, CoachRadius = 0.20f * Scale;
        // Longitudinal offsets measured from the rear of the convoy, in travel order.
        // Leave space between inner corners on the 10.5 m bend.
        internal static readonly float[] Centres = { 1.24f * Scale, 4.21f * Scale, 7.65f * Scale };
        internal static readonly float[] Axles = { 0.43f * Scale, 2.05f * Scale, 3.40f * Scale, 5.02f * Scale, 6.80f * Scale, 7.65f * Scale, 8.50f * Scale };
        // The nose starts at the lower end of the existing rails. The rest of the train
        // follows the unseen continuation of the tangent until it reaches the same point.
        public const float EntranceLength = 4.8f, DepartureLength = 6f;
        // Allow the rear buffers to clear the exit plane before dissolving the street.
        public static readonly float TravelDistance = TrackLength + TrainLength + 0.35f;
        public static float RearAt(float seconds) => DistanceAt(seconds) - TrainLength;
        static float Smooth(float fraction)
        {
            float t = Math.Clamp(fraction, 0, 1);
            return t * t * (3 - 2 * t);
        }
        public static float Visibility(float distance) =>
            Smooth(Math.Min(distance / EntranceLength, (TrackLength - distance) / DepartureLength));
        public static float StreetVisibility(float seconds) =>
            Smooth(Math.Min(seconds / 1.2f, (Duration - seconds) / (Duration - Travel)));
        // Where the train is best seen from. The circle around it is wide on purpose: with a zone of 2.5 × 3.6 m an
        // ordinary localization error was enough to never see the mark. The track itself is excluded by Clearance.
        public const float ViewEast = 4.9f, ViewNorth = 15.1f, ViewRadius = 9f;
        public static bool InZone(float east, float north)
        {
            float dx = east - ViewEast, dz = north - ViewNorth;
            return dx * dx + dz * dz <= ViewRadius * ViewRadius;
        }

        // How far from the centre of the screen the mark may be and still count, as a fraction of the short side.
        public const float AimTolerance = 0.2f, KeepTolerance = 0.28f;

        /// <summary>
        /// Where to draw the mark, in viewport coordinates, for a target projected to (x, y, z). A target out of view or
        /// behind the camera keeps the mark at the side to turn towards, clear of the plate above and the edges.
        /// </summary>
        public static (float x, float y, bool away, float dx, float dy) Mark(float x, float y, float z)
        {
            // Behind the camera the projection is mirrored. Turn horizontally first.
            if (z <= 0f) return x > 0.5f ? (0.12f, 0.5f, true, -1f, 0f) : (0.88f, 0.5f, true, 1f, 0f);
            bool away = x < 0f || x > 1f || y < 0f || y > 1f;
            if (!away) return (x, y, false, 0f, 0f);
            // Intersect the ray with the inset frame instead of snapping diagonals to a corner.
            float dx = x - 0.5f, dy = y - 0.5f;
            float scale = Math.Max(Math.Abs(dx) / 0.38f, Math.Abs(dy) / 0.28f);
            return (0.5f + dx / scale, 0.5f + dy / scale, true, dx, dy);
        }

        public float Progress => (float)(held / Hold);
        public bool Running { get; private set; }
        /// <summary>The mark that calls the train is only for the first pass; the next ones come on their own.</summary>
        public bool Ready => !Running && !introduced;
        /// <summary>A pass is under way or about to be: time to build the mesh and the sound, so the whistle is on time.</summary>
        public bool Soon => Running || held > 0 || wait < 6;
        /// <summary>0 = gone, 1 = whole. Nothing of the scene is ever cut from one frame to the next.</summary>
        public float Presence { get; private set; }
        public float Rear => RearAt((float)elapsed);
        public float Seconds => (float)elapsed;
        double held, elapsed, missing, wait = Patience;
        bool introduced;

        // Ease into motion, then keep rolling through the exit. The last portion of the
        // tangent is invisible, just like the approach before the nose reaches the rails.
        public static float DistanceAt(float seconds)
        {
            const double ramp = 1.5;
            double time = Math.Clamp(seconds, 0, Travel);
            double u = time / ramp;
            double area = time < ramp ? ramp * u * u * u * (1 - u / 2) : time - ramp / 2;
            return (float)(TravelDistance * area / (Travel - ramp / 2));
        }

        /// <param name="available">1950 is placed on screen and nobody stands on the track.</param>
        /// <param name="canStart">Nothing covers the camera and the track is near.</param>
        /// <param name="aimed">Inside the viewing zone and looking at the mark.</param>
        /// <param name="leaving">The era changed: the pass ends as soon as it has faded out.</param>
        public void Tick(bool available, bool canStart, bool aimed, float dt, bool leaving = false)
        {
            if (dt < 0) return;
            if (Running)
            {
                held = 0;
                elapsed += dt;
                missing = available ? 0 : missing + dt;
                Presence = Math.Clamp(Presence + (available ? dt : -dt) / FadeSeconds, 0f, 1f);
                if (elapsed + 1e-6 >= Duration) Finish(Pause);
                else if (Presence <= 0 && (leaving || missing >= Grace)) Finish(Again);
                return;
            }
            // Whoever has already seen it and comes back to 1950 does not wait the whole pause again.
            if (leaving && introduced) wait = Math.Min(wait, Again);
            // Do not count a stalled frame or time spent in the background as aiming or waiting.
            if (!available || !canStart || dt > 0.25f)
            {
                held = 0;
                return;
            }
            wait -= dt;
            held = Ready && aimed ? held + dt : 0;
            if (held + 1e-6 < Hold && wait > 0) return;
            held = elapsed = missing = 0;
            // The street has its own fade in (StreetVisibility) and each car appears along the entrance.
            Presence = 1;
            Running = introduced = true;
        }

        /// <summary>Ends at once, for when nobody sees it: the app went to the background.</summary>
        public void Stop()
        {
            held = 0;
            if (Running) Finish(Again);
        }

        void Finish(float pause)
        {
            Running = false;
            Presence = 0;
            wait = pause;
        }
    }
}
