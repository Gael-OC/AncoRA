using System.Collections.Generic;
using System.Reflection;
using AncorRA.AR;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.Tests
{
    public class PaseoViewsTests
    {
        [TestCase(false)]
        [TestCase(true)]
        public void TeamToolsFollowTheBuildProfile(bool teamTools)
        {
            var panel = ScriptableObject.CreateInstance<PanelSettings>();
            var host = new GameObject("Paseo");
            try
            {
                var document = host.AddComponent<UIDocument>();
                document.panelSettings = panel;
                var tour = host.AddComponent<PaseoTour>();
                var ui = host.AddComponent<PaseoUi>();
                ui.Configure(tour, null, null, null, null);
                typeof(PaseoUi).GetMethod("BuildInterface", BindingFlags.Instance | BindingFlags.NonPublic)
                    .Invoke(ui, new object[] { teamTools });
                var root = document.rootVisualElement;
                foreach (string name in new[] { "equipo", "esquina-equipo", "actividad", "grabando", "detener-captura" })
                    Assert.AreEqual(teamTools, root.Q(name) != null, name);
                foreach (string name in new[] { "logo", "comenzar", "ayuda", "estado", "panel", "tarjeta", "visor", "ayuda-hoja", "ucn-logo" })
                    Assert.IsNotNull(root.Q(name), name);
            }
            finally
            {
                Object.DestroyImmediate(host);
                Object.DestroyImmediate(panel);
            }
        }

        [Test]
        public void TheWelcomeOffersStartAndExplainsThePermissions()
        {
            var view = new PaseoWelcomeView();
            Assert.AreEqual("La app pedirá la cámara y la ubicación.", PaseoWelcomeView.DefaultNote);
            Assert.AreEqual("Comenzar", view.Root.Q<Button>("comenzar").text);
            Assert.AreEqual(PaseoWelcomeView.DefaultNote, view.Root.Q<Label>("bienvenida-nota").text);
            bool started = false;
            view.Started += () => started = true;
            view.PressStart();
            Assert.IsTrue(started);
        }

        [Test]
        public void TheWelcomeDrawsTheLogoBeforeTheNameAboveTheTitle()
        {
            var view = new PaseoWelcomeView();
            var logo = view.Root.Q<PaseoLogo>("logo");
            Assert.IsNotNull(logo);
            var brand = view.Root.Q("bienvenida-marca");
            Assert.AreSame(logo.parent, brand);
            Assert.AreEqual(0, brand.IndexOf(logo), "the logo comes first in its row");
            Assert.AreEqual("AncoRA", brand.Q<Label>(className: "paseo-welcome__kicker").text);
            Assert.AreEqual(PickingMode.Ignore, logo.pickingMode);
            var content = view.Root.Q("bienvenida-contenido");
            Assert.Less(content.IndexOf(view.Root.Q("bienvenida-cabecera")), content.IndexOf(view.Root.Q("bienvenida-principal")));
        }

        [Test]
        public void TheWelcomeShowsTheUniversityLogoAndTheStartButton()
        {
            var view = new PaseoWelcomeView();
            Assert.IsNotNull(view.Root.Q("ucn-logo"));
            Assert.AreEqual(PickingMode.Ignore, view.Root.Q("ucn-logo").pickingMode);
            Assert.AreEqual("Universidad Católica del Norte", view.Root.Q<Label>("ucn-nombre").text);
            Assert.AreEqual("Coquimbo", view.Root.Q<Label>("ucn-ciudad").text);
            var start = view.Root.Q<Button>("comenzar");
            Assert.IsNotNull(start);
            Assert.IsTrue(start.ClassListContains("paseo-button--primary"));
            Assert.IsNotNull(view.Root.Q("bienvenida-fondo"), "the level curves");
            Assert.AreEqual(PickingMode.Ignore, view.Root.Q("bienvenida-fondo").pickingMode);
            Assert.AreEqual(PaseoWelcomeView.Lead, view.Root.Q<Label>(className: "paseo-welcome__subtitle").text);
        }

        [Test]
        public void ADeniedPermissionTurnsTheNoteRedUntilANormalMessage()
        {
            var view = new PaseoWelcomeView();
            var note = view.Root.Q<Label>("bienvenida-nota");
            view.ShowError("Sin la cámara la app no puede funcionar.");
            Assert.AreEqual("Sin la cámara la app no puede funcionar.", note.text);
            Assert.IsTrue(note.ClassListContains(PaseoWelcomeView.ErrorNoteClass));
            view.ShowMessage("Responde los permisos de cámara y ubicación.");
            Assert.IsFalse(note.ClassListContains(PaseoWelcomeView.ErrorNoteClass));
            view.ShowError("Otra vez.");
            view.Hide();
            view.Show();
            Assert.IsFalse(note.ClassListContains(PaseoWelcomeView.ErrorNoteClass), "Show restores the default note");
            Assert.AreEqual(PaseoWelcomeView.DefaultNote, note.text);
        }

        [Test]
        public void ThePanelIs390PointsOnTheShortSideOfAnyPhone()
        {
            var panel = UnityEditor.AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/AncoRA/Paseo/_Ui/PaseoPanel.asset");
            Assert.IsNotNull(panel);
            Assert.AreEqual(PanelScaleMode.ScaleWithScreenSize, panel.scaleMode);
            Assert.AreEqual(new Vector2Int(390, 390), panel.referenceResolution);
            // Expand divides by the smaller of width/390 and height/390. Shrink (the larger) left a 1080 × 2400 phone
            // 176 points wide and the whole interface 2.2 times too big on the phone (18-dic-2026).
            Assert.AreEqual(PanelScreenMatchMode.Expand, panel.screenMatchMode);
        }

        [Test]
        public void TheWelcomeKeepsItsContentInsideTheSafeArea()
        {
            var view = new PaseoWelcomeView();
            view.SetSafeInsets(10f, 24f, 12f, 30f);
            Assert.AreEqual(10f, view.Root.style.paddingLeft.value.value, 1e-3f);
            Assert.AreEqual(24f, view.Root.style.paddingTop.value.value, 1e-3f);
            Assert.AreEqual(12f, view.Root.style.paddingRight.value.value, 1e-3f);
            Assert.AreEqual(30f, view.Root.style.paddingBottom.value.value, 1e-3f);
        }

        [Test]
        public void TheLogoShapeHasTenStrokesInsideItsBox()
        {
            Assert.AreEqual(10, PaseoLogoShape.Strokes.Count);
            float margin = PaseoLogoShape.StrokeWidth / 2f;
            foreach (var stroke in PaseoLogoShape.Strokes)
                foreach (var p in stroke)
                {
                    Assert.GreaterOrEqual(p.x, margin);
                    Assert.LessOrEqual(p.x, 100f - margin);
                    Assert.GreaterOrEqual(p.y, margin);
                    Assert.LessOrEqual(p.y, 100f - margin);
                }
        }

        [Test]
        public void TheLogoArmsBulgeDownwardBetweenTheFlukes()
        {
            var arms = PaseoLogoShape.Strokes[PaseoLogoShape.ArmsIndex];
            Assert.AreEqual(69f, arms[0].x, 0.01f);
            Assert.AreEqual(56f, arms[0].y, 0.01f);
            Assert.AreEqual(31f, arms[arms.Length - 1].x, 0.01f);
            Assert.AreEqual(56f, arms[arms.Length - 1].y, 0.01f);
            var lowest = arms[0];
            foreach (var p in arms) if (p.y > lowest.y) lowest = p;
            Assert.AreEqual(50f, lowest.x, 0.5f);
            Assert.AreEqual(75f, lowest.y, 0.5f);
        }

        [Test]
        public void TheWelcomeSaysWhatToDoInOneSentenceUnderTheAnchor()
        {
            var view = new PaseoWelcomeView();
            Assert.AreEqual(PaseoWelcomeView.Title, view.Root.Q<Label>("bienvenida-titulo").text);
            Assert.IsTrue(view.Root.Q<Label>("bienvenida-titulo").enableRichText, "the last words go yellow");
            var lead = view.Root.Q<Label>(className: "paseo-welcome__subtitle");
            Assert.AreEqual(PaseoWelcomeView.Lead, lead.text, "the recorder rewrites this label: it must exist");
            Assert.IsNull(view.Root.Q(className: "paseo-step__text"), "no list of steps: one message at a time");
            Assert.IsNotNull(view.Root.Q("bienvenida-principal"), "Campus Offline adds its controls here");
            Assert.IsNotNull(view.Root.Q("ucn-logo"));
            Assert.AreEqual(PaseoWelcomeView.UniversityName, view.Root.Q<Label>("ucn-nombre").text);
        }

        [Test]
        public void TheWelcomeAnchorIsLargeAndSwingsOnItsChain()
        {
            var view = new PaseoWelcomeView();
            Assert.AreSame(view.Anchor, view.Root.Q<PaseoHangingAnchor>("ancla"));
            Assert.GreaterOrEqual(view.Anchor.AnchorWidth, 180f, "bigger than in the design round");
            Assert.AreEqual(PickingMode.Ignore, view.Anchor.pickingMode, "it never takes a tap from «Comenzar»");
            view.Step(0.5f);
            view.Step(0.5f);
        }

        [Test]
        public void TheWelcomeHidesAndComesBackWithItsNote()
        {
            var view = new PaseoWelcomeView();
            view.ShowMessage("Sin la cámara la app no puede funcionar.");
            view.Hide();
            Assert.IsFalse(view.Visible);
            view.Show();
            Assert.IsTrue(view.Visible);
            Assert.AreEqual(PaseoWelcomeView.DefaultNote, view.Root.Q<Label>("bienvenida-nota").text);
        }

        [Test]
        public void ThePillShowsTheStatusAndItsTone()
        {
            var view = new PaseoCameraView(false);
            view.SetStatus("Teología: ubicado", PaseoStatusLevel.Ok);
            Assert.AreEqual("Teología: ubicado", view.Root.Q<Label>("estado-texto").text);
            Assert.IsTrue(view.Root.Q("estado").ClassListContains("paseo-pill--ok"));
            view.SetStatus("Error: algo", PaseoStatusLevel.Error);
            Assert.IsFalse(view.Root.Q("estado").ClassListContains("paseo-pill--ok"));
            Assert.IsTrue(view.Root.Q("estado").ClassListContains("paseo-pill--error"));
        }

        [Test]
        public void NoCardMeansTheBottomPanelIsHidden()
        {
            var view = new PaseoCameraView(true);
            view.SetCard(PaseoCard.None);
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("panel")));
            Assert.IsTrue(view.Gauge.Interactive, "the eras can be chosen without a building");
            Assert.AreEqual(PaseoFinderState.Hidden, view.Finder);
        }

        [Test]
        public void TheCardIsTheOnlyBarAtTheBottomAndTheYearsLiveInTheWater()
        {
            var view = new PaseoCameraView(false);
            var panel = view.Root.Q("panel");
            Assert.IsNotNull(panel.Q("tarjeta"));
            Assert.IsNull(view.Root.Q("epocas"), "no row of year buttons any more");
            Assert.AreSame(panel.parent, view.Root.Q(className: "paseo-bottom"), "the only floating piece at the bottom");
            var gauge = view.Root.Q("fondeo");
            Assert.AreSame(view.Gauge.Root, gauge);
            Assert.AreEqual(PaseoEpochs.Count, gauge.Query<Label>(className: PaseoAnchorGauge.MarkClass).ToList().Count);
            foreach (var era in PaseoEpochs.All)
                Assert.AreEqual(PaseoEpochs.Label(era), gauge.Q<Label>($"fondeo-{PaseoEpochs.Key(era)}").text);
        }

        [Test]
        public void AConfirmedBuildingShowsItsNameMarkAndNoSubtitle()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Building("Teología"));
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("panel")));
            Assert.AreEqual("Teología", view.Root.Q<Label>("tarjeta-titulo").text);
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("tarjeta-texto")), "«Toca un año…» is gone");
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("tarjeta-marca")));
            Assert.IsTrue(view.Root.Q("panel").ClassListContains(PaseoCameraView.LocatedPanelClass));
            Assert.IsNull(view.Root.Q("tarjeta-chip"));
        }

        [Test]
        public void AnUnconfirmedBuildingSaysSoOnItsMarkAndAsksToHoldStill()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Building("Teología", confirmed: false));
            var mark = view.Root.Q("tarjeta-marca");
            Assert.IsTrue(mark.ClassListContains(PaseoCameraView.PendingMarkClass));
            Assert.AreEqual("Reconociendo el edificio. Mantén quieto el teléfono un momento.", view.Root.Q<Label>("tarjeta-texto").text);
            Assert.IsTrue(view.Root.Q("panel").ClassListContains(PaseoCameraView.ConfirmingPanelClass));
            view.SetCard(PaseoCard.Building("Teología", confirmed: true));
            Assert.IsFalse(mark.ClassListContains(PaseoCameraView.PendingMarkClass));
            Assert.IsFalse(view.Root.Q("panel").ClassListContains(PaseoCameraView.ConfirmingPanelClass));
        }

        [Test]
        public void TheViewfinderColourFollowsTheState()
        {
            var view = new PaseoCameraView(false);
            var finder = view.Root.Q("visor");
            Assert.AreEqual(4, finder.childCount);
            Assert.AreEqual(PickingMode.Ignore, finder.pickingMode);
            foreach (var corner in finder.Children())
                Assert.AreEqual(PickingMode.Ignore, corner.pickingMode);
            Assert.IsTrue(PaseoUiKit.IsHidden(finder), "no card: hidden");

            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            Assert.AreEqual(PaseoFinderState.Searching, view.Finder);
            Assert.IsFalse(PaseoUiKit.IsHidden(finder));
            Assert.IsTrue(finder.ClassListContains(PaseoFinder.SearchingClass));

            view.SetCard(PaseoCard.Building("X1", confirmed: false));
            Assert.AreEqual(PaseoFinderState.Confirming, view.Finder);
            Assert.IsTrue(finder.ClassListContains(PaseoFinder.ConfirmingClass));
            Assert.IsFalse(finder.ClassListContains(PaseoFinder.SearchingClass));

            view.SetCard(PaseoCard.Building("X1", confirmed: true));
            Assert.AreEqual(PaseoFinderState.Located, view.Finder);
            Assert.IsTrue(finder.ClassListContains(PaseoFinder.LocatedClass));
            Assert.IsFalse(finder.ClassListContains(PaseoFinder.ConfirmingClass));

            view.SetCard(PaseoCard.None);
            Assert.IsTrue(PaseoUiKit.IsHidden(finder));
            Assert.AreEqual("", PaseoFinder.ClassFor(PaseoFinderState.Hidden));
        }

        [Test]
        public void TheErasWorkWithoutABuildingAndTheYearOnTopWaitsForOne()
        {
            var view = new PaseoCameraView(false);
            var heading = view.Root.Q("encabezado");
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Gauge.Root));
            Assert.IsTrue(view.Gauge.Interactive, "nothing located yet, the drawer works");
            Assert.IsTrue(PaseoUiKit.IsHidden(heading));
            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            Assert.IsTrue(view.Gauge.Interactive, "searching");
            Assert.IsTrue(PaseoUiKit.IsHidden(heading));
            view.SetCard(PaseoCard.Building("X1", confirmed: true));
            Assert.IsFalse(PaseoUiKit.IsHidden(heading), "the year shows on top");
            view.Gauge.Step(0.9f);
            Assert.IsTrue(view.Gauge.Tab.ClassListContains(PaseoAnchorGauge.InviteClass), "the tab nudges out for the found building");
            view.SetCard(PaseoCard.None);
            Assert.IsTrue(PaseoUiKit.IsHidden(heading));
        }

        [Test]
        public void TheCameraCoversTheScreenAndOnlyItsContentKeepsToTheSafeArea()
        {
            var view = new PaseoCameraView(false);
            var content = view.Root.Q("camara-contenido");
            Assert.AreSame(view.Root, view.Root.Q("sombra").parent, "the shade reaches the edges");
            Assert.AreSame(view.Root, view.Gauge.Root.parent, "so does the drawer");
            foreach (string name in new[] { "visor", "encabezado", "estado", "ayuda", "panel" })
                Assert.IsTrue(content.Contains(view.Root.Q(name)), name);
            Assert.IsFalse(view.Root.ClassListContains(PaseoCameraView.DrawerOpenClass));
            view.Gauge.Open();
            Assert.IsTrue(view.Root.ClassListContains(PaseoCameraView.DrawerOpenClass), "the bottom bar steps aside");
            view.Gauge.Close();
            Assert.IsFalse(view.Root.ClassListContains(PaseoCameraView.DrawerOpenClass));
            view.SetSafeInsets(10f, 40f, 12f, 30f);
            Assert.AreEqual(10f, content.style.left.value.value);
            Assert.AreEqual(40f, content.style.top.value.value);
            Assert.AreEqual(12f, content.style.right.value.value);
            Assert.AreEqual(30f, content.style.bottom.value.value);
        }

        [Test]
        public void TheVisitorViewHidesTheSearchDetailsTheTeamViewShowsThem()
        {
            var view = new PaseoCameraView(true, false);
            Assert.IsFalse(view.TeamView);
            var activity = view.Root.Q("actividad");
            view.SetActivity(new PaseoActivityLine("Buscando Teología · 6 imágenes sin coincidencia", PaseoActivityTone.Searching));
            Assert.IsTrue(PaseoUiKit.IsHidden(activity), "the visitor never sees the search");
            view.SetStatus("Acércate a un edificio", PaseoStatusLevel.Waiting);
            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("estado")), "one message at a time");
            view.SetTeamView(true);
            Assert.IsTrue(view.TeamView);
            Assert.IsFalse(PaseoUiKit.IsHidden(activity));
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("estado")));
            Assert.IsTrue(view.Root.ClassListContains(PaseoCameraView.TeamClass));
            var visitor = new PaseoCameraView(false);
            visitor.SetTeamView(true);
            Assert.IsFalse(visitor.TeamView, "no team view without team tools");
        }

        [Test]
        public void TheAnchorCanBeTurnedOffForTheRecorder()
        {
            var view = new PaseoCameraView(true);
            view.SetErasAvailable(false);
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Gauge.Root));
            Assert.IsFalse(view.Gauge.Interactive);
            view.SetErasAvailable(true);
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Gauge.Root));
            Assert.IsTrue(view.Gauge.Interactive);
        }

        [Test]
        public void LettingTheAnchorGoAsksForTheNearestEraAndTheYearCountsOnTop()
        {
            var view = new PaseoCameraView(false);
            view.SetEpoch(PaseoEpoch.Actualidad);
            view.SetCard(PaseoCard.Building("Teología"));
            var asked = new List<PaseoEpoch>();
            view.EpochRequested += asked.Add;
            view.Gauge.Hold(PaseoFondeo.DepthOfYear(1963));
            view.Gauge.Step(0.016f);
            Assert.AreEqual("1963", view.Root.Q<Label>("epoca-anio").text, "the counter while it moves");
            view.Gauge.Hold(0f, held: false);
            CollectionAssert.AreEqual(new[] { PaseoEpoch.Y1950 }, asked, "1963 is nearer 1950 than 1980");
            Assert.AreEqual(PaseoFondeo.Depth(PaseoEpoch.Y1950), view.Gauge.TargetDepth, 1e-4f);
        }

        [Test]
        public void TappingAYearInTheWaterAsksForThatEra()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Building("Teología"));
            var asked = new List<PaseoEpoch>();
            view.EpochRequested += asked.Add;
            view.Gauge.PressMark(PaseoEpoch.Y1980);
            CollectionAssert.AreEqual(new[] { PaseoEpoch.Y1980 }, asked);
            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            view.Gauge.PressMark(PaseoEpoch.Y2000);
            CollectionAssert.AreEqual(new[] { PaseoEpoch.Y1980, PaseoEpoch.Y2000 }, asked, "also while searching");
        }

        [Test]
        public void ThePastEraChipStaysUntilTodayIsOnAgain()
        {
            var view = new PaseoCameraView(false);
            var chip = view.Root.Q<Label>("epoca-aviso");
            Assert.AreEqual("Recreación ilustrativa", chip.text);
            Assert.IsTrue(PaseoUiKit.IsHidden(chip), "hidden before any era is set");
            foreach (var era in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980, PaseoEpoch.Y2000 })
            {
                view.SetEpoch(era);
                Assert.IsFalse(PaseoUiKit.IsHidden(chip), PaseoEpochs.Key(era));
            }
            view.SetEpoch(PaseoEpoch.Actualidad);
            Assert.IsTrue(PaseoUiKit.IsHidden(chip));
            Assert.AreEqual(PickingMode.Ignore, chip.pickingMode);
        }

        [Test]
        public void TheYearOnShowMarksOneYearInTheWaterAndTheBigYearHasNoFootnote()
        {
            var view = new PaseoCameraView(false);
            view.SetEpoch(PaseoEpoch.Y1980);
            Assert.IsTrue(view.Root.Q<Label>("fondeo-1980").ClassListContains(PaseoAnchorGauge.MarkOnClass));
            Assert.IsFalse(view.Root.Q<Label>("fondeo-1950").ClassListContains(PaseoAnchorGauge.MarkOnClass));
            Assert.AreEqual("Hoy", view.Root.Q<Label>("fondeo-actualidad").text);
            Assert.AreEqual("1980", view.Root.Q<Label>("epoca-anio").text);
            view.FlashEpoch(PaseoEpoch.Y1950);
            Assert.AreEqual("1950", view.Root.Q("epoca-anuncio").Q<Label>().text);
            Assert.IsNull(view.Root.Q("epoca-nota"));
            Assert.AreEqual(1, view.Root.Q("epoca-anuncio").childCount);
        }

        [Test]
        public void TheHelpButtonHasTheQuestionMarkInACircleAndTheWord()
        {
            var view = new PaseoCameraView(false);
            var help = view.Root.Q<Button>("ayuda");
            Assert.AreEqual("Ayuda", help.Q<Label>(className: "paseo-help__text").text);
            Assert.AreEqual("?", help.Q<Label>(className: "paseo-help__mark").text);
            Assert.IsNotNull(help.Q(className: "paseo-help__circle"));
        }

        [Test]
        public void TheCardButtonShowsOnlyForAConfirmedBuildingWithInfo()
        {
            var view = new PaseoCameraView(false);
            var button = view.Root.Q<Button>("conocer");
            Assert.AreEqual("Historia ›", button.text);
            Assert.IsTrue(PaseoUiKit.IsHidden(button), "no card yet");
            view.SetCard(PaseoCard.Building("X1", hasInfo: false));
            Assert.IsTrue(PaseoUiKit.IsHidden(button));
            view.SetCard(PaseoCard.Building("X1", hasInfo: true, confirmed: false));
            Assert.IsTrue(PaseoUiKit.IsHidden(button), "no info button while confirming");
            view.SetCard(PaseoCard.Building("X1", hasInfo: true));
            Assert.IsFalse(PaseoUiKit.IsHidden(button));
            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, PaseoCard.HintSubtitle));
            Assert.IsTrue(PaseoUiKit.IsHidden(button));
            int asked = 0;
            view.InfoRequested += () => asked++;
            view.PressInfo();
            Assert.AreEqual(1, asked);
        }

        [Test]
        public void TheStatusPillGivesWayToTheCardExceptForErrors()
        {
            var view = new PaseoCameraView(false);
            var pill = view.Root.Q("estado");
            view.SetStatus("Buscando", PaseoStatusLevel.Waiting);
            Assert.IsFalse(PaseoUiKit.IsHidden(pill), "no card: the pill shows");
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsTrue(PaseoUiKit.IsHidden(pill), "panel visible: the pill hides");
            view.SetStatus("X1: ubicado", PaseoStatusLevel.Ok);
            Assert.IsTrue(PaseoUiKit.IsHidden(pill));
            view.SetStatus("Error: algo", PaseoStatusLevel.Error);
            Assert.IsFalse(PaseoUiKit.IsHidden(pill), "errors always show");
            view.SetStatus("Buscando", PaseoStatusLevel.Waiting);
            Assert.IsTrue(PaseoUiKit.IsHidden(pill));
            view.SetCard(PaseoCard.None);
            Assert.IsFalse(PaseoUiKit.IsHidden(pill), "card gone: the pill is back");
        }

        [Test]
        public void TheTeamAlwaysSeesTheStatusPill()
        {
            var view = new PaseoCameraView(true);
            view.SetStatus("Buscando", PaseoStatusLevel.Waiting);
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("estado")));
        }

        [Test]
        public void TheInfoSheetShowsItsDataAndHidesWhatIsMissing()
        {
            var view = new PaseoBuildingInfoView();
            Assert.IsFalse(view.IsOpen);
            var texture = new Texture2D(2, 2);
            try
            {
                view.Show("Teología", "1958", "Facultad de Teología.", texture);
                Assert.IsTrue(view.IsOpen);
                Assert.AreEqual("Teología", view.Root.Q<Label>("ficha-titulo").text);
                Assert.AreEqual("Construido en 1958", view.Root.Q<Label>("ficha-construido").text);
                Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("ficha-construido")));
                Assert.AreEqual("Facultad de Teología.", view.Root.Q<Label>("ficha-texto").text);
                Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("ficha-foto")));
                Assert.AreSame(texture, view.Root.Q("ficha-foto").style.backgroundImage.value.texture);

                view.Show("X1", "  ", "Laboratorios.", null);
                Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("ficha-construido")));
                Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("ficha-foto")));
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }

        [Test]
        public void TheInfoSheetClosesWithItsButton()
        {
            var view = new PaseoBuildingInfoView();
            view.Show("X1", "", "Laboratorios.", null);
            Assert.AreEqual("Volver a la cámara", view.Root.Q<Button>("ficha-volver").text);
            int asked = 0;
            view.CloseRequested += () => asked++;
            view.PressClose();
            Assert.AreEqual(1, asked);
            view.Hide();
            Assert.IsFalse(view.IsOpen);
        }

        [Test]
        public void TheActivityLineShowsWhatTheSearchIsDoing()
        {
            var view = new PaseoCameraView(true);
            var line = view.Root.Q("actividad");
            view.SetActivity(new PaseoActivityLine("Buscando Teología · 3 imágenes sin coincidencia", PaseoActivityTone.Searching));
            Assert.IsFalse(PaseoUiKit.IsHidden(line));
            Assert.AreEqual("Buscando Teología · 3 imágenes sin coincidencia", view.Root.Q<Label>("actividad-texto").text);
            view.SetActivity(new PaseoActivityLine("Coincidencia con Teología", PaseoActivityTone.Match));
            Assert.IsTrue(line.ClassListContains("paseo-activity--match"));
            Assert.IsTrue(line.ClassListContains(PaseoCameraView.PopClass), "a new match pops");
            view.SetActivity(new PaseoActivityLine("Coincidencia con Teología descartada: imagen inclinada 7°", PaseoActivityTone.Discarded));
            Assert.IsFalse(line.ClassListContains("paseo-activity--match"));
            Assert.IsTrue(line.ClassListContains("paseo-activity--discarded"));
            view.SetActivity(PaseoActivityLine.None);
            Assert.IsTrue(PaseoUiKit.IsHidden(line));
        }

        [Test]
        public void AHintHasNoMarkAndAnEmptyDescriptionIsHidden()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Hint(PaseoCard.HintTitle, ""));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("tarjeta-marca")));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("tarjeta-texto")));
        }

        [Test]
        public void ANewCardSlidesInButTheSameCardDoesNotReplay()
        {
            var view = new PaseoCameraView(false);
            var card = view.Root.Q("panel");
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsTrue(card.ClassListContains(PaseoCameraView.EnteringClass));
            card.RemoveFromClassList(PaseoCameraView.EnteringClass); // what the scheduled step does on device
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsFalse(card.ClassListContains(PaseoCameraView.EnteringClass));
            view.SetCard(PaseoCard.Building("EIC"));
            Assert.IsTrue(card.ClassListContains(PaseoCameraView.EnteringClass));
        }

        [Test]
        public void HelpRaisesItsEvent()
        {
            var view = new PaseoCameraView(true);
            bool asked = false;
            view.HelpRequested += () => asked = true;
            view.PressHelp();
            Assert.IsTrue(asked);
        }

        [Test]
        public void TheHelpSheetStartsClosedWithThreeStepsATipAndAButton()
        {
            var view = new PaseoHelpView();
            Assert.IsFalse(view.IsOpen);
            Assert.AreEqual("Cómo usar AncoRA", view.Root.Q<Label>("ayuda-titulo").text);
            var steps = view.Root.Query<Label>(className: "paseo-helpstep__text").ToList();
            Assert.AreEqual(3, steps.Count);
            Assert.AreEqual("Apunta la cámara a un edificio del paseo.", steps[0].text);
            Assert.AreEqual("Espera a que aparezca su nombre y las esquinas se pongan amarillas.", steps[1].text);
            Assert.AreEqual("Baja el ancla de la derecha para ver cómo era.", steps[2].text);
            var numbers = view.Root.Query<Label>(className: "paseo-helpstep__number").ToList();
            Assert.AreEqual(3, numbers.Count);
            Assert.AreEqual("1", numbers[0].text);
            Assert.AreEqual("3", numbers[2].text);
            Assert.AreEqual("Consejo.", view.Root.Q<Label>(className: "paseo-helptip__lead").text);
            StringAssert.Contains("15–50 m", view.Root.Q<Label>(className: "paseo-helptip__text").text);
            Assert.AreEqual("Entendido", view.Root.Q<Button>("ayuda-entendido").text);
        }

        [Test]
        public void TheHelpSheetOpensAndClosesWithItsButton()
        {
            var view = new PaseoHelpView();
            int closed = 0;
            view.CloseRequested += () => closed++;
            view.Show();
            Assert.IsTrue(view.IsOpen);
            view.PressClose();
            Assert.IsFalse(view.IsOpen);
            Assert.AreEqual(1, closed);
            view.Show();
            Assert.IsTrue(view.IsOpen);
            view.Hide();
            Assert.IsFalse(view.IsOpen);
        }

        [Test]
        public void TheHelpSheetKeepsItsCardInsideTheSafeArea()
        {
            var view = new PaseoHelpView();
            view.SetSafeInsets(4f, 20f, 6f, 28f);
            Assert.AreEqual(4f, view.Root.style.paddingLeft.value.value, 1e-3f);
            Assert.AreEqual(28f, view.Root.style.paddingBottom.value.value, 1e-3f);
        }

        [Test]
        public void TheRootGetsTheLandscapeClassOnlyWhenWiderThanTall()
        {
            var root = new VisualElement();
            Assert.IsTrue(PaseoOrientation.Apply(root, 844f, 390f));
            Assert.IsTrue(root.ClassListContains(PaseoOrientation.LandscapeClass));
            Assert.AreEqual("paseo--landscape", PaseoOrientation.LandscapeClass);
            Assert.IsFalse(PaseoOrientation.Apply(root, 390f, 844f));
            Assert.IsFalse(root.ClassListContains(PaseoOrientation.LandscapeClass));
            Assert.IsFalse(PaseoOrientation.Apply(root, 500f, 500f), "a square panel is portrait");
            PaseoOrientation.Apply(root, 844f, 390f);
            Assert.IsTrue(PaseoOrientation.Apply(root, 0f, 0f), "an unlaid panel changes nothing");
            Assert.IsTrue(root.ClassListContains(PaseoOrientation.LandscapeClass));
            Assert.IsFalse(PaseoOrientation.Apply(null, 844f, 390f));
        }

        [Test]
        public void TheGlyphsHaveTheirStrokes()
        {
            Assert.AreEqual(5, PaseoGlyph.StrokeCount(PaseoGlyphKind.Viewfinder));
            Assert.AreEqual(2, PaseoGlyph.StrokeCount(PaseoGlyphKind.Clock));
        }

        [Test]
        public void TheBrandPicturesImportWithoutMipmapsOrCompression()
        {
            Assert.IsTrue(AncorRA.Editor.PaseoMarcaImport.Applies("Assets/AncoRA/Paseo/_Ui/Marca/ucn-app.png"));
            Assert.IsFalse(AncorRA.Editor.PaseoMarcaImport.Applies("Assets/AncoRA/Paseo/_Ui/Marca/LEEME.md"));
            Assert.IsFalse(AncorRA.Editor.PaseoMarcaImport.Applies("Assets/AncoRA/Paseo/_Icono/icono.png"));
            foreach (string name in new[] { "topo-vertical", "topo-horizontal", "ucn-app" })
            {
                var importer = UnityEditor.AssetImporter.GetAtPath($"Assets/AncoRA/Paseo/_Ui/Marca/{name}.png") as UnityEditor.TextureImporter;
                Assert.IsNotNull(importer, name);
                Assert.IsFalse(importer.mipmapEnabled, name);
                Assert.AreEqual(UnityEditor.TextureImporterNPOTScale.None, importer.npotScale, name);
                Assert.IsTrue(importer.alphaIsTransparency, name);
                Assert.AreEqual(UnityEditor.TextureImporterCompression.Uncompressed, importer.textureCompression, name);
            }
        }

        [Test]
        public void NamePillsFollowTheirBoxesAndHideWithoutAPosition()
        {
            var view = new PaseoLabelsView();
            bool created = view.Set(new List<PaseoLabelItem>
            {
                new("Teología", new Vector2(120f, 300f)),
                new("X1", null)
            });
            Assert.IsTrue(created);
            Assert.AreEqual(2, view.Pills.Count);
            Assert.AreEqual("Teología", view.Pills[0].text);
            Assert.AreEqual(120f, view.Pills[0].style.left.value.value, 1e-3f);
            Assert.AreEqual(300f, view.Pills[0].style.top.value.value, 1e-3f);
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Pills[0]));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Pills[1]));

            Assert.IsFalse(view.Set(new List<PaseoLabelItem> { new("Teología", new Vector2(1f, 2f)) }));
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Pills[1]), "a pill without an item hides");
        }
    }
}
