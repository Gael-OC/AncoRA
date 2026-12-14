#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;

namespace AncorRA.AR
{
    // A mono soundtrack in train time. Unity handles listener distance and panning.
    public static class PaseoTrainSound
    {
        public const int Rate = 22050;
        public const float JointSpacing = 3.84f;
        const double Tau = 2 * Math.PI;

        // Metal impact, followed by damped rail and axle resonances.
        static float[] Impact(Random rng, double pitch)
        {
            var wave = new float[Rate / 4];
            for (int i = 0; i < wave.Length; i++)
            {
                double t = (double)i / Rate, a = Tau * t * pitch;
                double strike = (2 * rng.NextDouble() - 1) * Math.Exp(-290 * t);
                double body = Math.Sin(106 * a) + 0.64 * Math.Sin(217 * a);
                double ring = Math.Sin(765 * a) + 0.52 * Math.Sin(1549 * a);
                wave[i] = (float)(0.33 * strike + 0.16 * body * Math.Exp(-33 * t) + 0.074 * ring * Math.Exp(-24 * t));
            }
            return wave;
        }

        public static float[] Render()
        {
            var rng = new Random(1950);
            var samples = new float[(int)(Rate * PaseoTrainPass.Duration)];
            var hits = new[] { Impact(rng, 1), Impact(rng, 0.91), Impact(rng, 1.08) };
            double low = 0, mid = 0, air = 0, previous = 0;
            int hit = 0;
            for (int i = 0; i < samples.Length; i++)
            {
                double t = (double)i / Rate, d = PaseoTrainPass.DistanceAt((float)t);
                double speed = (PaseoTrainPass.DistanceAt((float)t + 0.02f) - PaseoTrainPass.DistanceAt((float)t - 0.02f)) / 0.04;
                double level = Math.Min(1, speed / 2.7);
                double noise = 2 * rng.NextDouble() - 1;
                low += 0.036 * (noise - low);
                mid += 0.22 * (noise - mid);
                air += 0.55 * (noise - air);
                double turns = d / (Tau * PaseoTrainPass.WheelRadius);
                double pulse = Math.Pow(0.5 + 0.5 * Math.Cos(2 * Tau * turns), 5);
                double roll = 0.31 * low + 0.066 * (mid - low) + (0.026 + 0.18 * pulse) * (air - mid);
                double value = roll * Math.Sqrt(level);
                if (t < 2)
                {
                    double envelope = Math.Min(1, t * 8) * Math.Min(1, (2 - t) * 2);
                    double phase = Tau * (370 * t + 0.06 * Math.Sin(26 * t));
                    value += envelope * (0.12 * Math.Sin(phase) + 0.08 * Math.Sin(phase * 1.49)
                        + 0.04 * Math.Sin(phase * 2.01) + 0.02 * (air - mid));
                }
                // Each axle crosses the same joints, including during acceleration and braking.
                foreach (float offset in PaseoTrainPass.Axles)
                {
                    if ((int)((d + offset) / JointSpacing) == (int)((previous + offset) / JointSpacing)) continue;
                    var wave = hits[hit++ % hits.Length];
                    double gain = (0.72 + 0.24 * rng.NextDouble()) * Math.Sqrt(level);
                    for (int j = 0; j < wave.Length && i + j < samples.Length; j++)
                        samples[i + j] += (float)(gain * wave[j]);
                }
                previous = d;
                samples[i] = (float)(Math.Tanh((samples[i] + value) * 1.5) * Math.Min(1, (samples.Length - 1 - i) / 900.0));
            }
            return samples;
        }
    }
}
#endif
