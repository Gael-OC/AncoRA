using AncorRA.AR;
using NUnit.Framework;

namespace AncorRA.Tests
{
    public class PaseoTrainPassTests
    {
        static void CheckMesh(PaseoPeriodMesh mesh)
        {
            int count = mesh.Positions.Count;
            Assert.IsTrue(count > 0 && count <= 65535);
            Assert.AreEqual(count, mesh.Colors.Count);
            Assert.AreEqual(count, mesh.Normals.Count);
            Assert.AreEqual(0, mesh.Indices.Count % 3);
            Assert.IsFalse(mesh.Indices.Exists(index => index < 0 || index >= count));
            Assert.IsFalse(mesh.Positions.Exists(p => !float.IsFinite(p.LengthSquared())));
            Assert.IsFalse(mesh.Normals.Exists(n => !(System.Math.Abs(n.LengthSquared() - 1) < 0.001f)));
        }

#if !ANCORA_CAPTURE
        [Test]
        public void HistoricWindowsAreUprightAndFramedInWood()
        {
            foreach (var id in new[] { "CienciasBasicas", "Teologia", "X1" })
            {
                var old = PaseoPeriodBuilding.Create(id, 21, id == "X1" ? 4.81f : 8.79f, 10);
                Assert.IsTrue(old.Windows.Count > 0);
                Assert.IsTrue(old.Windows.TrueForAll(w => w.height > 1.35f * w.width));
                Assert.IsTrue(old.Colors.Exists(c => (c & PaseoPeriodBuilding.WoodFlag) != 0));
                Assert.IsTrue(old.Colors.Exists(c => (c & PaseoPeriodBuilding.MetalFlag) != 0));
            }
        }

        [Test]
        public void ContactFollowsTheMeasuredGradeAndLeavesWindowsAndRoofInPlace()
        {
            foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980, PaseoEpoch.Y2000 })
            {
                var building = PaseoPeriodBuilding.Create("X1", 27.96f, 4.81f, 9.9f, epoch);
                var original = building.Positions.ToArray();
                int opaque = building.Indices.Count;
                building.AddGroundContact(27.96f, 9.9f, 0, -0.58f);
                CheckMesh(building);
                Assert.AreEqual(opaque + 24, building.ContactStart);
                Assert.AreEqual(24, building.Indices.Count - building.ContactStart);
                for (int i = 0; i < original.Length; i++)
                    Assert.IsTrue(original[i] == building.Positions[i]);
                for (int i = building.ContactStart; i < building.Indices.Count; i++)
                {
                    int vertex = building.Indices[i];
                    var p = building.Positions[vertex];
                    Assert.AreEqual(-4.81f / 2 + (p.X < 0 ? 0 : -0.58f), p.Y, 0.001);
                    Assert.IsTrue(building.Normals[vertex].Y > 0.99f);
                }
            }
        }

        [Test]
        public void StreetFrontsFitTheCalibratedHeightsAndUse16BitIndices()
        {
            void Check(string id, float width, float height, float depth)
            {
                width += 0.8f;
                depth += 0.8f;
                height += 0.4f;
                foreach (var epoch in new[] { PaseoEpoch.Y1950, PaseoEpoch.Y1980, PaseoEpoch.Y2000 })
                {
                    var building = PaseoPeriodBuilding.Create(id, width, height, depth, epoch);
                    if (id == "EIC" && epoch != PaseoEpoch.Y1950)
                    {
                        Assert.IsTrue(building == null);
                        continue;
                    }
                    CheckMesh(building);
                    CheckOpenings(building);
                    Assert.IsTrue(building.Positions.Count + 32 <= 65535);
                    float baseY = -height / 2;
                    float roofY = height / 2 + (id == "EIC" ? 0f : 0.25f);
                    Assert.IsTrue(building.Positions.Exists(p => System.Math.Abs(p.Y - baseY) < 0.001f));
                    Assert.IsTrue(building.Positions.Exists(p => System.Math.Abs(p.Y - roofY) < 0.001f));
                    Assert.IsFalse(building.Positions.Exists(p => p.Y < baseY - 0.001f || p.Y > roofY + 0.001f
                        || System.Math.Abs(p.X) > width / 2 + 1.55f || System.Math.Abs(p.Z) > depth / 2 + 1.55f));
                    Assert.IsTrue(building.Colors.Exists(c => (c & PaseoPeriodMesh.GlassFlag) != 0));
                    bool brick = epoch == PaseoEpoch.Y1980 && id != "Teologia"
                        || epoch == PaseoEpoch.Y2000 && id == "Teologia";
                    Assert.IsTrue(brick == building.Colors.Exists(c => (c & PaseoPeriodMesh.BrickFlag) != 0));
                }
                Assert.IsTrue(PaseoPeriodBuilding.Create(id, width, height, depth, PaseoEpoch.Actualidad) == null);
            }
            Check("CienciasBasicas", 19.9f, 8.65f, 9.15f);
            Check("Teologia", 23.24f, 8.39f, 10.92f);
            Check("EIC", 42.8f, 12.5f, 21.5f);
            Check("X1", 27.16f, 4.41f, 9.10f);
            Assert.IsTrue(PaseoPeriodBuilding.Create("unknown", 12, 4, 7) == null);
        }

        static void CheckOpenings(PaseoPeriodBuilding facade)
        {
            var coords = facade.RoomCoordinates();
            Assert.AreEqual(facade.Positions.Count, coords.Length);
            Assert.IsTrue(facade.Windows.Count > 0);
            foreach (var opening in facade.Windows)
            {
                for (int i = opening.first; i < opening.first + 24; i++)
                {
                    var uv = coords[i];
                    Assert.AreEqual(PaseoPeriodMesh.GlassFlag, facade.Colors[i] & unchecked((int)0xFF000000));
                    Assert.AreEqual(opening.width * 0.5f, System.Math.Abs(uv.X), 0.0001);
                    Assert.AreEqual(opening.height * 0.5f, System.Math.Abs(uv.Y - uv.W * 0.5f), 0.0001);
                    Assert.IsTrue(uv.Z > 0 && uv.W > 0);
                }
            }
        }
#endif

        [Test]
        public void RailHeadsStayUnderWheelTreadsAboveThePaving()
        {
            var track = new PaseoStreetTrack();
            CheckMesh(track);
            CheckMesh(PaseoSteamMesh.Engine());
            CheckMesh(PaseoSteamMesh.Carriage());
            CheckMesh(PaseoSteamMesh.Axle(PaseoTrainPass.WheelRadius));
            CheckMesh(PaseoSteamMesh.Axle(PaseoTrainPass.CoachRadius));
            int samples = 0;
            bool low = false, high = false;
            for (int i = 0; i < track.Positions.Count; i++)
            {
                if (track.Colors[i] != 0xD2D1C7) continue;
                var p = track.Positions[i];
                float offset = PaseoTrainPath.Clearance(p.X, p.Z);
                Assert.IsTrue(System.Math.Abs(offset - PaseoStreetTrack.RailOffset) < 0.031f);
                float height = p.Y - PaseoStreetTrack.RailHeight;
                low |= height < -0.43f;
                high |= height > 1;
                samples++;
            }
            Assert.IsTrue(samples > 1000 && low && high);
        }

        [Test]
        public void WheelsFollowTheClimbAndTheEngineReachesTheCrestBeforeTheCoaches()
        {
            Assert.IsTrue(PaseoTrainPass.TrackLength > PaseoTrainPath.Length);
            Assert.AreEqual(PaseoTrainPath.Length, PaseoTrainPath.Station(PaseoTrainPass.TrackLength), 0.0001f);
            float height = PaseoTrainPath.Lower;
            for (float d = 0.05f; d < PaseoTrainPass.TrackLength; d += 0.05f)
            {
                float station = PaseoTrainPath.Station(d);
                float rise = PaseoTrainPath.Elevation(station) - height;
                float run = station - PaseoTrainPath.Station(d - 0.05f);
                Assert.IsTrue(rise >= -0.00001f && rise < 0.005f);
                Assert.AreEqual(0.0025f, rise * rise + run * run, 0.00001f);
                height += rise;
            }
            Assert.AreEqual(PaseoTrainPath.Upper, height, 0.0001f);
            Assert.IsTrue(PaseoTrainPath.Elevation(PaseoTrainPath.Station(30)) >
                PaseoTrainPath.Elevation(PaseoTrainPath.Station(30 - PaseoTrainPass.TrainLength)) + 1.3f);
            var engine = PaseoSteamMesh.Engine();
            Assert.IsTrue(engine.Positions.Exists(p => p.Y > 3.5f));
            Assert.IsTrue(engine.Positions.Exists(p => p.X > 1.2f));
        }

        [Test]
        public void SoundCoversThePassAndStopsWithTheWheels()
        {
            var stems = PaseoTrainSound.Render();
            Assert.AreEqual(3, stems.Length);
            foreach (var samples in stems)
            {
                Assert.AreEqual(PaseoTrainPass.Duration * PaseoTrainSound.Rate, samples.Length);
                double rolling = 0;
                float peak = 0;
                for (int i = 0; i < samples.Length; i++)
                {
                    peak = System.Math.Max(peak, System.Math.Abs(samples[i]));
                    if (i > 5 * PaseoTrainSound.Rate && i < 15 * PaseoTrainSound.Rate)
                        rolling += samples[i] * samples[i];
                }
                Assert.IsTrue(peak < 1 && rolling / (10 * PaseoTrainSound.Rate) > 0.001);
                Assert.AreEqual(0f, samples[samples.Length - 1]);
            }
            // The original two-second whistle belongs to the middle source only.
            double Energy(float[] samples)
            {
                double energy = 0;
                for (int i = 0; i < PaseoTrainSound.Rate; i++)
                    energy += samples[i] * samples[i];
                return energy;
            }
            Assert.IsTrue(Energy(stems[1]) > 10 * (Energy(stems[0]) + Energy(stems[2])));
            // At 30s the locomotive has cleared the exit, but the last coach is still rolling.
            double lastCoach = 0;
            for (int i = 30 * PaseoTrainSound.Rate; i < stems[0].Length; i++)
            {
                Assert.AreEqual(0f, stems[2][i]);
                lastCoach += stems[0][i] * stems[0][i];
                if (i >= PaseoTrainPass.Travel * PaseoTrainSound.Rate)
                    Assert.AreEqual(0f, stems[0][i]);
            }
            Assert.IsTrue(lastCoach > 1);
        }

        [Test]
        public void ObserverAndTargetAreSeparate()
        {
            Assert.IsTrue(PaseoTrainPass.InZone(4.9f, 15.1f));
            // A few metres of localization error must not hide the mark.
            Assert.IsTrue(PaseoTrainPass.InZone(9.9f, 15.1f));
            Assert.IsTrue(PaseoTrainPass.InZone(4.9f, 22f));
            Assert.IsFalse(PaseoTrainPass.InZone(14.5f, 15.1f));
            Assert.IsFalse(PaseoTrainPass.InZone(4.9f, 25f));
            Assert.IsFalse(PaseoTrainPass.InZone(PaseoTrainPath.TargetEast, PaseoTrainPath.TargetNorth));
        }

        [Test]
        public void TheMarkShowsWhereToTurnWhenTheTrainIsOutOfView()
        {
            var seen = PaseoTrainPass.Mark(0.4f, 0.5f, 10f);
            Assert.IsFalse(seen.away);
            Assert.AreEqual(0f, seen.dx);
            Assert.AreEqual(0f, seen.dy);
            Assert.AreEqual(0.4f, seen.x, 1e-4f);
            var right = PaseoTrainPass.Mark(1.8f, 0.5f, 10f);
            Assert.IsTrue(right.away);
            Assert.AreEqual(0.88f, right.x, 1e-4f);
            var left = PaseoTrainPass.Mark(-0.6f, 1.4f, 10f);
            Assert.IsTrue(left.dx < 0 && left.dy > 0);
            Assert.AreEqual(0.78f, left.y, 1e-4f);
            Assert.AreEqual(left.dx / left.dy, (left.x - 0.5f) / (left.y - 0.5f), 1e-4f);
            var down = PaseoTrainPass.Mark(.5f, -1, 2);
            Assert.IsTrue(down.away && down.dx == 0 && down.dy < 0);
            Assert.AreEqual(.22f, down.y, 1e-4f);
            // Behind, the projection comes mirrored: a target over the right shoulder projects to the left.
            var behind = PaseoTrainPass.Mark(0.1f, 0.5f, -5f);
            Assert.IsTrue(behind.away);
            Assert.AreEqual(0.88f, behind.x, 1e-4f);
            Assert.IsTrue(behind.dx > 0 && behind.dy == 0);
            Assert.IsTrue(PaseoTrainPass.Mark(0.9f, 0.9f, -5).dx < 0);
            Assert.IsTrue(PaseoTrainPass.Mark(0.5f, 0.5f, 0).away);
        }

        static void Frames(PaseoTrainPass state, int count, bool inZone = true, bool aimed = true)
        {
            for (int i = 0; i < count; i++)
                state.Tick(true, inZone, aimed, 1f / 60);
        }

        [Test]
        public void BothConditionsMustHoldForTwoContinuousSeconds()
        {
            var state = new PaseoTrainPass();
            Frames(state, 400, false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 119);
            Assert.IsFalse(state.Running);
            Frames(state, 1, aimed: false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 119);
            Frames(state, 1, false);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 119);
            Assert.IsFalse(state.Running);
            Frames(state, 1);
            Assert.IsTrue(state.Running);
        }

        [Test]
        public void LosingLocalizationCancelsTheAimAndFadesThePass()
        {
            var state = new PaseoTrainPass();
            Frames(state, 100);
            state.Tick(false, true, true, 0);
            Assert.AreEqual(0f, state.Progress);
            Frames(state, 120);
            Assert.IsTrue(state.Running);
            Assert.AreEqual(1f, state.Presence);
            // Never from whole to nothing in one frame.
            float previous = state.Presence;
            for (int i = 0; i < 60; i++)
            {
                state.Tick(false, false, false, 1f / 60);
                Assert.IsTrue(state.Presence <= previous && previous - state.Presence < 0.05f);
                previous = state.Presence;
            }
            Assert.AreEqual(0f, state.Presence);
            // A short loss is forgiven: the same pass fades in again further along the track.
            Assert.IsTrue(state.Running);
            Frames(state, 60);
            Assert.AreEqual(1f, state.Presence);
            Assert.AreEqual(2f, state.Seconds, 0.01f);
            for (int i = 0; i < 60 * PaseoTrainPass.Grace + 2; i++)
                state.Tick(false, false, false, 1f / 60);
            Assert.IsFalse(state.Running);
        }

        [Test]
        public void ChangingEraFadesTheTrainOutAndComingBackBringsItSoon()
        {
            var state = new PaseoTrainPass();
            Frames(state, 300);
            Assert.IsTrue(state.Running);
            int frames = 0;
            while (state.Running && frames < 600)
            {
                state.Tick(false, false, false, 1f / 60, true);
                frames++;
            }
            Assert.AreEqual(PaseoTrainPass.FadeSeconds, frames / 60f, 0.05f);
            Frames(state, (int)(60 * PaseoTrainPass.Again) - 2, aimed: false);
            Assert.IsFalse(state.Running);
            Frames(state, 4, aimed: false);
            Assert.IsTrue(state.Running);
        }

        [Test]
        public void TheTrainComesBackOnItsOwnAgainAndAgain()
        {
            var state = new PaseoTrainPass();
            Frames(state, 120);
            // Following it with the phone, or opening a sheet over it, does not stop it.
            Frames(state, (int)(PaseoTrainPass.Duration * 30), false, false);
            Assert.AreEqual(PaseoTrainPass.RearAt(PaseoTrainPass.Duration / 2), state.Rear, 0.001f);
            Frames(state, (int)(PaseoTrainPass.Duration * 30));
            for (int pass = 0; pass < 3; pass++)
            {
                Assert.IsFalse(state.Running);
                Assert.IsFalse(state.Ready);
                Frames(state, (int)(PaseoTrainPass.Pause * 60) - 2, aimed: false);
                Assert.IsFalse(state.Running);
                Frames(state, 4, aimed: false);
                Assert.IsTrue(state.Running);
                Frames(state, (int)(PaseoTrainPass.Duration * 60), false, false);
            }
        }

        [Test]
        public void WhoNeverFindsTheMarkSeesTheTrainAnyway()
        {
            var state = new PaseoTrainPass();
            Frames(state, (int)(PaseoTrainPass.Patience * 60) - 2, aimed: false);
            Assert.IsTrue(state.Ready);
            Frames(state, 4, aimed: false);
            Assert.IsTrue(state.Running);
            state.Stop();
            Assert.IsFalse(state.Running);
            Assert.AreEqual(0f, state.Presence);
        }

        [Test]
        public void TurnFollowsPromenadeAndMaintainsClearance()
        {
            var start = PaseoTrainPath.Point(0);
            var end = PaseoTrainPath.Point(PaseoTrainPath.Length);
            Assert.AreEqual(29.62f, start.east, 0.01f);
            Assert.AreEqual(-15.87f, end.east, 0.1f);
            Assert.AreEqual(-16.88f, end.north, 0.1f);
            Assert.IsTrue(PaseoTrainPath.Clearance(4.9f, 15.1f) > 3.3f);
            for (int i = 0; i < 360; i++)
            {
                double angle = i * System.Math.PI / 180;
                Assert.IsTrue(PaseoTrainPath.Clearance(4.9f + 1.25f * (float)System.Math.Cos(angle),
                    15.1f + 1.8f * (float)System.Math.Sin(angle)) > 1.65f);
            }
            var previous = start;
            for (int i = 1; i <= 625; i++)
            {
                var point = PaseoTrainPath.Point(i * 0.1f);
                Assert.AreEqual(0, PaseoTrainPath.Clearance(point.east, point.north), 0.0001f);
                float x = point.east - previous.east;
                float z = point.north - previous.north;
                Assert.AreEqual(0.01f, x * x + z * z, 0.00001f);
                if (i < 180) Assert.IsTrue(x < 0 && z > 0);
                if (i > 350) Assert.IsTrue(x < 0 && z < 0);
                previous = point;
            }
        }

        [Test]
        public void LocomotiveEntersFromTheFarEndBeforeBothCoaches()
        {
            float Visibility(float time, float offset) =>
                PaseoTrainPass.Visibility(PaseoTrainPass.RearAt(time) + offset);
            Assert.AreEqual(0, Visibility(0, PaseoTrainPass.TrainLength));
            float front = Visibility(1.5f, PaseoTrainPass.TrainLength);
            Assert.IsTrue(front > 0 && front < 1);
            Assert.AreEqual(1, Visibility(3, PaseoTrainPass.TrainLength));
            float engine = 7.65f * PaseoTrainPass.Scale;
            float coach = 4.21f * PaseoTrainPass.Scale;
            float last = 1.24f * PaseoTrainPass.Scale;
            Assert.AreEqual(1, Visibility(4.5f, engine));
            Assert.AreEqual(0, Visibility(4.5f, coach));
            Assert.AreEqual(1, Visibility(7, coach));
            Assert.AreEqual(0, Visibility(7, last));
            Assert.AreEqual(1, Visibility(11, 0));
            CheckMesh(PaseoSteamMesh.Bar(0x828582));
        }

        [Test]
        public void ExitClearsEachCarBeforeFadingTheTrack()
        {
            float At(float time, float centre) => PaseoTrainPass.Visibility(
                PaseoTrainPass.RearAt(time) + centre * PaseoTrainPass.Scale);
            Assert.IsTrue(At(26, 7.65f) > 0 && At(26, 7.65f) < 1);
            Assert.AreEqual(1, At(26, 4.21f));
            Assert.AreEqual(0, At(29, 7.65f));
            Assert.IsTrue(At(29, 4.21f) > 0 && At(29, 4.21f) < 1);
            Assert.AreEqual(1, At(29, 1.24f));
            Assert.AreEqual(0, At(32, 4.21f));
            Assert.IsTrue(At(32, 1.24f) > 0 && At(32, 1.24f) < 1);
            Assert.IsTrue(PaseoTrainPass.RearAt(PaseoTrainPass.Travel) > PaseoTrainPass.TrackLength);
            Assert.AreEqual(1, PaseoTrainPass.StreetVisibility(PaseoTrainPass.Travel));
            Assert.AreEqual(0.5f, PaseoTrainPass.StreetVisibility(34.375f), 1e-4f);
            Assert.AreEqual(0, PaseoTrainPass.StreetVisibility(PaseoTrainPass.Duration));
        }

        [Test]
        public void BothShaderPlanesMatchTheMovingWheelsThroughTheBend()
        {
            var start = PaseoTrainPath.Point(0);
            var next = PaseoTrainPath.Point(1);
            var end = PaseoTrainPath.Point(PaseoTrainPath.Length);
            var before = PaseoTrainPath.Point(PaseoTrainPath.Length - 1);
            for (float s = -20; s < PaseoTrainPass.TravelDistance; s += 0.25f)
            {
                var p = PaseoTrainPath.Point(PaseoTrainPath.Station(s));
                float projected = (p.east - start.east) * (next.east - start.east)
                    + (p.north - start.north) * (next.north - start.north);
                float remaining = (p.east - end.east) * (before.east - end.east)
                    + (p.north - end.north) * (before.north - end.north);
                float t = System.Math.Clamp(System.Math.Min(projected / PaseoTrainPass.EntranceLength,
                    remaining / PaseoTrainPass.DepartureLength), 0, 1);
                Assert.AreEqual(PaseoTrainPass.Visibility(s), t * t * (3 - 2 * t), 0.0001f);
            }
        }

        [Test]
        public void MotionIsMonotonicAndFitsOnRails()
        {
            float previous = 0;
            for (int i = 0; i <= PaseoTrainPass.Duration * 100; i++)
            {
                float d = PaseoTrainPass.DistanceAt(i * 0.01f);
                Assert.IsTrue(d >= previous && d <= PaseoTrainPass.TravelDistance + 0.0001f);
                if (i > 150 && i < PaseoTrainPass.Travel * 100)
                    Assert.AreEqual(0.025f, d - previous, 0.0001f);
                previous = d;
            }
            Assert.AreEqual(PaseoTrainPass.TravelDistance, previous, 0.0001f);
        }
    }
}
