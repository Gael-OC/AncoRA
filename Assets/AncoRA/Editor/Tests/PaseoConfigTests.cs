using System;
using AncorRA.AR;
using NUnit.Framework;

namespace AncorRA.Tests
{
    public class PaseoConfigTests
    {
        const string Full = @"{
  ""nombre"": ""Ciencias Básicas"",
  ""descripcion"": ""Edificio de ciencias básicas."",
  ""gps"": { ""latitud"": -29.963828, ""longitud"": -71.349024 },
  ""tamano"": [30, 10, 15],
  ""solido"": true,
  ""modelo"": ""academico"",
  ""campus"": { ""posicion"": [22.51, 3.1, 17.52], ""giro"": 216.11, ""nube"": ""Campus.ply"" }
}";

        [Test]
        public void Parse_ReadsAllFields()
        {
            var c = PaseoConfig.Parse(Full);
            Assert.AreEqual("Ciencias Básicas", c.nombre);
            CollectionAssert.AreEqual(new[] { 30f, 10f, 15f }, c.tamano);
            Assert.IsTrue(c.solido);
            Assert.IsTrue(PaseoConfig.HasCampus(c));
            CollectionAssert.AreEqual(new[] { 22.51f, 3.1f, 17.52f }, c.campus.posicion);
            Assert.AreEqual(216.11f, c.campus.giro, 1e-4f);
        }

        [Test]
        public void Parse_HiddenBoxIsOffUnlessTheFileSaysSo()
        {
            Assert.IsFalse(PaseoConfig.Parse(Full).oculta);
            Assert.IsTrue(PaseoConfig.Parse(@"{ ""nombre"": ""EIC"", ""oculta"": true }").oculta);
        }

        [Test]
        public void Parse_EveryBuildingIsSearchedUnlessTheFileSaysNot()
        {
            Assert.IsTrue(PaseoConfig.Parse(Full).buscar);
            Assert.IsFalse(PaseoConfig.Parse(@"{ ""nombre"": ""X1"", ""buscar"": false }").buscar);
            Assert.IsFalse(PaseoConfig.Parse(PaseoConfig.Serialize(PaseoConfig.Parse(@"{ ""nombre"": ""X1"", ""buscar"": false }"))).buscar);
        }

        [Test]
        public void Serialize_KeepsAHiddenBox()
        {
            var c = PaseoConfig.Parse(@"{ ""nombre"": ""EIC"", ""oculta"": true }");
            Assert.IsTrue(PaseoConfig.Parse(PaseoConfig.Serialize(c)).oculta);
        }

        [Test]
        public void Parse_FillsDefaultsForMissingSize()
        {
            var c = PaseoConfig.Parse(@"{ ""nombre"": ""X1"" }");
            CollectionAssert.AreEqual(PaseoConfig.DefaultSize, c.tamano);
        }

        [Test]
        public void Parse_MalformedJsonThrowsFormatException()
        {
            Assert.Throws<FormatException>(() => PaseoConfig.Parse("{ nombre: "));
            Assert.Throws<FormatException>(() => PaseoConfig.Parse("   "));
        }

        [Test]
        public void SerializeThenParse_KeepsAccentsAndValues()
        {
            var c = PaseoConfig.Parse(Full);
            var again = PaseoConfig.Parse(PaseoConfig.Serialize(c));
            Assert.AreEqual("Ciencias Básicas", again.nombre);
            CollectionAssert.AreEqual(new[] { 22.51f, 3.1f, 17.52f }, again.campus.posicion);
        }

        [Test]
        public void Validate_AcceptsAGoodBuildingAndRejectsBytesFiles()
        {
            var v = PaseoConfig.Validate("CienciasBasicas", PaseoConfig.Parse(Full), new[] { "edificio.json" });
            Assert.IsTrue(v.Ok, string.Join("\n", v.Errors));
            var withBytes = PaseoConfig.Validate("CienciasBasicas", PaseoConfig.Parse(Full), new[] { "edificio.json", "legacy.bytes" });
            Assert.IsFalse(withBytes.Ok);
        }

        [Test]
        public void Validate_RequiresValidNameSizeAndCampus()
        {
            Assert.IsFalse(PaseoConfig.Validate("X1", PaseoConfig.Parse("{}"), new string[0]).Ok);
            Assert.IsFalse(PaseoConfig.Validate("X1", PaseoConfig.Parse(@"{ ""nombre"": ""X1"", ""tamano"": [1, 0, 1] }"), new string[0]).Ok);
            Assert.IsFalse(PaseoConfig.Validate("X1", PaseoConfig.Parse(@"{ ""nombre"": ""X1"", ""campus"": { ""posicion"": [1, 2] } }"), new string[0]).Ok);
        }
    }
}
