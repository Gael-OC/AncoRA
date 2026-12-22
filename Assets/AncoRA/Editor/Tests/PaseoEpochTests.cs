using System.Linq;
using AncorRA.AR;
using AncorRA.Editor;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace AncorRA.Tests
{
    public class PaseoEpochTests
    {
        [Test]
        public void MissingBuildingIdIsRejected()
        {
            Assert.Throws<System.ArgumentException>(() => PaseoBuildingModelBuilder.CreateEpochMesh(PaseoEpoch.Y1950));
            Assert.Throws<System.ArgumentException>(() => PaseoBuildingModelBuilder.CreateEpochMesh(PaseoEpoch.Y1980));
            Assert.Throws<System.ArgumentException>(() => PaseoBuildingModelBuilder.CreateEpochMesh(PaseoEpoch.Y2000));
            Assert.Throws<System.ArgumentException>(() => PaseoBuildingModelBuilder.CreateEpochMesh(PaseoEpoch.Actualidad));
        }

        [Test]
        public void ChangeTakesTheOldModelDownThenBuildsTheNewOne()
        {
            var start = PaseoEpochs.Evaluate(0f, hasOutgoing: true);
            Assert.AreEqual(1f, start.OutReveal, 1e-5f);
            Assert.AreEqual(0f, start.InReveal, 1e-5f);
            Assert.AreEqual(0f, start.FilterBlend, 1e-5f);
            var gap = PaseoEpochs.Evaluate(PaseoEpochs.OutSeconds + PaseoEpochs.GapSeconds * 0.5f, hasOutgoing: true);
            Assert.AreEqual(0f, gap.OutReveal, 1e-5f, "the old model is gone before the new one starts");
            Assert.AreEqual(0f, gap.InReveal, 1e-5f);
            Assert.IsFalse(gap.Done);
            var end = PaseoEpochs.Evaluate(PaseoEpochs.TotalSeconds, hasOutgoing: true);
            Assert.AreEqual(1f, end.InReveal, 1e-5f);
            Assert.AreEqual(1f, end.FilterBlend, 1e-5f);
            Assert.IsTrue(end.Done);
            // From «Actualidad» there is nothing to take down: the new model rises at once.
            var fromToday = PaseoEpochs.Evaluate(PaseoEpochs.InSeconds * 0.5f, hasOutgoing: false);
            Assert.Greater(fromToday.InReveal, 0.4f);
            Assert.IsTrue(PaseoEpochs.Evaluate(PaseoEpochs.InSeconds, hasOutgoing: false).Done);
            float previous = -1f;
            for (float t = 0f; t <= PaseoEpochs.TotalSeconds; t += 0.05f)
            {
                float blend = PaseoEpochs.Evaluate(t, hasOutgoing: true).FilterBlend;
                Assert.GreaterOrEqual(blend, previous, "the filter only moves forward");
                previous = blend;
            }
        }

        [Test]
        public void KeysRoundTripAndUnknownFallsBack()
        {
            foreach (var epoch in PaseoEpochs.All)
                Assert.AreEqual(epoch, PaseoEpochs.Parse(PaseoEpochs.Key(epoch)));
            Assert.AreEqual(PaseoEpoch.Actualidad, PaseoEpochs.Default, "the app opens on today");
            Assert.AreEqual(PaseoEpochs.Default, PaseoEpochs.Parse("1920"));
            Assert.AreEqual(PaseoEpochs.Default, PaseoEpochs.Parse(null));
        }

        [Test]
        public void OnlyTodayLooksLikeTheCamera()
        {
            Assert.IsTrue(PaseoEpochs.Look(PaseoEpoch.Actualidad).IsNeutral);
            Assert.IsFalse(PaseoEpochs.Look(PaseoEpoch.Y1950).IsNeutral);
            Assert.IsFalse(PaseoEpochs.Look(PaseoEpoch.Y1980).IsNeutral);
            Assert.IsFalse(PaseoEpochs.Look(PaseoEpoch.Y2000).IsNeutral);
            // The oldest era wears the film the most.
            Assert.Greater(PaseoEpochs.Look(PaseoEpoch.Y1950).Scratches, PaseoEpochs.Look(PaseoEpoch.Y1980).Scratches);
            Assert.Greater(PaseoEpochs.Look(PaseoEpoch.Y1950).Grain, PaseoEpochs.Look(PaseoEpoch.Y2000).Grain);
        }

        [Test]
        public void EachEraShowsItsModelAndTodayShowsNone()
        {
            var host = new GameObject("Caja de prueba");
            try
            {
                var frame = host.AddComponent<EdificioFacadeFrame>();
                frame.Configure(20f, 8f, 12f, null, null, null, false);
                var content = host.AddComponent<PaseoMapContent>();
                content.Configure(new[] { 152259 }, 0, "Teologia", "Teología", "", frame);
                Transform Model(string name)
                {
                    var model = new GameObject(name).transform;
                    model.SetParent(host.transform, false);
                    return model;
                }
                var demo = Model("2000");
                var old = Model("1950");
                var concrete = Model("1980");
                content.SetBuildingModel(demo, "clasico");
                content.SetEpochModel(PaseoEpoch.Y1950, old);
                content.SetEpochModel(PaseoEpoch.Y1980, concrete);
                Assert.AreEqual(PaseoMapContent.ModelScale(content.SizeMeters), old.localScale);
                content.SetVisible(true);
                Assert.IsTrue(demo.gameObject.activeSelf && !old.gameObject.activeSelf && !concrete.gameObject.activeSelf);

                content.SetEpoch(PaseoEpoch.Y1950, animate: false);
                Assert.IsTrue(old.gameObject.activeSelf && !demo.gameObject.activeSelf && !concrete.gameObject.activeSelf);
                content.SetEpoch(PaseoEpoch.Actualidad, animate: false);
                Assert.IsFalse(old.gameObject.activeSelf || demo.gameObject.activeSelf || concrete.gameObject.activeSelf,
                    "today the camera shows the real building");
                Assert.IsFalse(frame.IsVisible, "and no diagnostic box either");

                // Animated: both models stay on until the change is over.
                content.SetEpoch(PaseoEpoch.Y1980, animate: false);
                Assert.IsTrue(concrete.gameObject.activeSelf && !old.gameObject.activeSelf && !demo.gameObject.activeSelf);
                content.SetEpoch(PaseoEpoch.Y2000, animate: false);
                Assert.IsTrue(demo.gameObject.activeSelf && !old.gameObject.activeSelf && !concrete.gameObject.activeSelf);
                content.SetEpoch(PaseoEpoch.Y1980, animate: false);
                content.SetEpoch(PaseoEpoch.Y1950, animate: true);
                Assert.IsTrue(content.EpochChanging);
                Assert.IsTrue(old.gameObject.activeSelf && concrete.gameObject.activeSelf);

                content.SetSize(new Vector3(25f, 10f, 15f), false);
                Assert.AreEqual(PaseoMapContent.ModelScale(content.SizeMeters), concrete.localScale);
                Assert.AreEqual(PaseoMapContent.ModelScale(content.SizeMeters), demo.localScale);

                content.SetVisible(false);
                Assert.IsFalse(old.gameObject.activeSelf || concrete.gameObject.activeSelf, "tracking loss hides every model");
                Assert.Throws<System.ArgumentException>(() => content.SetEpochModel(PaseoEpoch.Y2000, demo));
            }
            finally { Object.DestroyImmediate(host); }
        }

        [TestCase("Teologia", PaseoEpoch.Y1950)]
        [TestCase("CienciasBasicas", PaseoEpoch.Y1950)]
        [TestCase("X1", PaseoEpoch.Y1950)]
        [TestCase("EIC", PaseoEpoch.Y1950)]
        [TestCase("Teologia", PaseoEpoch.Y1980)]
        [TestCase("CienciasBasicas", PaseoEpoch.Y1980)]
        [TestCase("X1", PaseoEpoch.Y1980)]
        [TestCase("EIC", PaseoEpoch.Y1980)]
        [TestCase("Teologia", PaseoEpoch.Y2000)]
        [TestCase("CienciasBasicas", PaseoEpoch.Y2000)]
        [TestCase("X1", PaseoEpoch.Y2000)]
        [TestCase("EIC", PaseoEpoch.Y2000)]
        public void CustomHeritageModelFitsGroundBudgetAndPbrMaterials(string buildingId, PaseoEpoch epoch)
        {
            Assert.IsTrue(PaseoEpochModelImporter.HasCustomModel(buildingId, epoch));
            var mesh = PaseoBuildingModelBuilder.CreateEpochMesh(epoch, buildingId);
            Material[] materials = null;
            try
            {
                var bounds = mesh.bounds;
                Assert.AreEqual(-0.5f, bounds.min.y, 1e-4f, "same ground as every other era");
                Assert.Greater(bounds.max.y, 0.5f, "roof rises above the measured top");
                Assert.Less(mesh.triangles.Length / 3, 20000, "mobile geometry budget");
                Assert.AreEqual(mesh.vertexCount, mesh.colors.Length, "baked vertex AO");
                Assert.AreEqual(mesh.vertexCount, mesh.uv.Length);
                Assert.IsTrue(mesh.normals.All(n => n.sqrMagnitude > 0.9f));
                var vertices = mesh.vertices;
                var normals = mesh.normals;
                var triangles = mesh.triangles;
                int bad = 0;
                for (int i = 0; i < triangles.Length; i += 3)
                {
                    int a = triangles[i], b = triangles[i + 1], c = triangles[i + 2];
                    var face = Vector3.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a]);
                    if (face.sqrMagnitude < 1e-12f) continue;
                    if (Vector3.Dot(face.normalized, normals[a] + normals[b] + normals[c]) < -0.01f) bad++;
                }
                Assert.AreEqual(0, bad, "every triangle must face outward for Unity front-face culling");

                var shader = Shader.Find(PaseoBuildingModelBuilder.PbrShaderName);
                Assert.IsFalse(ShaderUtil.ShaderHasError(shader));
                materials = PaseoEpochModelImporter.CreateMaterials(shader, epoch, buildingId);
                Assert.AreEqual(mesh.subMeshCount, materials.Length);
                Assert.IsTrue(materials.All(m => m.shader == shader && m.renderQueue == 2000 && m.HasProperty("_Reveal") && m.HasProperty("_IsGlass")));
                Assert.IsTrue(materials.Any(m => m.GetFloat("_IsGlass") > 0.5f));
                Assert.IsTrue(materials.Any(m => m.GetTexture("_BumpMap") != null));
            }
            finally
            {
                Object.DestroyImmediate(mesh);
                if (materials != null)
                    foreach (var m in materials) Object.DestroyImmediate(m);
            }
        }

        [Test]
        public void AuthoredPbrModelIsDetectedAsProtectedFromLegacyStreetFront()
        {
            var go = new GameObject("PBRTest");
            var pbrMat = new Material(Shader.Find(PaseoBuildingModelBuilder.PbrShaderName));
            var legacyMat = new Material(Shader.Find(PaseoBuildingModelBuilder.ShaderName));
            try
            {
                var r = go.AddComponent<MeshRenderer>();
                r.sharedMaterials = new[] { pbrMat };
                Assert.IsTrue(PaseoMapContent.HasAuthoredPbr(r));
                r.sharedMaterials = new[] { legacyMat };
                Assert.IsFalse(PaseoMapContent.HasAuthoredPbr(r));
            }
            finally
            {
                Object.DestroyImmediate(pbrMat);
                Object.DestroyImmediate(legacyMat);
                Object.DestroyImmediate(go);
            }
        }
#if !ANCORA_CAPTURE
        [Test]
        public void FacadeMaterialUsesColourTexturesAndLinearSurfaceData()
        {
            const string folder = "Assets/AncoRA/Paseo/_Materiales/Fachadas/";
            var shader = AssetDatabase.LoadAssetAtPath<Shader>(folder + "PaseoFacade.shader");
            Assert.IsNotNull(shader);
            Assert.IsFalse(ShaderUtil.ShaderHasError(shader));
            int slot = 0;
            foreach (var sample in PaseoPeriodBuilding.Samples)
            foreach (var channel in PaseoPeriodBuilding.Channels)
            {
                string path = $"{folder}{sample}_{channel}_1k.jpg";
                var importer = AssetImporter.GetAtPath(path) as TextureImporter;
                Assert.IsNotNull(importer, path);
                Assert.AreEqual(channel == "diff", importer.sRGBTexture, path);
                Assert.IsTrue(importer.mipmapEnabled, path);
                Assert.AreEqual(TextureWrapMode.Repeat, importer.wrapModeU, path);
                Assert.AreEqual(TextureWrapMode.Repeat, importer.wrapModeV, path);
                Assert.GreaterOrEqual(shader.FindPropertyIndex("_Map" + slot++), 0);
            }
            var interiors = AssetDatabase.LoadAssetAtPath<Texture2D>(folder + "Interiores.jpg");
            Assert.IsNotNull(interiors);
            Assert.GreaterOrEqual(shader.FindPropertyIndex("_Map" + slot), 0);
            Assert.AreEqual(slot + 1, PaseoPeriodBuilding.TextureCount);
            var surface = new Material(shader);
            try
            {
                Assert.GreaterOrEqual(surface.FindPass("FacadeDepth"), 0);
                Assert.AreEqual(1f, surface.GetFloat("_WriteDepth"));
            }
            finally { Object.DestroyImmediate(surface); }
        }

        [Test]
        public void X1WaitsForItsHistoricFacadeBeforeReplacingThePavilion()
        {
            var host = new GameObject("X1");
            try
            {
                var frame = host.AddComponent<EdificioFacadeFrame>();
                frame.Configure(27.16f, 4.41f, 9.1f, null, null, null, false);
                var content = host.AddComponent<PaseoMapContent>();
                content.Configure(new[] { 152198 }, 0, "X1", "X1", "", frame);
                var pavilion = new GameObject("2000").transform;
                pavilion.SetParent(host.transform, false);
                content.SetBuildingModel(pavilion, "pabellon");
                content.SetVisible(true);
                content.SetEpoch(PaseoEpoch.Y1950, false);
                Assert.IsFalse(pavilion.gameObject.activeSelf);
                var historic = new GameObject("1950").transform;
                historic.SetParent(host.transform, false);
                content.SetEpochModel(PaseoEpoch.Y1950, historic);
                Assert.IsTrue(historic.gameObject.activeSelf);
                content.SetEpoch(PaseoEpoch.Y2000, false);
                Assert.IsTrue(pavilion.gameObject.activeSelf && !historic.gameObject.activeSelf);
                content.SetEpoch(PaseoEpoch.Actualidad, false);
                Assert.IsFalse(pavilion.gameObject.activeSelf || historic.gameObject.activeSelf);
            }
            finally { Object.DestroyImmediate(host); }
        }
#endif

        [Test]
        public void HiddenBuildingChangesEraWithoutAnimation()
        {
            var host = new GameObject("Caja de prueba");
            try
            {
                var frame = host.AddComponent<EdificioFacadeFrame>();
                frame.Configure(20f, 8f, 12f, null, null, null, false);
                var content = host.AddComponent<PaseoMapContent>();
                content.Configure(new[] { 152259 }, 0, "Teologia", "Teología", "", frame);
                var demo = new GameObject("2000").transform;
                demo.SetParent(host.transform, false);
                content.SetBuildingModel(demo, "clasico");
                content.SetEpoch(PaseoEpoch.Actualidad, animate: true);
                Assert.IsFalse(content.EpochChanging, "nothing to animate while the building is not located");
                Assert.AreEqual(PaseoEpoch.Actualidad, content.Epoch);
            }
            finally { Object.DestroyImmediate(host); }
        }
    }
}
