#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;

namespace AncorRA.AR
{
    // One mono clip per vehicle in travel order. Unity handles panning and distance.
    public static class PaseoTrainSound
    {
        public const int Rate = 22050;
        public const float JointSpacing = 3.84f;
        const double Tau = 2 * Math.PI;

        // Band-pass biquad. Normalize for unit RMS under uniform [-1,1] excitation
        // so changing a resonance's bandwidth doesn't change its mix level.
        sealed class Band
        {
            readonly double gain, feedback, damping;
            double x1, x2, y1, y2;

            public Band(double hz, double width)
            {
                double omega = Tau * hz / Rate;
                double alpha = Math.Sin(omega) * width / (2 * hz);
                gain = Math.Sqrt(3 * alpha / (1 + alpha));
                feedback = 2 * Math.Cos(omega) / (1 + alpha);
                damping = (1 - alpha) / (1 + alpha);
            }

            public double Filter(double x)
            {
                double y = gain * (x - x2) + feedback * y1 - damping * y2;
                x2 = x1;
                x1 = x;
                y2 = y1;
                y1 = y;
                return y;
            }
        }

        // A short steel contact, a lower suspension response and a weaker rebound.
        // Excite broad resonances instead of repeating pitched sine notes.
        static float[] Impact(Random rng, double pitch)
        {
            var wave = new float[Rate / 3];
            var axle = new Band(182 * pitch, 96);
            var rail = new Band(478 * pitch, 115);
            var rim = new Band(779 * pitch, 204);
            var edge = new Band(1840 * pitch, 950);
            var flange = new Band(1120 * pitch, 48);
            double reboundDelay = 0.036 + 0.042 * rng.NextDouble();
            for (int i = 0; i < wave.Length; i++)
            {
                double t = (double)i / Rate;
                double noise = 2 * rng.NextDouble() - 1;
                double bounce = t < reboundDelay ? 0 : Math.Exp(-55 * (t - reboundDelay));
                double strike = Math.Min(1, t * 650) * Math.Exp(-85 * t) + 0.44 * bounce;
                double body = (1 - Math.Exp(-170 * t)) * Math.Exp(-18 * t);
                wave[i] = (float)(0.071 * axle.Filter(noise * body)
                    + 0.092 * rail.Filter(noise * (0.88 * body + 0.44 * strike))
                    + 0.087 * rim.Filter(noise * (strike + 0.33 * body)) + 0.044 * edge.Filter(noise * strike)
                    + 0.026 * flange.Filter(noise * body));
            }
            // Short, diffuse returns from the two facades; apply only to wheel strikes.
            var dry = (float[])wave.Clone();
            for (int tap = 0; tap < 28; tap++)
            {
                double time = 0.024 + 0.007 * tap + 0.004 * rng.NextDouble();
                int delay = (int)(Rate * time);
                float gain = (float)(0.31 * Math.Exp(-10 * time) * (tap % 2 == 0 ? 1 : -1));
                for (int i = delay; i < wave.Length; i++)
                    wave[i] += gain * dry[i - delay];
            }
            return wave;
        }

        static double Whistle(double t, double hiss)
        {
            if (t >= 2) return 0;
            double envelope = Math.Min(1, t * 8) * Math.Min(1, (2 - t) * 2);
            double phase = Tau * (370 * t + 0.06 * Math.Sin(26 * t));
            return envelope * (0.12 * Math.Sin(phase) + 0.08 * Math.Sin(phase * 1.49)
                + 0.04 * Math.Sin(phase * 2.01) + 0.02 * hiss);
        }

        public static float[][] Render()
        {
            var rng = new Random(1950);
            var hits = new float[12][];
            for (int i = 0; i < hits.Length; i++)
                hits[i] = Impact(rng, 0.84 + 0.31 * rng.NextDouble());

            var clips = new float[PaseoTrainPass.Centres.Length][];
            for (int car = 0; car < clips.Length; car++)
                clips[car] = RenderVehicle(car, rng, hits);
            return clips;
        }

        static float[] RenderVehicle(int car, Random rng, float[][] hits)
        {
            const int count = (int)(Rate * PaseoTrainPass.Duration);
            var samples = new float[count];
            bool engine = car == 2;
            double pitch = engine ? 0.88 : 1 + 0.04 * car;
            var floor = new Band(132 * pitch, 96);
            var frame = new Band(295 * pitch, 157);
            var tread = new Band(510 * pitch, 155);
            var steel = new Band(735 * pitch, 241);
            var flange = new Band(1240 * pitch, 62);
            double mid = 0, air = 0, drift = 0;
            float previous = PaseoTrainPass.RearAt(0);
            int first = car * 2, end = engine ? PaseoTrainPass.Axles.Length : first + 2;
            const int block = 64;
            float from = previous, to = previous;
            double level = 0, bend = 0;
            for (int i = 0; i < count; i++)
            {
                // Evaluate motion at 344 Hz, then interpolate the joint crossings at audio rate.
                if (i % block == 0)
                {
                    double seconds = (double)i / Rate;
                    from = to;
                    // After the last wheel leaves the rails let the last impact ring out,
                    // then skip the silent tail instead of synthesizing it on the phone.
                    if (from + PaseoTrainPass.Axles[first] > PaseoTrainPass.TrackLength + 1f) break;
                    to = PaseoTrainPass.RearAt((float)(seconds + (double)block / Rate));
                    double speed = (to - from) * Rate / block;
                    // The whistle carries ahead of the train. Wheel noise builds as each vehicle arrives.
                    // Use the leading axle on arrival and the trailing one on departure.
                    // Switch only mid-route, where both gains are already at unity.
                    int audibleAxle = from < PaseoTrainPass.TrackLength / 2 ? end - 1 : first;
                    level = Math.Sqrt(Math.Clamp(speed / 2.7, 0, 1))
                        * PaseoTrainPass.Visibility(from + PaseoTrainPass.Axles[audibleAxle]);
                    double position = PaseoTrainPath.Station(from + PaseoTrainPass.Centres[car]);
                    bend = Math.Clamp(Math.Min(position - PaseoTrainPath.Approach, PaseoTrainPath.BendEnd - position) / 3, 0, 1);
                }
                float d = from + (to - from) * (i % block) / block;
                double noise = 2 * rng.NextDouble() - 1;
                drift += 0.0005 * (noise - drift);
                double rumble = 0.011 * floor.Filter(noise) + 0.014 * frame.Filter(noise);
                double contact = 0.017 * tread.Filter(noise) + 0.012 * steel.Filter(noise)
                    + 0.012 * bend * flange.Filter(noise);
                double value = (rumble + contact * (1 + 19 * drift)) * level;
                if (car == 1)
                {
                    // Keep the original whistle and steam cadence at their original emitter.
                    mid += 0.22 * (noise - mid);
                    air += 0.55 * (noise - air);
                    double pulse = Math.Pow(0.5 + 0.5 * Math.Cos(2 * d / PaseoTrainPass.WheelRadius), 5);
                    value += Whistle((double)i / Rate, air - mid) + 0.18 * pulse * (air - mid) * level;
                }

                // Every axle crosses the same rail joints, including during acceleration.
                for (int axle = first; axle < end; axle++)
                {
                    float offset = PaseoTrainPass.Axles[axle];
                    if (d + offset < 0 || d + offset > PaseoTrainPass.TrackLength) continue;
                    int joint = (int)((d + offset) / JointSpacing);
                    if (joint == (int)((previous + offset) / JointSpacing)) continue;
                    var wave = hits[rng.Next(hits.Length)];
                    double weight = engine ? 0.95 : 0.79;
                    double gain = weight * (joint % 3 == 0 ? 1.1 : 0.73) * (0.69 + 0.57 * rng.NextDouble()) * level;
                    for (int j = 0; j < wave.Length && i + j < count; j++)
                        samples[i + j] += (float)(gain * wave[j]);
                }
                previous = d;
                samples[i] = (float)(Math.Tanh((samples[i] + value) * 1.5) * Math.Min(1, (count - 1 - i) / 900.0));
            }
            return samples;
        }
    }
}
#endif
