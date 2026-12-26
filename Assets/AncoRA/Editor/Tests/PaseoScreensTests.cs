#if UNITY_EDITOR
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UIElements;
using AncorRA.AR;

namespace AncorRA.Tests
{
    /// <summary>The screens of design «Enlozado»: which message the camera shows, what each view says and the panel scale.</summary>
    public sealed class PaseoScreensTests
    {
        static PaseoGuideInput Placed() => new()
        {
            Aligned = true,
            BuildingInView = true,
            FoundSeconds = 100f
        };

        [Test]
        public void WhileNothingIsPlacedTheGuideSearchesAndThenOffersHelp()
        {
            Assert.AreEqual(PaseoGuideState.Searching, PaseoGuide.Decide(new PaseoGuideInput()));
            Assert.AreEqual(PaseoGuideState.TakingLong,
                PaseoGuide.Decide(new PaseoGuideInput { SearchingSeconds = PaseoGuide.TakingLongSeconds }));
            Assert.AreEqual(PaseoGuideState.LookUp, PaseoGuide.Decide(new PaseoGuideInput { LookingDown = true, Lost = true }));
            Assert.AreEqual(PaseoGuideState.Lost, PaseoGuide.Decide(new PaseoGuideInput { Lost = true, SearchingSeconds = 2f }));
            // It does not stay there: it searches again and ends up offering where to look.
            Assert.AreEqual(PaseoGuideState.Searching,
                PaseoGuide.Decide(new PaseoGuideInput { Lost = true, SearchingSeconds = PaseoGuide.LostSeconds }));
            Assert.AreEqual(PaseoGuideState.TakingLong,
                PaseoGuide.Decide(new PaseoGuideInput { Lost = true, SearchingSeconds = PaseoGuide.TakingLongSeconds }));
            Assert.AreEqual(PaseoGuideState.Recognizing,
                PaseoGuide.Decide(new PaseoGuideInput { Recognizing = true, LookingDown = true }));
        }

        [Test]
        public void OncePlacedTheGuideFollowsWhatTheCameraSees()
        {
            var input = Placed();
            Assert.AreEqual(PaseoGuideState.Located, PaseoGuide.Decide(input));
            input.FoundSeconds = 0f;
            Assert.AreEqual(PaseoGuideState.Found, PaseoGuide.Decide(input));
            input.TooClose = true;
            Assert.AreEqual(PaseoGuideState.StepBack, PaseoGuide.Decide(input));
            input.BuildingInView = false;
            Assert.AreEqual(PaseoGuideState.OffScreen, PaseoGuide.Decide(input));
            // Resting the phone once it is placed is not a mistake to correct.
            input.LookingDown = true;
            Assert.AreEqual(PaseoGuideState.OffScreen, PaseoGuide.Decide(input));
        }

        [Test]
        public void AGlanceAsideChangesNothingAndGoodNewsShowsAtOnce()
        {
            var steady = new PaseoGuideSteady();
            Assert.AreEqual(PaseoGuideState.Found, steady.Settle(PaseoGuideState.Found, 1f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.Located, 4f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.OffScreen, 5f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.OffScreen, 6f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.Located, 6.1f));
            // The wait starts over.
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.OffScreen, 6.2f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.OffScreen, 7.3f));
            Assert.AreEqual(PaseoGuideState.OffScreen, steady.Settle(PaseoGuideState.OffScreen, 7.5f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.Located, 7.6f));
            Assert.AreEqual(PaseoGuideState.Located, steady.Settle(PaseoGuideState.Lost, 8f));
            Assert.AreEqual(PaseoGuideState.Lost, steady.Settle(PaseoGuideState.Lost, 9.1f));
        }

        [Test]
        public void LookingAwayLeavesOnlyASmallWayBack()
        {
            var view = new PaseoCameraView();
            var away = view.Root.Q<Button>("fuera-de-vista");
            view.SetHistoryAvailable(true);
            view.Show(PaseoGuideState.Located, "Teología");
            Assert.IsTrue(PaseoUiKit.IsHidden(away));
            view.Show(PaseoGuideState.OffScreen, "Teología", -1);
            Assert.IsFalse(PaseoUiKit.IsHidden(away));
            foreach (var other in new[] { "placa", "aviso", "historia", "visor", "nombres" })
                Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q(other)), other);
            view.SetDirectionsHidden(true);
            Assert.IsTrue(PaseoUiKit.IsHidden(away), "Con el tren pasando no compite nada.");
        }

        [Test]
        public void TooCloseTheSignStillOffersYearsAndHistory()
        {
            var view = new PaseoCameraView();
            view.SetHistoryAvailable(true);
            view.Show(PaseoGuideState.StepBack, "X1");
            Assert.AreEqual("X1", view.PlateTitle);
            Assert.AreEqual(PaseoCameraView.StepBackLine, view.PlateLine);
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("placa")));
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("historia")));
        }

        [Test]
        public void EveryBuildingHasATextForItsHistory()
        {
            foreach (var id in new[] { "CienciasBasicas", "EIC", "Teologia", "X1" })
            {
                var config = PaseoConfig.Parse(System.IO.File.ReadAllText($"Assets/AncoRA/Paseo/{id}/edificio.json"));
                Assert.Greater(config.descripcion.Length, 150, id);
                Assert.Less(config.descripcion.Length, 620, id + ": se lee de pie y al sol.");
            }
        }

        [Test]
        public void TheSignNamesTheBuildingAndSaysWhatIsOnShow()
        {
            var view = new PaseoCameraView();
            view.Show(PaseoGuideState.Located, "Ciencias Básicas");
            view.SetEpoch(PaseoEpoch.Actualidad);
            Assert.AreEqual("CIENCIAS BÁSICAS", view.PlateTitle);
            Assert.AreEqual(PaseoCameraView.TodayLine, view.PlateLine);
            view.SetEpoch(PaseoEpoch.Y1950);
            Assert.AreEqual("1950 · " + PaseoCameraView.IllustrativeNote, view.PlateLine);
            view.Show(PaseoGuideState.Found, "Ciencias Básicas");
            Assert.AreEqual(PaseoCameraView.FoundLine, view.PlateLine);
        }

        [Test]
        public void OnlyOneBottomSignShowsAtATime()
        {
            var view = new PaseoCameraView();
            var plate = view.Root.Q("placa");
            var message = view.Root.Q("aviso");
            view.Show(PaseoGuideState.Searching, "");
            Assert.IsTrue(PaseoUiKit.IsHidden(plate));
            Assert.IsFalse(PaseoUiKit.IsHidden(message));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("ver-donde")));
            view.Show(PaseoGuideState.TakingLong, "");
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("ver-donde")));
            view.Show(PaseoGuideState.Located, "X1");
            Assert.IsFalse(PaseoUiKit.IsHidden(plate));
            Assert.IsTrue(PaseoUiKit.IsHidden(message));
        }

        [Test]
        public void TheSignpostOffersTheFourYearsAndTheHistoryOnlyWithOne()
        {
            var view = new PaseoCameraView();
            view.Show(PaseoGuideState.Located, "X1");
            view.OpenChooser();
            var signs = view.Root.Q("carteles");
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("elegir-ano")));
            foreach (var epoch in PaseoEpochs.All)
                Assert.IsNotNull(signs.Q("ano-" + PaseoEpochs.Key(epoch)), PaseoEpochs.Label(epoch));
            view.SetHistoryAvailable(false);
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("historia")));
            view.SetHistoryAvailable(true);
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("historia")));
            view.CloseChooser();
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("elegir-ano")));
        }

        [Test]
        public void TheSheetsStartClosedAndClose()
        {
            var sheet = new PaseoSheetView();
            Assert.IsFalse(sheet.IsOpen);
            int closed = 0;
            sheet.Closed += () => closed++;
            sheet.ShowHelp();
            Assert.AreEqual(PaseoSheetView.HelpTitle, sheet.Heading);
            sheet.ShowHistory("X1", "", "Texto", null);
            Assert.AreEqual("X1", sheet.Heading);
            Assert.IsNull(sheet.Root.Q<Label>(className: "history__built"), "Sin año no queda un hueco.");
            sheet.Close();
            sheet.Close();
            Assert.AreEqual(1, closed);
            Assert.IsTrue(PaseoUiKit.IsHidden(sheet.Root));
        }

        [Test]
        public void TheArrivalShowsOnePageAtATime()
        {
            var view = new PaseoArrivalView();
            Assert.AreEqual(PaseoArrivalPage.Home, view.Page);
            Assert.IsNotNull(view.Root.Q<Button>("comenzar"));
            view.Show(PaseoArrivalPage.Permissions);
            Assert.IsNull(view.Root.Q<Button>("comenzar"));
            Assert.IsNotNull(view.Root.Q<Button>("continuar"));
            view.Show(PaseoArrivalPage.Denied);
            Assert.IsNotNull(view.Root.Q<Button>("abrir-ajustes"));
            view.Show(PaseoArrivalPage.Install);
            Assert.IsNotNull(view.Root.Q("fallo"));
            Assert.IsNotNull(view.Root.Q<Button>(), "Cancelling the installation must leave a way on.");
            view.Show(PaseoArrivalPage.None);
            Assert.IsFalse(view.Visible);
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root));
        }

        [Test]
        public void APointIsAnAndroidDpAndTabletsGrow()
        {
            Assert.AreEqual(3.25f, PaseoScreen.Scale(1280f, 3.25f), 0.001f, "Teléfono de 394 dp.");
            Assert.AreEqual(1.8f, PaseoScreen.Scale(720f, 2f), 0.001f, "Teléfono chico: 360 dp.");
            Assert.AreEqual(2f * 1.3f, PaseoScreen.Scale(1600f, 2f), 0.001f, "Tablet de 800 dp.");
            Assert.AreEqual(1080f / 390f, PaseoScreen.Scale(1080f, 0f), 0.001f, "Sin densidad: 390 puntos de ancho.");
        }

        [Test]
        public void ThePlanNeverWritesANameOverABuildingOrAnotherName()
        {
            var blocks = AncorRA.Editor.PaseoUiPreview.Plan();
            // From the narrow plan of a small phone lying down to a tablet's.
            foreach (var size in new[] { new Vector2(250f, 210f), new Vector2(270f, 236f), new Vector2(313f, 272f),
                         new Vector2(330f, 290f), new Vector2(362f, 400f), new Vector2(520f, 420f) })
            {
                Assert.IsTrue(PaseoPlan.Arrange(blocks, size, out var shapes, out var names));
                for (int i = 0; i < names.Length; i++)
                {
                    string where = $"{blocks[i].Name} en {size.x}×{size.y}";
                    Assert.GreaterOrEqual(names[i].xMin, 0f, where);
                    Assert.GreaterOrEqual(names[i].yMin, 0f, where);
                    Assert.LessOrEqual(names[i].xMax, size.x, where);
                    Assert.LessOrEqual(names[i].yMax, size.y, where);
                    Assert.IsFalse(names[i].Overlaps(PaseoPlan.NorthMark(size)), where + " tapa el norte");
                    for (int j = 0; j < names.Length; j++)
                    {
                        Assert.IsFalse(PaseoPlan.Overlaps(names[i], shapes[j]), $"{where} pisa {blocks[j].Name}");
                        if (j != i)
                            Assert.IsFalse(names[i].Overlaps(names[j]), $"{where} pisa el nombre de {blocks[j].Name}");
                    }
                }
            }
        }

        [Test]
        public void NamesOverBuildingsDoNotCoverEachOther()
        {
            var spots = new[] { new Rect(100f, 300f, 172f, 48f), new Rect(130f, 310f, 172f, 48f), new Rect(90f, 290f, 172f, 48f) };
            PaseoCameraView.Separate(spots, 100f, 600f);
            for (int i = 0; i < spots.Length; i++)
                for (int j = i + 1; j < spots.Length; j++)
                    Assert.IsFalse(spots[i].Overlaps(spots[j]), $"Los nombres {i} y {j} se tapan.");
            Assert.That(spots, Has.All.Matches<Rect>(r => r.yMin >= 100f && r.yMax <= 600f));
        }

        [Test]
        public void DrawsFastOnlyWhileSomethingMoves()
        {
            Assert.AreEqual(60, PaseoFrameRate.For(10f, 9.5f), "Recién tocado.");
            Assert.AreEqual(30, PaseoFrameRate.For(20f, 9.5f), "Quieto: al ritmo de la cámara.");
            Assert.AreEqual(30, PaseoFrameRate.For(0f, float.NegativeInfinity), "Nada se ha movido.");
        }

        [Test]
        public void TrainArrowHidesTheCaptionUntilTheTargetEntersThePicture()
        {
            var root = new VisualElement();
            var mark = new PaseoTrainMark();
            mark.AddTo(root);
            var screen = new PaseoScreen(390, 844, 0, 30, 0, 14);
            var caption = root.Q<Label>(className: "train-hint");
            mark.Show(new Vector2(340, 420), 0, Vector2.right, screen);
            Assert.IsTrue(mark.Visible);
            Assert.IsTrue(PaseoUiKit.IsHidden(caption));
            mark.Show(new Vector2(195, 420), .5f, Vector2.zero, screen);
            Assert.IsFalse(PaseoUiKit.IsHidden(caption));
            Assert.AreEqual(PaseoTrainMark.HoldText, caption.text);
            mark.Show(new Vector2(55, 420), 0, Vector2.left, screen);
            Assert.IsTrue(PaseoUiKit.IsHidden(caption));
            mark.Hide();
            Assert.IsFalse(mark.Visible);
        }

        [Test]
        public void CloseMotionBoostRespectsBatteryHeatAndSustainedFrameTime()
        {
            var rate = new PaseoFrameRate();
            const float idle = float.NegativeInfinity;
            for (int i = 0; i < 180; i++)
                Assert.AreEqual(60, rate.Choose(i / 60f, idle, true, false));
            Assert.AreEqual(30, rate.Choose(3, idle, false, false));
            Assert.AreEqual(30, rate.Choose(4, 4, true, true));
            Assert.AreEqual(30, rate.Choose(10, idle, true, false));
            Assert.AreEqual(60, rate.Choose(20, idle, true, false));
            for (int i = 1; i <= 60; i++) rate.Choose(20 + i / 30f, idle, true, false);
            Assert.AreEqual(30, rate.Choose(23, idle, true, false));
            Assert.AreEqual(60, rate.Choose(54, idle, true, false));
        }

        [Test]
        public void TheSignStaysInsideTheRoundedCornersOfTheGlass()
        {
            // The team's phone reports corners of 156 px at 3.25: 48 points. The sign's own corners are 12.
            const float glass = 48f, sign = 12f;
            var screen = new PaseoScreen(394f, 853f, 0f, 47f, 0f, 0f, glass);
            float fromSide = screen.PlateLeft + sign, fromBelow = screen.PlateBottom + sign;
            float reach = new Vector2(Mathf.Max(0f, glass - fromSide), Mathf.Max(0f, glass - fromBelow)).magnitude + sign;
            Assert.LessOrEqual(reach, glass - 6f, "Queda aire entre la placa y la curva.");
        }

        [Test]
        public void NothingSitsCloseToAnEdge_WhenTheSystemReportsNoInset()
        {
            // The team's phone full screen: a camera cut-out above and nothing on the other edges.
            foreach (var screen in new[] { new PaseoScreen(394f, 853f, 0f, 47f, 0f, 0f), new PaseoScreen(853f, 394f, 47f, 0f, 0f, 0f) })
            {
                Assert.GreaterOrEqual(screen.EdgeLeft, PaseoScreen.Margin);
                Assert.GreaterOrEqual(screen.EdgeRight, PaseoScreen.Margin);
                Assert.GreaterOrEqual(screen.EdgeTop, Mathf.Max(screen.Top, PaseoScreen.Margin));
                Assert.GreaterOrEqual(screen.EdgeBottom, 24f);
                Assert.AreEqual(screen.EdgeBottom, screen.PlateBottom);
                Assert.GreaterOrEqual(screen.PlateLeft, screen.EdgeLeft);
                Assert.LessOrEqual(screen.PlateLeft + screen.PlateWidth, screen.Width - screen.EdgeRight);
                Assert.Less(screen.PlateBottom + screen.PlateHeight, screen.Height * 0.4f, "La placa deja ver la cámara.");
            }
        }

        [Test]
        public void TheBottomSignStaysInsideTheScreen()
        {
            foreach (var (w, h) in new[] { (394f, 853f), (853f, 394f), (360f, 640f), (640f, 360f), (615f, 985f), (985f, 615f) })
            {
                var screen = new PaseoScreen(w, h, 0f, 30f, 0f, 14f);
                Assert.GreaterOrEqual(screen.PlateLeft, 0f, $"{w}×{h}");
                Assert.LessOrEqual(screen.PlateLeft + screen.PlateWidth, w, $"{w}×{h}");
                Assert.Less(screen.PlateBottom + screen.PlateHeight, h * 0.5f, $"{w}×{h}: la placa no tapa la mitad.");
            }
        }
    }
}
#endif
