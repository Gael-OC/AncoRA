using AncorRA.AR;
using NUnit.Framework;

namespace AncorRA.Tests
{
    public class PaseoCardTests
    {
        [Test]
        public void AShownBuildingGetsItsCard()
        {
            var card = PaseoCard.Choose(sdkReady: true, tracking: true, "Teología");
            Assert.AreEqual(PaseoCardKind.Building, card.Kind);
            Assert.AreEqual("Teología", card.Title);
            Assert.AreEqual(PaseoCard.BuildingSubtitle, card.Subtitle);
        }

        [Test]
        public void ABuildingCardSaysWhetherItsPlaceIsConfirmed()
        {
            Assert.IsTrue(PaseoCard.Choose(true, true, "Teología", confirmed: true).Confirmed);
            Assert.IsFalse(PaseoCard.Choose(true, true, "Teología", confirmed: false).Confirmed);
            Assert.AreNotEqual(PaseoCard.Building("X1", confirmed: true), PaseoCard.Building("X1", confirmed: false));
        }

        [Test]
        public void ABuildingCardAlwaysInvitesToTheEraSelectorAndCarriesWhetherItHasInfo()
        {
            Assert.AreEqual("Toca un año para ver cómo era.", PaseoCard.Choose(true, true, "X1").Subtitle);
            Assert.IsFalse(PaseoCard.Choose(true, true, "X1").HasInfo);
            Assert.IsTrue(PaseoCard.Choose(true, true, "X1", hasInfo: true).HasInfo);
            Assert.AreNotEqual(PaseoCard.Building("X1", hasInfo: true), PaseoCard.Building("X1", hasInfo: false));
        }

        [Test]
        public void WhileSearchingTheCardHintsWhatToDo()
        {
            var card = PaseoCard.Choose(sdkReady: true, tracking: true, null);
            Assert.AreEqual(PaseoCardKind.Hint, card.Kind);
            Assert.AreEqual("Apunta a un edificio", card.Title);
            Assert.AreEqual("Mueve el teléfono despacio.", card.Subtitle);
            Assert.AreEqual(PaseoCard.HintTitle, card.Title);
        }

        [Test]
        public void LookingAtTheGroundTheHintAsksToRaiseThePhone()
        {
            var card = PaseoCard.Choose(sdkReady: true, tracking: true, null, lookingAtGround: true);
            Assert.AreEqual(PaseoCardKind.Hint, card.Kind);
            Assert.AreEqual(PaseoCard.LookUpTitle, card.Title);
        }

        [Test]
        public void ABuildingShownWinsOverTheGroundHint()
        {
            Assert.AreEqual(PaseoCardKind.Building, PaseoCard.Choose(true, true, "X1", lookingAtGround: true).Kind);
        }

        [Test]
        public void BeforeTheSdkIsReadyOrWithoutTrackingThereIsNoCard()
        {
            Assert.AreEqual(PaseoCardKind.None, PaseoCard.Choose(sdkReady: false, tracking: true, null).Kind);
            Assert.AreEqual(PaseoCardKind.None, PaseoCard.Choose(sdkReady: true, tracking: false, null).Kind);
        }

        [Test]
        public void CardsWithTheSameContentAreEqual()
        {
            Assert.AreEqual(PaseoCard.Building("X1"), PaseoCard.Building("X1"));
            Assert.AreNotEqual(PaseoCard.Building("X1"), PaseoCard.Building("EIC"));
            Assert.AreEqual(PaseoCard.None, default(PaseoCard));
        }
    }
}
