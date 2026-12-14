using AncorRA.AR;
using NUnit.Framework;

namespace AncorRA.Tests
{
    public class PaseoConfigDescriptionTests
    {
        [Test]
        public void TheDescriptionIsRead()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"descripcion\":\"Edificio de laboratorios.\",\"mapas\":[]}");
            Assert.AreEqual("Edificio de laboratorios.", config.descripcion);
        }

        [Test]
        public void AMissingDescriptionIsEmptyAndWarned()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"mapas\":[]}");
            Assert.AreEqual("", config.descripcion);
            var validation = PaseoConfig.Validate("X1", config, new string[0], true);
            Assert.IsTrue(validation.Ok);
            Assert.IsTrue(validation.Warnings.Exists(w => w.Contains("descripcion")));
        }

        [Test]
        public void ADescriptionIsNotWarned()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"descripcion\":\"Algo.\",\"mapas\":[]}");
            Assert.IsFalse(PaseoConfig.Validate("X1", config, new string[0], true).Warnings.Exists(w => w.Contains("descripcion")));
        }

        [Test]
        public void ApplyingAFieldAdjustmentKeepsTheDescription()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"descripcion\":\"Algo.\",\"mapas\":[]}");
            Assert.AreEqual("Algo.", PaseoConfig.Parse(PaseoConfig.Serialize(config)).descripcion);
        }

        [Test]
        public void BuiltYearAndPhotoRoundTrip()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"descripcion\":\"Algo.\",\"construido\":\"1958\",\"foto\":\"foto.jpg\",\"mapas\":[]}");
            Assert.AreEqual("1958", config.construido);
            Assert.AreEqual("foto.jpg", config.foto);
            var again = PaseoConfig.Parse(PaseoConfig.Serialize(config));
            Assert.AreEqual("1958", again.construido);
            Assert.AreEqual("foto.jpg", again.foto);
        }

        [Test]
        public void AbsentInfoFieldsStayAbsentWhenRewritten()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"mapas\":[]}");
            Assert.AreEqual("", config.construido);
            Assert.AreEqual("", config.foto);
            string json = PaseoConfig.Serialize(config);
            StringAssert.DoesNotContain("construido", json);
            StringAssert.DoesNotContain("foto", json);
        }

        [Test]
        public void AMissingPhotoFileIsWarned()
        {
            var config = PaseoConfig.Parse("{\"nombre\":\"X1\",\"foto\":\"foto.jpg\",\"mapas\":[]}");
            Assert.IsTrue(PaseoConfig.Validate("X1", config, new string[0], true).Warnings.Exists(w => w.Contains("foto")));
            Assert.IsFalse(PaseoConfig.Validate("X1", config, new[] { "foto.jpg" }, true).Warnings.Exists(w => w.Contains("foto")));
        }

        [Test]
        public void MapContentHasInfoOnlyWithADescription()
        {
            var host = new UnityEngine.GameObject("Contenido");
            try
            {
                var content = host.AddComponent<PaseoMapContent>();
                Assert.IsFalse(content.HasInfo);
                content.Configure(new[] { 1 }, 1, "x1", "X1", "  ", null);
                Assert.IsFalse(content.HasInfo);
                content.Configure(new[] { 1 }, 1, "x1", "X1", "Laboratorios.", null);
                Assert.IsTrue(content.HasInfo);
                content.SetInfo("1958", null);
                Assert.AreEqual("1958", content.BuiltYear);
                Assert.IsNull(content.Photo);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
            }
        }
    }
}
