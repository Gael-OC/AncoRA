#if UNITY_EDITOR
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using AncorRA.AR;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

namespace AncorRA.Editor
{
    public sealed class CampusOfflineTests
    {
        static Matrix4x4 Axes => new(new Vector4(1, 0, 0, 0), new Vector4(0, 0, 1, 0),
            new Vector4(0, 1, 0, 0), new Vector4(0, 0, 0, 1));

        static readonly float[] CameraFromMap = { 1, 0, 0, -10, 0, 0, -1, 3, 0, 1, 0, -20, 0, 0, 0, 1 };

        [Test]
        public void DevAndNormalProfilesAreExplicitlySeparatedAndValidated()
        {
            var dev = CampusOfflineBuild.SpecFor(CampusBuildProfile.Dev);
            var normal = CampusOfflineBuild.SpecFor(CampusBuildProfile.Normal);
            Assert.That(dev.ApplicationId, Is.EqualTo("com.ancora.ucnar.paseo.dev"));
            Assert.That(normal.ApplicationId, Is.EqualTo("com.ancora.ucnar.paseo"));
            Assert.That(dev.ApplicationId, Is.Not.EqualTo(normal.ApplicationId));
            Assert.That(dev.ProductName, Is.EqualTo("AncoRA Paseo DEV"));
            Assert.That(normal.ProductName, Is.EqualTo("AncoRA Paseo"));
            Assert.That(dev.OutputApk, Is.EqualTo("Builds/Android/Dev/AncoRA-Paseo-Dev.apk"));
            Assert.That(normal.OutputApk, Is.EqualTo("Builds/Android/Release/AncoRA-Paseo.apk"));

            Assert.Throws<BuildFailedException>(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Dev, BuildTarget.Android, BuildOptions.None, ""));
            Assert.DoesNotThrow(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Dev, BuildTarget.Android, dev.Options, ""));

            Assert.DoesNotThrow(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Normal, BuildTarget.Android, BuildOptions.None, ""));
            Assert.Throws<BuildFailedException>(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Normal, BuildTarget.Android, BuildOptions.Development, ""));
            Assert.Throws<BuildFailedException>(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Normal, BuildTarget.Android, BuildOptions.AllowDebugging, ""));
            Assert.Throws<BuildFailedException>(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Normal, BuildTarget.Android, BuildOptions.ConnectWithProfiler, ""));
            Assert.Throws<BuildFailedException>(() => CampusOfflineManifest.ValidateProfile(CampusBuildProfile.Normal, BuildTarget.Android, BuildOptions.None, "ANCORA_CAPTURE"));
        }

        [Test]
        public void BuildingInfoIsReadFromTheSameJsonAsThePaseo()
        {
            var folderName = $"CampusOfflineTest-{Guid.NewGuid():N}";
            var folder = $"Assets/{folderName}";
            AssetDatabase.CreateFolder("Assets", folderName);
            var host = new GameObject("Edificio");
            try
            {
                var building = host.AddComponent<PaseoMapContent>();
                var photo = new Texture2D(1, 1);
                AssetDatabase.CreateAsset(photo, $"{folder}/fachada.asset");
                var configPath = $"{folder}/{PaseoConfig.FileName}";
                File.WriteAllText(configPath, "{\"descripcion\":\"Descripción\",\"construido\":\"1958\",\"foto\":\"fachada.asset\"}");

                CampusOfflineBuild.ConfigureBuilding(building, folder);

                Assert.That(building.HasInfo, Is.True);
                Assert.That(building.Description, Is.EqualTo("Descripción"));
                Assert.That(building.BuiltYear, Is.EqualTo("1958"));
                Assert.That(building.Photo, Is.EqualTo(photo));

                File.WriteAllText(configPath, "{}");
                CampusOfflineBuild.ConfigureBuilding(building, folder);
                Assert.That(building.HasInfo, Is.False);
                Assert.That(building.BuiltYear, Is.Empty);
                Assert.That(building.Photo, Is.Null);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
                AssetDatabase.DeleteAsset(folder);
            }
        }

        [Test]
        public void EicNeedsAConfirmedPoseAndAViewerNearItsFootprint()
        {
            Assert.That(CampusOfflineTour.ShouldShowEic("X1", 10f * 10f), Is.False);
            Assert.That(CampusOfflineTour.ShouldShowEic("EIC", 10f * 10f), Is.True);
            Assert.That(CampusOfflineTour.ShouldShowEic("EIC", 27f * 27f), Is.False);
        }

        [Test]
        public void ConfirmedCrossSectorJumpKeepsEarlierAnchorUntilManualReset()
        {
            var filter = new CampusCorrection();
            var start = new Pose(Vector3.zero, Quaternion.identity);
            var eic = new Pose(new Vector3(-1.2f, .72f, .34f), Quaternion.Euler(0f, 2.46f, 0f));
            Assert.That(filter.TryAccept(start, Vector3.zero, 29.6f, out _, sector: "X1"), Is.True);
            Assert.That(filter.TryAccept(eic, Vector3.zero, 57.2f, out _, sector: "EIC"), Is.False);
            Assert.That(filter.TryAccept(eic, Vector3.zero, 59.1f, out _, sector: "EIC"), Is.False);
            Assert.That(filter.Target.position, Is.EqualTo(start.position));
            filter.Reset();
            Assert.That(filter.TryAccept(eic, Vector3.zero, 60f, out _, sector: "EIC"), Is.True);
        }

        [Test]
        public void DistantVisibleBoxRequiresTwoObservationsFromTheSameFacade()
        {
            var filter = new CampusCorrection();
            var start = new Pose(Vector3.zero, Quaternion.identity);
            var proposed = new Pose(new Vector3(.22f, 0f, 0f), Quaternion.Euler(0f, 1.7f, 0f));
            Assert.That(filter.TryAccept(start, Vector3.zero, 0f, out _, sector: "X1"), Is.True);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 1f, out _, sector: "CienciasBasicas", visibleDisplacement: .95f), Is.False);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 2f, out _, sector: "Teologia", visibleDisplacement: .95f), Is.False);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 3f, out _, sector: "Teologia", visibleDisplacement: .95f), Is.True);
        }

        [Test]
        public void EvenRepeatedPosesCannotDisplaceTheVisibleFacadeOutOfRange()
        {
            var filter = new CampusCorrection();
            var start = new Pose(Vector3.zero, Quaternion.identity);
            var proposed = new Pose(Vector3.zero, Quaternion.Euler(0f, 3f, 0f));
            var farCorner = 40f * Vector3.forward;
            float displacement = CampusCorrection.Displacement(start, proposed, farCorner);
            Assert.That(displacement, Is.GreaterThan(2f));
            Assert.That(filter.TryAccept(start, Vector3.zero, 0f, out _, sector: "Teologia"), Is.True);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 1f, out _, sector: "Teologia",
                visibleDisplacement: displacement), Is.False);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 2f, out _, sector: "Teologia",
                visibleDisplacement: displacement), Is.False);
            Assert.That(filter.AwaitingConfirmation, Is.False);
            Assert.That(filter.Target.rotation, Is.EqualTo(start.rotation));
        }

        [Test]
        public void NativeSessionReplacementInvalidatesTheOldSearch()
        {
            var owner = new GameObject("Campus de prueba");
            var content = new GameObject("Caja de prueba");
            try
            {
                var tour = owner.AddComponent<CampusOfflineTour>();
                var camera = owner.AddComponent<Camera>();
                var box = content.AddComponent<EdificioFacadeFrame>();
                var building = content.AddComponent<PaseoMapContent>();
                building.Configure(Array.Empty<int>(), 0, "Teologia", "Teología", "", box);
                building.SetPose(Vector3.zero, 0f, true);
                building.SetVisible(true);
                tour.Configure(owner.transform, owner.transform, camera, null,
                    new[] { building }, null, null, null);
                var observe = typeof(CampusOfflineTour).GetMethod("ObserveNativeSession",
                    BindingFlags.Instance | BindingFlags.NonPublic);
                bool Observe(IntPtr handle) => (bool)observe.Invoke(tour, new object[] { handle });

                var first = new IntPtr(1);
                var second = new IntPtr(2);
                Assert.That(Observe(IntPtr.Zero), Is.False);
                Assert.That(Observe(first), Is.True);
                Assert.That(Observe(first), Is.True);
                Assert.That(building.IsDrawn, Is.True);
                Assert.That(Observe(second), Is.False);
                Assert.That(building.IsDrawn, Is.False);
                Assert.That(Observe(second), Is.True);
                building.SetVisible(true);
                Assert.That(Observe(IntPtr.Zero), Is.False);
                Assert.That(building.IsDrawn, Is.False);
                Assert.That(Observe(second), Is.True);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(content);
                UnityEngine.Object.DestroyImmediate(owner);
            }
        }

        [Test]
        public void AWeakCorrectionNeedsFreshAgreementAfterAnInterruptedSequence()
        {
            var filter = new CampusCorrection();
            var start = new Pose(Vector3.zero, Quaternion.identity);
            var proposed = new Pose(.25f * Vector3.right, Quaternion.identity);
            Assert.That(filter.TryAccept(start, Vector3.zero, 0f, out _, sector: "X1"), Is.True);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 1f, out _, weakObservation: true, sector: "X1"), Is.False);
            Assert.That(filter.AwaitingConfirmation, Is.True);
            filter.ClearPending();
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 2f, out _, weakObservation: true, sector: "X1"), Is.False);
            Assert.That(filter.TryAccept(proposed, Vector3.zero, 3f, out _, weakObservation: true, sector: "X1"), Is.True);
            Assert.That(filter.Target.position, Is.EqualTo(proposed.position));
        }

        [Test]
        public void SectionWireframeKeepsWingFootprintsAndDropsFill()
        {
            var box = new GameObject("Caja");
            try
            {
                var frame = box.AddComponent<EdificioFacadeFrame>();
                frame.SetSize(40f, 10f, 20f);
                frame.SetSections(new[]
                {
                    new EdificioFacadeFrame.Section { centerFraction = new Vector3(-.25f, 0f, 0f), sizeFraction = new Vector3(.5f, 1f, 1f) },
                    new EdificioFacadeFrame.Section { centerFraction = new Vector3(.25f, 0f, -.125f), sizeFraction = new Vector3(.5f, 1f, .75f) },
                });
                frame.SetDepthWireframe(true);
                var mesh = box.GetComponent<MeshFilter>().sharedMesh;
                Assert.That(frame.HorizontalDistanceSquared(new Vector3(10f, 0f, 8f)), Is.EqualTo(9f).Within(.0001));
                Assert.That(mesh.GetIndexCount(0), Is.EqualTo(24 * 36));
                Assert.That(mesh.GetIndexCount(1), Is.Zero);
            }
            finally { UnityEngine.Object.DestroyImmediate(box); }
        }

        [Test]
        public void SectionCanFollowTheBaseAtBothEndsWithoutMovingItsRoof()
        {
            var box = new GameObject("Caja X1");
            try
            {
                var frame = box.AddComponent<EdificioFacadeFrame>();
                frame.SetSize(20f, 4f, 8f);
                frame.SetSections(new[]
                {
                    new EdificioFacadeFrame.Section
                    {
                        sizeFraction = Vector3.one, baseOffsetFraction = new Vector2(0f, -.125f),
                    },
                });
                frame.SetDepthWireframe(true);
                var vertices = box.GetComponent<MeshFilter>().sharedMesh.vertices;
                Assert.That(vertices, Does.Contain(new Vector3(-10f, -2f, 4f)));
                Assert.That(vertices, Does.Contain(new Vector3(10f, -2.5f, 4f)));
                Assert.That(vertices, Does.Contain(new Vector3(-10f, 2f, 4f)));
                Assert.That(vertices, Does.Contain(new Vector3(10f, 2f, 4f)));
                Assert.That(frame.HorizontalDistanceSquared(new Vector3(11f, 0f, 4f)), Is.EqualTo(1f));
            }
            finally { UnityEngine.Object.DestroyImmediate(box); }
        }

        [Test]
        public void WalkExportKeepsPhotosQueriesAndAppliedResultsTogether()
        {
            string root = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
            try
            {
                var walk = new CampusWalkRecording(root, 100f, new CampusWalkEntry { app = "0.6.0" });
                walk.SaveQuery(new CampusWalkEntry { tipo = "consulta", intento = 1, ancho = 2, alto = 1 },
                    101f, new byte[] { 0, 255 });
                walk.Write(new CampusWalkEntry { tipo = "resultado", intento = 1, aplicado = true,
                    resultado = new CampusResult { candidate = "EIC" } }, 102f);
                walk.SaveFrame(new CampusWalkEntry { tipo = "foto", intento = 1, edificio_ancla = "EIC" },
                    102.1f, new byte[] { 255, 216, 255, 217 });
                walk.Stop(new CampusWalkEntry(), 103f);
                walk.PendingWrite.GetAwaiter().GetResult();
                Assert.That(walk.Active, Is.False);
                Assert.That(walk.Frames, Is.EqualTo(1));
                Assert.That(CampusWalkRecording.Latest(root), Is.EqualTo(walk.DirectoryPath));
                File.WriteAllText(Path.Combine(walk.DirectoryPath, "incompleto.pendiente"), "escritura interrumpida");
                string zip = Path.Combine(root, "recorrido.zip");
                CampusWalkRecording.Export(walk.DirectoryPath, zip);
                using var archive = ZipFile.OpenRead(zip);
                Assert.That(archive.Entries.Select(e => e.FullName), Is.EquivalentTo(new[]
                    { "eventos.jsonl", "consultas/00001.pgm", "fotos/00001/vista.json", "fotos/00001/pantalla.jpg" }));
                using var stream = archive.GetEntry("eventos.jsonl").Open();
                using var reader = new StreamReader(stream);
                var events = reader.ReadToEnd().Trim().Split('\n').Select(JsonUtility.FromJson<CampusWalkEntry>).ToArray();
                Assert.That(events.Select(e => e.tipo), Is.EqualTo(new[] { "inicio", "consulta", "resultado", "fin" }));
                Assert.That(events[1].consulta, Is.EqualTo("consultas/00001.pgm"));
                Assert.That(events[2].aplicado, Is.True);
                Assert.That(events[2].resultado.candidate, Is.EqualTo("EIC"));
                Assert.That(events[2].segundos, Is.EqualTo(2f));
            }
            finally
            {
                if (Directory.Exists(root)) Directory.Delete(root, true);
            }
        }

        [Test]
        public void ColmapAndPhysicalArCorePlaceTheSameOpticalCenterAndRay()
        {
            var ar = CampusPose.FromArCore(new[] { 0f, 0f, 0f, 1f, 2f, 7f, -13f });
            Assert.That(ar.position, Is.EqualTo(new Vector3(2, 7, 13)));
            Assert.That(CampusPose.TryCampusToWorld(CameraFromMap, Axes, ar, out var campus), Is.True);
            Assert.That(Vector3.Distance(campus.position + campus.rotation * new Vector3(10, 3, 20), ar.position), Is.LessThan(.001f));
            Assert.That(Vector3.Distance(campus.rotation * Vector3.forward, ar.rotation * Vector3.forward), Is.LessThan(.001f));
            // COLMAP sees a point 8m north at the centre of the raw image.
            var north = campus.position + campus.rotation * new Vector3(10, 3, 28);
            Assert.That(Vector3.Distance(north - ar.position, ar.rotation * Vector3.forward * 8f), Is.LessThan(.001f));
        }

        [Test]
        public void YawTranslationAndSingleRootPreserveCampusDistances()
        {
            var map = Matrix4x4.TRS(new Vector3(1, 4, -.6f), Quaternion.Euler(0f, 11f, 0f), Vector3.one) * Axes;
            var optical = new Pose(new Vector3(2, 1.6f, -3), Quaternion.Euler(3f, 108f, 5f));
            Assert.That(CampusPose.TryCampusToWorld(CameraFromMap, map, optical, out var pose), Is.True);
            var world = Matrix4x4.TRS(pose.position, pose.rotation, Vector3.one);
            Assert.That(Vector3.Distance(world.MultiplyPoint3x4(map.MultiplyPoint3x4(new Vector3(10, 20, 3))),
                optical.position), Is.LessThan(.001f));
            var boxes = new[] { new Vector3(7, 3.17f, -6), new Vector3(-4, 4, -35),
                new Vector3(22, 3.1f, 18), new Vector3(-14, 3.4f, 3) };
            for (int i = 0; i < boxes.Length; i++)
                for (int j = i + 1; j < boxes.Length; j++)
                    Assert.That(Vector3.Distance(world.MultiplyPoint3x4(boxes[i]), world.MultiplyPoint3x4(boxes[j])),
                        Is.EqualTo(Vector3.Distance(boxes[i], boxes[j])).Within(.0001));
        }

        [Test]
        public void RejectedOrOldCorrectionsDoNotMoveCampus()
        {
            var filter = new CampusCorrection();
            var identity = new Pose(Vector3.zero, Quaternion.identity);
            Assert.That(filter.TryAccept(identity, Vector3.zero, 0, out _), Is.True);
            var moved = new Pose(Vector3.right, Quaternion.identity);
            Assert.That(filter.TryAccept(moved, Vector3.zero, 2, out _), Is.False);
            Assert.That(filter.Target.position, Is.EqualTo(Vector3.zero));
            Assert.That(filter.TryAccept(moved, Vector3.zero, 16, out _), Is.False);
            Assert.That(filter.TryAccept(moved, Vector3.zero, 18, out _), Is.True);
            Assert.That(filter.TryAccept(new Pose(20 * Vector3.right, Quaternion.identity), Vector3.zero, 21, out _), Is.False);
            Assert.That(filter.Target.position, Is.EqualTo(Vector3.right));
            filter.Reset();
            Assert.That(filter.HasPose, Is.False);
        }

        [TestCase(0)]
        [TestCase(1)]
        [TestCase(2)]
        [TestCase(3)]
        public void UprightOpticalTurnKeepsTheWorldRayAndPixelCenters(int quarter)
        {
            var raw = Quaternion.AngleAxis(-quarter * 90f, Vector3.forward);
            Assert.That(CampusOpticalFrame.UprightQuarter(raw, Vector3.up), Is.EqualTo(quarter));
            var straight = raw * Quaternion.AngleAxis(quarter * 90f, Vector3.forward);
            Assert.That(Vector3.Distance(straight * Vector3.up, Vector3.up), Is.LessThan(.0001f));
            Assert.That(Vector3.Distance(straight * Vector3.forward, raw * Vector3.forward), Is.LessThan(.0001f));
            var pixel = new Vector2(105.2f, 211.4f);
            var turned = CampusOpticalFrame.FromRaw(pixel, 640, 480, quarter);
            int width = (quarter & 1) == 0 ? 640 : 480;
            int height = (quarter & 1) == 0 ? 480 : 640;
            var recovered = CampusOpticalFrame.FromRaw(turned, width, height, (4 - quarter) % 4);
            Assert.That(Vector2.Distance(pixel, recovered), Is.LessThan(.0001f));
        }

        [Test]
        public void PortraitRetryMagnifiesWithoutChangingOpticalRay()
        {
            var full = CampusOpticalFrame.FrameBounds(480, 640, 640, 480, crop: false);
            var crop = CampusOpticalFrame.FrameBounds(480, 640, 640, 480, crop: true);
            Assert.That(full, Is.EqualTo(new RectInt(140, 0, 360, 480)));
            Assert.That(crop.width, Is.EqualTo(640));
            Assert.That(crop.yMin, Is.LessThan(0));
            var principal = new Vector2(231.5f, 310.5f);
            var pixel = new Vector2(330, 284);
            foreach (var frame in new[] { full, crop })
            {
                var offset = CampusOpticalFrame.ToFrame(pixel, 480, 640, frame) -
                    CampusOpticalFrame.ToFrame(principal, 480, 640, frame);
                Assert.That(offset.x / (frame.width / 480f), Is.EqualTo(pixel.x - principal.x).Within(.001f));
                Assert.That(offset.y / (frame.height / 640f), Is.EqualTo(pixel.y - principal.y).Within(.001f));
            }
            Assert.That(CampusOpticalFrame.FrameBounds(640, 480, 640, 480, crop: true),
                Is.EqualTo(new RectInt(0, 0, 640, 480)));
        }

        [Test]
        public void RetryUsesOpticalAlternativesAndKeepsRecoveredPosesWeak()
        {
            Assert.That(CampusRetry.Next(CampusAttempt.Full, true, true), Is.EqualTo(CampusAttempt.Crop));
            Assert.That(CampusRetry.Next(CampusAttempt.Full, false, true), Is.EqualTo(CampusAttempt.Bright));
            Assert.That(CampusRetry.Next(CampusAttempt.Crop, true, true), Is.EqualTo(CampusAttempt.Bright));
            Assert.That(CampusRetry.Next(CampusAttempt.Bright, true, true), Is.EqualTo(CampusAttempt.Contrast));
            Assert.That(CampusRetry.Next(CampusAttempt.Contrast, true, false), Is.EqualTo(CampusAttempt.Full));
            Assert.That(CampusRetry.Next(CampusAttempt.Contrast, false, true), Is.EqualTo(CampusAttempt.Zoom));
            Assert.That(CampusRetry.Next(CampusAttempt.Zoom, false, true), Is.EqualTo(CampusAttempt.Full));
            var result = new CampusResult { accepted = true, inliers = 70, confidence = .5f, coverage = .12f, reprojection_px = 1f };
            Assert.That(result.HasStrongSupport, Is.True);
            result.fallback = true;
            Assert.That(result.HasStrongSupport, Is.False);
        }

        [Test]
        public void RecoveryZoomPreservesOpticalRays()
        {
            var full = CampusOpticalFrame.FrameBounds(1920, 1440, 640, 480, false);
            var zoom = CampusOpticalFrame.FrameBounds(1920, 1440, 640, 480, false, CampusOpticalFrame.RecoveryZoom);
            Assert.That(zoom.width, Is.GreaterThan(full.width));
            var center = new Vector2(929.3f, 698.2f);
            var point = new Vector2(1057.3f, 628.2f);
            var fullDelta = CampusOpticalFrame.ToFrame(point, 1920, 1440, full) -
                CampusOpticalFrame.ToFrame(center, 1920, 1440, full);
            var zoomDelta = CampusOpticalFrame.ToFrame(point, 1920, 1440, zoom) -
                CampusOpticalFrame.ToFrame(center, 1920, 1440, zoom);
            Assert.That(zoomDelta.x / zoom.width, Is.EqualTo(fullDelta.x / full.width).Within(.0001f));
            Assert.That(zoomDelta.y / zoom.height, Is.EqualTo(fullDelta.y / full.height).Within(.0001f));
        }

        [Test]
        public void WeakFullFramePoseUsesTheFastConfirmationInterval()
        {
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Full, false, true), Is.EqualTo(.10f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Full, false, false), Is.EqualTo(.75f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Full, true, false), Is.EqualTo(6f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Full, true, false, true, true), Is.EqualTo(9f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Crop, false, false, true), Is.EqualTo(2f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Crop, false, false, true, true), Is.EqualTo(4f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Crop, false, true, true, true), Is.EqualTo(.10f));
            Assert.That(CampusRetry.DelaySeconds(CampusAttempt.Crop, false, false, false, false, 15f), Is.EqualTo(.5f));
        }

        [Test]
        public void HighContrastBoxDrawsDarkBackingBeforeItsTwelveEdges()
        {
            var owner = new GameObject("Caja");
            var border = new Material(Shader.Find("AncoRA/Paseo/Caja"));
            try
            {
                var box = owner.AddComponent<EdificioFacadeFrame>();
                box.Configure(5, 6, 7, border, null, null, false);
                box.SetHighContrast(true);
                var mesh = owner.GetComponent<MeshFilter>().sharedMesh;
                var materials = owner.GetComponent<MeshRenderer>().sharedMaterials;
                Assert.That(mesh.subMeshCount, Is.EqualTo(3));
                Assert.That(mesh.GetIndexCount(0), Is.EqualTo(12 * 36));
                Assert.That(mesh.GetIndexCount(2), Is.EqualTo(mesh.GetIndexCount(0)));
                Assert.That(materials[2].renderQueue, Is.LessThan(materials[0].renderQueue));
                Assert.That(materials[2].GetColor("_BaseColor").maxColorComponent, Is.LessThan(.1f));
                box.SetHighContrast(false);
                Assert.That(owner.GetComponent<MeshFilter>().sharedMesh.subMeshCount, Is.EqualTo(2));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(owner);
                UnityEngine.Object.DestroyImmediate(border);
            }
        }

        [Test]
        public void GravityCorrectionKeepsTheOpticalCenterAndDoesNotTiltBuildings()
        {
            var root = new Pose(new Vector3(11, -2, 3), Quaternion.Euler(3f, 126f, -2f));
            var optical = new Vector3(-9f, 1.3f, 2f);
            var before = Quaternion.Inverse(root.rotation) * (optical - root.position);
            Assert.That(CampusPose.TryLevelCampus(root, optical, Vector3.up, out var leveled, out float tilt), Is.True);
            Assert.That(tilt, Is.GreaterThan(3f));
            Assert.That(Vector3.Angle(leveled.rotation * Vector3.up, Vector3.up), Is.LessThan(.01f));
            Assert.That(Vector3.Distance(leveled.position + leveled.rotation * before, optical), Is.LessThan(.001f));
            Assert.That(CampusPose.TryLevelCampus(new Pose(root.position, Quaternion.Euler(7, 126, 0)),
                optical, Vector3.up, out _, out _), Is.False);
        }

        [Test]
        public void WeakFirstPoseWaitsForAgreementWhileStrongPoseCanPlaceImmediately()
        {
            var filter = new CampusCorrection();
            var first = new Pose(Vector3.zero, Quaternion.identity);
            var other = new Pose(Vector3.right, Quaternion.identity);
            Assert.That(filter.TryAccept(first, Vector3.zero, 1f, out _, weakObservation: true), Is.False);
            Assert.That(filter.HasPose, Is.False);
            Assert.That(filter.TryAccept(other, Vector3.zero, 2f, out _, weakObservation: true), Is.False);
            Assert.That(filter.TryAccept(other, Vector3.zero, 8f, out _, weakObservation: true), Is.False);
            Assert.That(filter.TryAccept(other, Vector3.zero, 9f, out _, weakObservation: true), Is.True);
            filter.Reset();
            Assert.That(filter.TryAccept(first, Vector3.zero, 10f, out _), Is.True);
        }

        [Test]
        public void CameraRelativeNudgeUsesTheSameCampusWhenWalkingAroundTheBox()
        {
            var rotatedCampus = Matrix4x4.Rotate(Quaternion.Euler(0f, -90f, 0f));
            var moved = CampusBoxCalibration.MoveFromView(Vector3.zero, rotatedCampus,
                Vector3.forward, Vector3.right, .25f, 1f, .1f);
            Assert.That(Vector3.Distance(moved, new Vector3(-1f, .1f, .25f)), Is.LessThan(.001f));
        }

        [Test]
        public void CalibrationRetainsBothViewsAndRestoresOnlyLatestMatchingBox()
        {
            string path = Path.Combine(Path.GetTempPath(), "AncoRA-calibracion-" + Guid.NewGuid().ToString("N"));
            var owner = new GameObject("Caja prueba");
            try
            {
                var box = owner.AddComponent<EdificioFacadeFrame>();
                var building = owner.AddComponent<PaseoMapContent>();
                building.Configure(Array.Empty<int>(), 0, "Teologia", "Teología", "", box);
                var size = new Vector3(10, 7, 8);
                building.SetSize(size, false);
                building.SetPose(Vector3.zero, 0f, true);
                var store = new CampusBoxCalibration(path, "mapa-metrico", new[] { building });
                void Save(string note, float center)
                {
                    building.SetPose(Vector3.right * center, 0f, true);
                    store.Save(new CampusBoxObservation
                    {
                        vista = note, firma_campus = store.Signature, ancho_imagen = 2, alto_imagen = 1,
                        original = store.Original(building.BuildingId), anterior = store.Saved(building.BuildingId),
                        ajustada = CampusBoxValues.Read(building)
                    }, new byte[] { 0, 255 }, new byte[] { 1, 2, 3 });
                }
                Save("Rampa", 1f);
                Save("Entrada", 2f);
                var zip = Path.Combine(path, "export.zip");
                store.PrepareExport()(zip);
                using (var archive = ZipFile.OpenRead(zip))
                {
                    Assert.That(archive.Entries.Count, Is.EqualTo(7));
                    Assert.That(archive.Entries.Count(e => e.Name == "camara.pgm"), Is.EqualTo(2));
                    using var boxes = new StreamReader(archive.GetEntry("cajas.json").Open());
                    Assert.That(JsonUtility.FromJson<CampusBoxSet>(boxes.ReadToEnd()).cajas.Single().Position,
                        Is.EqualTo(2f * Vector3.right));
                }
                building.SetPose(Vector3.zero, 0f, true);
                var restored = new CampusBoxCalibration(path, "mapa-metrico", new[] { building });
                Assert.That(restored.Count, Is.EqualTo(2));
                Assert.That(building.LocalPosition, Is.EqualTo(2f * Vector3.right));
                building.SetPose(Vector3.zero, 0f, true);
                var otherMap = new CampusBoxCalibration(path, "mapa-nuevo", new[] { building });
                Assert.That(otherMap.Count, Is.Zero);
                Assert.That(building.LocalPosition, Is.EqualTo(Vector3.zero));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(owner);
                if (Directory.Exists(path)) Directory.Delete(path, true);
            }
        }

        [Test]
        public void NonRigidPoseCannotPlaceTheRoot()
        {
            var invalid = (float[])CameraFromMap.Clone();
            invalid[0] = 2f;
            Assert.That(CampusPose.TryCampusToWorld(invalid, Axes, new Pose(Vector3.zero, Quaternion.identity), out _),
                Is.False);
            invalid[0] = float.NaN;
            Assert.That(CampusPose.TryCampusToWorld(invalid, Axes, new Pose(Vector3.zero, Quaternion.identity), out _),
                Is.False);
        }
    }
}
#endif
