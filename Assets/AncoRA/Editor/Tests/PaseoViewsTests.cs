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
                foreach (string name in new[] { "logo", "comenzar", "ayuda", "estado", "tarjeta" })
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
            Assert.AreEqual("La app pedirá usar la cámara y la ubicación.", PaseoWelcomeView.DefaultNote);
            Assert.AreEqual("Comenzar", view.Root.Q<Button>("comenzar").text);
            Assert.AreEqual(PaseoWelcomeView.DefaultNote, view.Root.Q<Label>("bienvenida-nota").text);
            bool started = false;
            view.Started += () => started = true;
            view.PressStart();
            Assert.IsTrue(started);
        }

        [Test]
        public void TheWelcomeDrawsTheLogoBeforeTheTitle()
        {
            var view = new PaseoWelcomeView();
            var logo = view.Root.Q<PaseoLogo>("logo");
            Assert.IsNotNull(logo);
            var title = view.Root.Q<Label>(className: "paseo-welcome__title");
            Assert.IsNotNull(title);
            Assert.Less(view.Root.IndexOf(logo), view.Root.IndexOf(title));
            Assert.AreEqual(PickingMode.Ignore, logo.pickingMode);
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
        public void TheWelcomeHasExactlyTwoSteps()
        {
            var view = new PaseoWelcomeView();
            var steps = view.Root.Query<Label>(className: "paseo-step__text").ToList();
            Assert.AreEqual(2, steps.Count);
            Assert.AreEqual("Apunta la cámara a un edificio.", steps[0].text);
            Assert.AreEqual("Mira cómo era antes.", steps[1].text);
            Assert.AreEqual(2, view.Root.Query<Label>(className: "paseo-step__badge").ToList().Count);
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
        public void NoCardMeansTheCardIsHidden()
        {
            var view = new PaseoCameraView(true);
            view.SetCard(PaseoCard.None);
            Assert.IsTrue(PaseoUiKit.IsHidden(view.Root.Q("tarjeta")));
        }

        [Test]
        public void ABuildingCardShowsNameMarkAndTheEraInvitation()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Building("Teología"));
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("tarjeta")));
            Assert.AreEqual("Teología", view.Root.Q<Label>("tarjeta-titulo").text);
            Assert.AreEqual("Toca un año para ver cómo era.", view.Root.Q<Label>("tarjeta-texto").text);
            Assert.IsFalse(PaseoUiKit.IsHidden(view.Root.Q("tarjeta-marca")));
            Assert.IsNull(view.Root.Q("tarjeta-chip"));
        }

        [Test]
        public void AnUnconfirmedBuildingSaysSoOnItsMark()
        {
            var view = new PaseoCameraView(false);
            view.SetCard(PaseoCard.Building("Teología", confirmed: false));
            var mark = view.Root.Q("tarjeta-marca");
            Assert.IsTrue(mark.ClassListContains(PaseoCameraView.PendingMarkClass));
            view.SetCard(PaseoCard.Building("Teología", confirmed: true));
            Assert.IsFalse(mark.ClassListContains(PaseoCameraView.PendingMarkClass));
        }

        [Test]
        public void TheCardButtonShowsOnlyForABuildingWithInfo()
        {
            var view = new PaseoCameraView(false);
            var button = view.Root.Q<Button>("conocer");
            Assert.AreEqual("Conocer el edificio ›", button.text);
            Assert.IsTrue(button.ClassListContains("paseo-button--outline"));
            Assert.IsTrue(PaseoUiKit.IsHidden(button), "no card yet");
            view.SetCard(PaseoCard.Building("X1", hasInfo: false));
            Assert.IsTrue(PaseoUiKit.IsHidden(button));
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
        public void TheParkButtonExistsOnlyWithTeamTools()
        {
            var normal = new PaseoCameraView(false);
            Assert.IsNull(normal.Root.Q("parque"));
            Assert.DoesNotThrow(() => normal.SetPark(false));
            Assert.DoesNotThrow(normal.PressPark);
            Assert.IsNotNull(new PaseoCameraView(true).Root.Q<Button>("parque"));
        }

        [Test]
        public void TheStatusPillGivesWayToTheCardExceptForErrors()
        {
            var view = new PaseoCameraView(false);
            var pill = view.Root.Q("estado");
            view.SetStatus("Buscando", PaseoStatusLevel.Waiting);
            Assert.IsFalse(PaseoUiKit.IsHidden(pill), "no card: the pill shows");
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsTrue(PaseoUiKit.IsHidden(pill), "card visible: the pill hides");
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
            var card = view.Root.Q("tarjeta");
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsTrue(card.ClassListContains(PaseoCameraView.EnteringClass));
            card.RemoveFromClassList(PaseoCameraView.EnteringClass); // what the scheduled step does on device
            view.SetCard(PaseoCard.Building("X1"));
            Assert.IsFalse(card.ClassListContains(PaseoCameraView.EnteringClass));
            view.SetCard(PaseoCard.Building("EIC"));
            Assert.IsTrue(card.ClassListContains(PaseoCameraView.EnteringClass));
        }

        [Test]
        public void HelpBringsTheWelcomeBack()
        {
            var view = new PaseoCameraView(true);
            bool asked = false;
            view.HelpRequested += () => asked = true;
            view.PressHelp();
            Assert.IsTrue(asked);
        }

        [Test]
        public void TheParkButtonRaisesItsEvent()
        {
            var view = new PaseoCameraView(true);
            int toggled = 0;
            view.ParkToggled += () => toggled++;
            view.PressPark();
            Assert.AreEqual(1, toggled);
            Assert.AreEqual("Parque", view.Root.Q<Button>("parque").text);
        }

        [Test]
        public void TheParkButtonGreysOutWhenTheParkIsOff()
        {
            var view = new PaseoCameraView(true);
            var button = view.Root.Q<Button>("parque");
            Assert.IsTrue(button.ClassListContains("paseo-park"));
            Assert.IsFalse(button.ClassListContains(PaseoCameraView.ParkOffClass), "on by default");
            view.SetPark(false);
            Assert.IsTrue(button.ClassListContains(PaseoCameraView.ParkOffClass));
            view.SetPark(true);
            Assert.IsFalse(button.ClassListContains(PaseoCameraView.ParkOffClass));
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
