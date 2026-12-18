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
            Assert.AreEqual("", card.Subtitle, "a confirmed building has no text: the years sit below the card");
            Assert.IsTrue(card.Located);
        }

        [Test]
        public void ABuildingCardSaysWhetherItsPlaceIsConfirmed()
        {
            Assert.IsTrue(PaseoCard.Choose(true, true, "Teología", confirmed: true).Confirmed);
            Assert.IsFalse(PaseoCard.Choose(true, true, "Teología", confirmed: false).Confirmed);
            Assert.AreNotEqual(PaseoCard.Building("X1", confirmed: true), PaseoCard.Building("X1", confirmed: false));
        }

        [Test]
        public void AnUnconfirmedBuildingCardAsksToHoldStillAndEveryOneCarriesWhetherItHasInfo()
        {
            Assert.AreEqual("Reconociendo el edificio. Mantén quieto el teléfono un momento.",
                PaseoCard.Choose(true, true, "X1", confirmed: false).Subtitle);
            Assert.AreEqual(PaseoCard.ConfirmingSubtitle, PaseoCard.Building("X1", confirmed: false).Subtitle);
            Assert.IsFalse(PaseoCard.Building("X1", confirmed: false).Located);
            Assert.IsFalse(PaseoCard.Hint("a", "b").Located);
            Assert.IsFalse(PaseoCard.None.Located);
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
