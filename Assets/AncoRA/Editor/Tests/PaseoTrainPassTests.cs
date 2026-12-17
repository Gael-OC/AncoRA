using AncorRA.AR;
using NUnit.Framework;

namespace AncorRA.Tests
{
    public class PaseoTrainPassTests
    {
        [Test]
        public void SoundCoversThePassAndStopsWithTheWheels()
        {
            float[] samples = PaseoTrainSound.Render();
            Assert.AreEqual(PaseoTrainPass.Duration * PaseoTrainSound.Rate, samples.Length);
            double rolling = 0;
            float peak = 0;
            for (int i = 0; i < samples.Length; i++)
            {
                peak = System.Math.Max(peak, System.Math.Abs(samples[i]));
                if (i > 5 * PaseoTrainSound.Rate && i < 15 * PaseoTrainSound.Rate)
                    rolling += samples[i] * samples[i];
            }
            Assert.IsTrue(peak < 1 && rolling / (10 * PaseoTrainSound.Rate) > 0.001);
            Assert.AreEqual(0f, samples[samples.Length - 1]);
        }

        [Test]
        public void ObserverAndTargetAreSeparate()
        {
            Assert.IsTrue(PaseoTrainPass.InZone(4.9f, 15.1f));
            Assert.IsTrue(PaseoTrainPass.InZone(5.8f, 15.4f));
            Assert.IsFalse(PaseoTrainPass.InZone(6.3f, 15.1f));
            Assert.IsFalse(PaseoTrainPass.InZone(4.9f, 17f));
            Assert.IsFalse(PaseoTrainPass.InZone(19.3f, 10.3f));
        }

        static void Frames(PaseoTrainPass state, int count, bool inZone = true, bool aimed = true)
        {
            for (int i = 0; i < count; i++)
                state.Tick(true, inZone, aimed, 1f / 60);
        }

        [Test]
        public void BothConditionsMustHoldForFiveContinuousSeconds()
        {
            var state = new PaseoTrainPass();
            Frames(state, 400, false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 299);
            Assert.IsFalse(state.Running);
            Frames(state, 1, aimed: false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 299);
            Frames(state, 1, false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 299);
            Assert.IsFalse(state.Running);
            Frames(state, 1);
            Assert.IsTrue(state.Running);
        }

        [Test]
        public void LosingLocalizationOrChangingEraCancelsActivationAndPlayback()
        {
            var state = new PaseoTrainPass();
            Frames(state, 250);
            state.Tick(false, true, true, 0);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 300);
            Assert.IsTrue(state.Running);
            state.Tick(false, false, false, 0);
            Assert.IsFalse(state.Running);
        }

        [Test]
        public void TrainKeepsGoingWhenFollowingItAndDoesNotLoop()
        {
            var state = new PaseoTrainPass();
            Frames(state, 300);
            Frames(state, (int)(PaseoTrainPass.Duration * 30), false, false);
            Assert.AreEqual(PaseoTrainPass.Travel / 2, state.Distance, 0.001f);
            Frames(state, (int)(PaseoTrainPass.Duration * 30));
            Assert.IsFalse(state.Running);
            Frames(state, 1900);
            Assert.IsFalse(state.Ready);
            Frames(state, 1, aimed: false);
            Assert.IsTrue(state.Ready);
        }

        [Test]
        public void TurnFollowsPromenadeAndMaintainsClearance()
        {
            var start = PaseoTrainPath.Point(0);
            var end = PaseoTrainPath.Point(PaseoTrainPath.Length);
            Assert.AreEqual(22.08f, start.east, 0.01f);
            Assert.AreEqual(-15.87f, end.east, 0.1f);
            Assert.AreEqual(-16.88f, end.north, 0.1f);
            Assert.IsTrue(PaseoTrainPath.Clearance(4.9f, 15.1f) > 3.3f);
            for (int i = 0; i < 360; i++)
            {
                double angle = i * System.Math.PI / 180;
                Assert.IsTrue(PaseoTrainPath.Clearance(4.9f + 1.25f * (float)System.Math.Cos(angle),
                    15.1f + 1.8f * (float)System.Math.Sin(angle)) > 1.5f);
            }
            var previous = start;
            for (int i = 1; i <= 540; i++)
            {
                var point = PaseoTrainPath.Point(i * 0.1f);
                Assert.AreEqual(0, PaseoTrainPath.Clearance(point.east, point.north), 0.0001f);
                float x = point.east - previous.east;
                float z = point.north - previous.north;
                Assert.AreEqual(0.01f, x * x + z * z, 0.00001f);
                if (i < 90) Assert.IsTrue(x < 0 && z > 0);
                if (i > 260) Assert.IsTrue(x < 0 && z < 0);
                previous = point;
            }
        }

        [Test]
        public void MotionIsMonotonicAndFitsOnRails()
        {
            float previous = 0;
            for (int i = 0; i <= PaseoTrainPass.Duration * 100; i++)
            {
                float d = PaseoTrainPass.DistanceAt(i * 0.01f);
                Assert.IsTrue(d >= previous && d + PaseoTrainPass.TrainLength <= PaseoTrainPass.TrackLength + 0.0001f);
                previous = d;
            }
            Assert.AreEqual(PaseoTrainPass.Travel, previous, 0.0001f);
        }
    }
}
