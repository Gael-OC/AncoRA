using AncorRA.AR;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.Tests
{
    public class PaseoFondeoTests
    {
        [Test]
        public void TodayIsTheSurfaceAnd1950TheSandWithTheErasInBetweenByTheirYears()
        {
            Assert.AreEqual(0f, PaseoFondeo.Depth(PaseoEpoch.Actualidad), 1e-6f);
            Assert.AreEqual(1f, PaseoFondeo.Depth(PaseoEpoch.Y1950), 1e-6f);
            Assert.AreEqual(26f / 76f, PaseoFondeo.Depth(PaseoEpoch.Y2000), 1e-5f);
            Assert.AreEqual(46f / 76f, PaseoFondeo.Depth(PaseoEpoch.Y1980), 1e-5f);
            for (int i = 1; i < PaseoFondeo.TopDown.Length; i++)
                Assert.Greater(PaseoFondeo.Depth(PaseoFondeo.TopDown[i]), PaseoFondeo.Depth(PaseoFondeo.TopDown[i - 1]));
            Assert.AreEqual(PaseoEpochs.Count, PaseoFondeo.TopDown.Length);
        }

        [Test]
        public void TheYearCounterReadsTheDepthBack()
        {
            for (int year = PaseoFondeo.OldestYear; year <= PaseoFondeo.TodayYear; year++)
                Assert.AreEqual(year, PaseoFondeo.YearAt(PaseoFondeo.DepthOfYear(year)));
            Assert.AreEqual(PaseoFondeo.OldestYear, PaseoFondeo.YearAt(1.4f), "below the sand stays 1950");
            Assert.AreEqual(PaseoFondeo.TodayYear, PaseoFondeo.YearAt(-0.3f));
        }

        [TestCase(0.05f, PaseoEpoch.Actualidad)]
        [TestCase(0.3f, PaseoEpoch.Y2000)]
        [TestCase(0.5f, PaseoEpoch.Y1980)]
        [TestCase(0.85f, PaseoEpoch.Y1950)]
        [TestCase(2f, PaseoEpoch.Y1950)]
        [TestCase(-1f, PaseoEpoch.Actualidad)]
        public void LettingGoGoesToTheNearestEra(float depth, PaseoEpoch expected)
        {
            Assert.AreEqual(expected, PaseoFondeo.Nearest(depth));
        }

        [Test]
        public void DraggingAcrossTheMarksCountsEachOnceEitherWay()
        {
            Assert.AreEqual(3, PaseoFondeo.MarksCrossed(0f, 1f), "2000, 1980 and 1950 going down from today");
            Assert.AreEqual(3, PaseoFondeo.MarksCrossed(1f, 0f), "1980, 2000 and today going up from 1950");
            Assert.AreEqual(0, PaseoFondeo.MarksCrossed(0.1f, 0.2f));
            float d2000 = PaseoFondeo.Depth(PaseoEpoch.Y2000);
            // Two frames that meet exactly on a mark count it once.
            Assert.AreEqual(1, PaseoFondeo.MarksCrossed(d2000 - 0.01f, d2000) + PaseoFondeo.MarksCrossed(d2000, d2000 + 0.01f));
            Assert.AreEqual(1, PaseoFondeo.MarksCrossed(d2000 + 0.01f, d2000) + PaseoFondeo.MarksCrossed(d2000, d2000 - 0.01f));
        }

        [Test]
        public void TheSpringSettlesOnItsTargetWithoutRunningAway()
        {
            float position = 0f, velocity = 0f, peak = 0f;
            for (int i = 0; i < 90; i++)
            {
                position = PaseoFondeo.Spring(position, 1f, ref velocity, 1f / 30f);
                peak = Mathf.Max(peak, position);
            }
            Assert.AreEqual(1f, position, 0.005f, "three seconds at 30 fps");
            Assert.Less(peak, 1.05f, "a damping ratio of 0.8 barely overshoots");
            Assert.AreEqual(0f, velocity, 0.05f);
            float still = PaseoFondeo.Spring(0.4f, 0.4f, ref velocity, 0f);
            Assert.AreEqual(0.4f, still, 1e-6f, "no time, no move");
        }

        [Test]
        public void TheSoftSpringSwingsPastTheTargetLikeAnAnchorOnAChain()
        {
            float position = 0f, velocity = 0f, peak = 0f;
            for (int i = 0; i < 60; i++)
            {
                position = PaseoFondeo.Spring(position, 10f, ref velocity, 1f / 60f, 55f, 0.3f);
                peak = Mathf.Max(peak, position);
            }
            Assert.Greater(peak, 12f, "it overshoots");
        }

        [Test]
        public void TheSwayAndTheLeanStayGentle()
        {
            for (float t = 0f; t < 10f; t += 0.05f)
                Assert.LessOrEqual(Mathf.Abs(PaseoFondeo.Sway(t)), 2.4f + 1e-4f);
            Assert.AreEqual(12f, PaseoFondeo.Lean(5000f), 1e-6f);
            Assert.AreEqual(-12f, PaseoFondeo.Lean(-5000f), 1e-6f);
            Assert.AreEqual(0f, PaseoFondeo.Lean(0f), 1e-6f);
            Assert.Greater(PaseoFondeo.Lean(100f), 0f, "moving down leans one way");
        }

        [Test]
        public void TheWaterEdgeWavesWithinItsAmplitudeAndMovesWithTime()
        {
            for (float y = 0f; y < 900f; y += 7f)
                Assert.LessOrEqual(Mathf.Abs(PaseoFondeo.Wave(y, 1.3f, 3.5f)), 3.5f + 1e-4f);
            Assert.AreNotEqual(PaseoFondeo.Wave(100f, 0f, 3.5f), PaseoFondeo.Wave(100f, 0.5f, 3.5f));
            Assert.AreEqual(0f, PaseoFondeo.Wave(100f, 2f, 0f), 1e-6f, "amplitude 0 is a straight edge");
        }

        [Test]
        public void TheChainPaysOutWithTheAnchorAndTheAnchorHangsBelowIt()
        {
            var anchor = new PaseoHangingAnchor(48f, 14f);
            anchor.Set(40f, 0f);
            int shallow = anchor.LinkCount;
            anchor.Set(400f, 5f);
            Assert.Greater(anchor.LinkCount, shallow, "more chain when deeper");
            Assert.AreEqual(400f, anchor.Q("ancla-figura").style.top.value.value, 1e-3f);
            Assert.AreEqual(400f + anchor.AnchorHeight, anchor.style.height.value.value, 1e-3f);
            Assert.AreEqual(5f, anchor.Tilt, 1e-6f);
            anchor.Set(-20f, 0f);
            Assert.AreEqual(0f, anchor.Drop, "never above its hook");
        }

        [Test]
        public void TheGaugeSettlesOnTheEraAndSaysSoOnce()
        {
            var gauge = new PaseoAnchorGauge();
            gauge.SetInteractive(true);
            int anchored = 0, ticks = 0;
            gauge.Anchored += () => anchored++;
            gauge.MarkPassed += () => ticks++;
            gauge.Hold(0f);
            gauge.Hold(PaseoFondeo.Depth(PaseoEpoch.Y1980) + 0.01f);
            gauge.Hold(0f, held: false);
            for (int i = 0; i < 120; i++)
                gauge.Step(1f / 30f);
            Assert.AreEqual(PaseoFondeo.Depth(PaseoEpoch.Y1980), gauge.Depth, 0.01f);
            Assert.AreEqual(1, anchored, "one firm tick when it comes to rest");
            Assert.AreEqual(0, ticks, "held jumps are not drags across marks");
        }

        [Test]
        public void ADimGaugeIgnoresTapsAndKeepsItsEra()
        {
            var gauge = new PaseoAnchorGauge();
            Assert.IsTrue(gauge.Interactive, "on by default: the eras can be chosen at any time");
            gauge.SetInteractive(false);
            int asked = 0;
            gauge.EpochRequested += _ => asked++;
            gauge.PressMark(PaseoEpoch.Y1980);
            Assert.AreEqual(0, asked);
            gauge.SetEpoch(PaseoEpoch.Y2000);
            Assert.AreEqual(PaseoFondeo.Depth(PaseoEpoch.Y2000), gauge.Depth, 1e-6f, "before the first layout it jumps there");
            Assert.AreEqual(PickingMode.Ignore, gauge.Root.Q<Label>("fondeo-1980").pickingMode);
            gauge.SetInteractive(true);
            Assert.AreEqual(PickingMode.Position, gauge.Root.Q<Label>("fondeo-1980").pickingMode);
        }

        [Test]
        public void TheDrawerOpensFromItsTabAndPutsItselfAwayAfterAChoice()
        {
            var gauge = new PaseoAnchorGauge();
            var tab = gauge.Root.Q("fondeo-pestana");
            Assert.AreSame(gauge.Tab, tab);
            Assert.IsFalse(gauge.IsOpen, "closed at first: only the tab is on screen");
            Assert.IsTrue(PaseoUiKit.IsHidden(gauge.Root.Q("fondeo-fuera")), "nothing catches taps while closed");
            Assert.AreEqual(PickingMode.Position, tab.pickingMode);
            Assert.AreEqual("Hoy", gauge.Root.Q<Label>("fondeo-pestana-anio").text, "the tab says the era on show: today at first");

            gauge.Open();
            Assert.IsTrue(gauge.IsOpen);
            Assert.IsTrue(gauge.Root.ClassListContains(PaseoAnchorGauge.OpenClass));
            Assert.IsFalse(PaseoUiKit.IsHidden(gauge.Root.Q("fondeo-fuera")));
            Assert.AreEqual(PickingMode.Ignore, tab.pickingMode);

            gauge.PressMark(PaseoEpoch.Y1980);
            for (int i = 0; i < 150 && gauge.IsOpen; i++)
                gauge.Step(1f / 30f);
            Assert.IsFalse(gauge.IsOpen, "closes once the anchor rests on the chosen era");
            gauge.SetEpoch(PaseoEpoch.Y1980);
            Assert.AreEqual("1980", gauge.Root.Q<Label>("fondeo-pestana-anio").text);

            gauge.Open();
            for (int i = 0; i < 30 * 8 && gauge.IsOpen; i++)
                gauge.Step(1f / 30f);
            Assert.IsFalse(gauge.IsOpen, "and when nobody touches it for a while");

            gauge.SetInteractive(false);
            gauge.Open();
            Assert.IsFalse(gauge.IsOpen, "no drawer while the eras are off");
        }

        [Test]
        public void TheTabNudgesOutWhenABuildingIsFound()
        {
            var gauge = new PaseoAnchorGauge();
            gauge.Invite();
            gauge.Step(0.9f);
            Assert.IsTrue(gauge.Tab.ClassListContains(PaseoAnchorGauge.InviteClass));
            for (int i = 0; i < 90; i++)
                gauge.Step(1f / 30f);
            Assert.IsFalse(gauge.Tab.ClassListContains(PaseoAnchorGauge.InviteClass), "only for a moment");
        }

        [Test]
        public void WhileDraggedTheYearItWouldSettleOnLightsUp()
        {
            var gauge = new PaseoAnchorGauge();
            gauge.SetInteractive(true);
            gauge.SetEpoch(PaseoEpoch.Actualidad);
            gauge.Hold(PaseoFondeo.DepthOfYear(1985));
            gauge.Step(1f / 30f);
            Assert.IsTrue(gauge.Root.Q<Label>("fondeo-1980").ClassListContains(PaseoAnchorGauge.MarkOnClass));
            Assert.IsFalse(gauge.Root.Q<Label>("fondeo-actualidad").ClassListContains(PaseoAnchorGauge.MarkOnClass));
            gauge.Hold(PaseoFondeo.DepthOfYear(2020));
            gauge.Step(1f / 30f);
            Assert.IsTrue(gauge.Root.Q<Label>("fondeo-actualidad").ClassListContains(PaseoAnchorGauge.MarkOnClass));
            Assert.IsFalse(gauge.Root.Q<Label>("fondeo-1980").ClassListContains(PaseoAnchorGauge.MarkOnClass));
        }

        [Test]
        public void TheChainSwingsFromItsHookAndTheAnchorMiddleFollows()
        {
            var anchor = new PaseoHangingAnchor(100f, 20f);
            anchor.Set(200f, 0f);
            Assert.AreEqual(0f, anchor.AnchorMiddleFromHook().x, 1e-4f);
            anchor.SetSwing(10f);
            var middle = anchor.AnchorMiddleFromHook();
            Assert.Less(middle.x, 0f, "a positive swing moves the anchor to the left");
            Assert.AreEqual(200f + anchor.AnchorHeight * 0.55f, middle.magnitude, 1e-3f, "the chain keeps its length");
        }

        [Test]
        public void StartLetsTheWelcomeAnchorFallAndARefusalBringsItBack()
        {
            var view = new PaseoWelcomeView();
            int started = 0;
            view.Started += () => started++;
            view.PressStart();
            Assert.AreEqual(1, started);
            Assert.IsTrue(view.Falling);
            Assert.LessOrEqual(PaseoWelcomeView.FallSeconds, 1f, "the permission dialogs wait for the fall, not much longer");
            view.ShowMessage("Responde los permisos de cámara y ubicación.");
            Assert.IsTrue(view.Falling, "a plain message while the permissions are asked keeps it falling");
            view.ShowError("Sin la cámara la app no puede funcionar.");
            Assert.IsFalse(view.Falling, "it comes back up so «Comenzar» can be pressed again");
            view.PressStart();
            view.Hide();
            view.Show();
            Assert.IsFalse(view.Falling);
        }
    }
}
