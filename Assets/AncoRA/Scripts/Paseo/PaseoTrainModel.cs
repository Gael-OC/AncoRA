using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using Object = UnityEngine.Object;

namespace AncorRA.AR
{
    // A steam locomotive and two coaches. Local +Z follows the track.
    internal sealed class PaseoTrainModel
    {
        const float Scale = PaseoTrainPass.Scale;
        readonly GameObject root;
        readonly Transform[] bodies = new Transform[3];
        readonly MeshRenderer[] shells = new MeshRenderer[3];
        readonly Transform[] links = new Transform[2];
        readonly Transform[] axles = new Transform[PaseoTrainPass.Axles.Length];
        readonly Vector3[] contacts = new Vector3[PaseoTrainPass.Axles.Length];
        readonly Transform[] rods = new Transform[4];
        readonly Transform[] mainRods = new Transform[2];
        readonly Transform[] pistons = new Transform[2];
        readonly List<Object> owned = new();
        const float StackOffset = 1.01f * Scale;
        readonly Material street, finish;
        readonly Vector4 entrance, departure;
        static readonly int EntranceId = Shader.PropertyToID("_Entrance");
        static readonly int DepartureId = Shader.PropertyToID("_Departure");
        static readonly int StreetFadeId = Shader.PropertyToID("_StreetFade");
        static readonly int CarsId = Shader.PropertyToID("_Cars");
        static readonly int PresenceId = Shader.PropertyToID("_Presence");
        readonly Vector4[] cars = new Vector4[3];
        readonly AudioSource[] sounds = new AudioSource[PaseoTrainPass.Centres.Length];
        Task<float[][]> soundtrack = Task.Run(PaseoTrainSound.Render);
        readonly ParticleSystem smoke;
        Material steam;

        public PaseoTrainModel(Transform campus)
        {
            root = new GameObject("Tren de 1950");
            root.SetActive(false);
            root.transform.SetParent(campus, false);
            for (int i = 0; i < bodies.Length; i++)
            {
                bodies[i] = new GameObject(i == 2 ? "Locomotora" : "Vagón").transform;
                bodies[i].SetParent(root.transform, false);
                var sound = sounds[i] = bodies[i].gameObject.AddComponent<AudioSource>();
                sound.playOnAwake = false;
                sound.spatialBlend = 1;
                sound.minDistance = 5.5f;
                sound.dopplerLevel = 0;
            }
            var iron = Upload(PaseoSteamMesh.Bar(0x28292D), "Enganche");
            var steel = Upload(PaseoSteamMesh.Bar(0x828582), "Biela");
            entrance = EndPlane(0, 1, PaseoTrainPass.EntranceLength);
            departure = EndPlane(PaseoTrainPass.TrackLength, -1, PaseoTrainPass.DepartureLength);
            street = PaseoPeriodRenderer.Finish(Vector3.one, PaseoPeriodRenderer.Surface.Street);
            owned.Add(street);
            Part("Calle Aldunate", Upload(new PaseoStreetTrack(), "Vía empotrada"), street);

            // One draw per rigid assembly, with per-vertex finishes instead of one renderer per fitting.
            finish = PaseoPeriodRenderer.Finish(Vector3.one, PaseoPeriodRenderer.Surface.Metal);
            owned.Add(finish);
            var carriage = Upload(PaseoSteamMesh.Carriage(), "Coche");
            shells[0] = Attach(bodies[0], carriage, finish);
            shells[1] = Attach(bodies[1], carriage, finish);
            shells[2] = Attach(bodies[2], Upload(PaseoSteamMesh.Engine(), "Locomotora"), finish);
            var small = Upload(PaseoSteamMesh.Axle(PaseoTrainPass.CoachRadius), "Ruedas de coche");
            var large = Upload(PaseoSteamMesh.Axle(PaseoTrainPass.WheelRadius), "Ruedas motrices");
            for (int i = 0; i < axles.Length; i++)
                axles[i] = Part("Eje", i < 4 ? small : large, finish);
            for (int i = 0; i < links.Length; i++)
                links[i] = Part("Enganche", iron, finish);
            for (int i = 0; i < rods.Length; i++)
                rods[i] = Part("Biela", steel, finish);
            for (int i = 0; i < mainRods.Length; i++)
            {
                mainRods[i] = Part("Biela motriz", steel, finish);
                pistons[i] = Part("Vástago", steel, finish);
            }
            smoke = CreateSmoke();
        }

        Transform Part(string name, Mesh mesh, Material material)
        {
            var part = new GameObject(name).transform;
            part.SetParent(root.transform, false);
            Attach(part, mesh, material);
            return part;
        }

        static MeshRenderer Attach(Transform part, Mesh mesh, Material material)
        {
            part.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = part.gameObject.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            return renderer;
        }

        Mesh Upload(PaseoPeriodMesh source, string name)
        {
            var mesh = PaseoPeriodRenderer.Upload(source, name, Vector3.one);
            owned.Add(mesh);
            return mesh;
        }

        static Vector3 Point(float d)
        {
            float station = PaseoTrainPath.Station(d);
            var p = PaseoTrainPath.Point(station);
            return new Vector3(p.east, PaseoTrainPath.Elevation(station) + PaseoStreetTrack.RailHeight, p.north);
        }

        static Vector4 EndPlane(float distance, int inward, float length)
        {
            var end = Point(distance);
            var normal = (Point(distance + inward) - end).normalized / length;
            return new Vector4(normal.x, normal.y, normal.z, -Vector3.Dot(normal, end));
        }

        ParticleSystem CreateSmoke()
        {
            var stack = new GameObject("Humo");
            stack.transform.SetParent(bodies[2], false);
            stack.transform.localPosition = new Vector3(0, (1.89f - PaseoStreetTrack.RailHeight) * Scale, StackOffset);
            stack.transform.localRotation = Quaternion.Euler(-90, 0, 0);
            var particles = stack.AddComponent<ParticleSystem>();
            var main = particles.main;
            main.playOnAwake = false;
            main.useUnscaledTime = true;
            // The plume stays in the campus frame when the engine turns or AR corrects its pose.
            main.simulationSpace = ParticleSystemSimulationSpace.Custom;
            main.customSimulationSpace = root.transform;
            main.startSpeed = new ParticleSystem.MinMaxCurve(1.38f, 1.93f);
            main.startLifetime = 2.4f;
            main.maxParticles = 128;
            main.startSize = new ParticleSystem.MinMaxCurve(2.15f, 3.65f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0, 2 * Mathf.PI);
            var shape = particles.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 13;
            shape.radius = 0.073f * Scale;
            var drift = particles.velocityOverLifetime;
            drift.enabled = true;
            drift.space = ParticleSystemSimulationSpace.Local;
            drift.x = 0.18f;
            drift.y = 0.16f;
            drift.z = 0.12f;
            var size = particles.sizeOverLifetime;
            size.enabled = true;
            size.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, 0.135f, 1, 1));
            var fade = particles.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(new Color(0.38f, 0.36f, 0.33f), 0),
                new GradientColorKey(new Color(0.81f, 0.78f, 0.72f), 0.32f),
                new GradientColorKey(new Color(0.92f, 0.9f, 0.86f), 1) },
                new[] { new GradientAlphaKey(0.65f, 0), new GradientAlphaKey(0.32f, 0.5f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            steam = new Material(Resources.Load<Shader>("PaseoTrainSmoke"));
            owned.Add(steam);
            stack.GetComponent<ParticleSystemRenderer>().sharedMaterial = steam;
            return particles;
        }

        public void PrepareAudio()
        {
            if (soundtrack == null || !soundtrack.IsCompletedSuccessfully) return;
            var stems = soundtrack.Result;
            for (int i = 0; i < sounds.Length; i++)
            {
                var samples = stems[i];
                var clip = AudioClip.Create($"Tren de 1950 · {i}", samples.Length, 1, PaseoTrainSound.Rate, false);
                clip.SetData(samples, 0);
                owned.Add(clip);
                sounds[i].clip = clip;
            }
            soundtrack = null;
        }

        void UpdateSound(float seconds, float presence)
        {
            if (soundtrack != null) return;
            // All vehicles start at the same simulation time, even if synthesis finished late.
            foreach (var sound in sounds)
            {
                sound.volume = presence;
                if (sound.isPlaying || seconds >= PaseoTrainPass.Duration - 0.1f) continue;
                sound.time = seconds;
                sound.Play();
            }
        }

        /// <param name="presence">1 whole, 0 gone: street, train, smoke and sound fade together.</param>
        public bool Move(float distance, float seconds, Camera camera, float presence = 1f)
        {
            finish.SetFloat(PresenceId, presence);
            street.SetFloat(PresenceId, presence);
            steam.SetFloat(PresenceId, presence);
            // Keep both fades fixed to the campus through AR corrections, including the shadows.
            var toWorld = root.transform.worldToLocalMatrix.transpose;
            var entry = toWorld * entrance;
            var exit = toWorld * departure;
            finish.SetVector(EntranceId, entry);
            street.SetVector(EntranceId, entry);
            finish.SetVector(DepartureId, exit);
            street.SetVector(DepartureId, exit);
            street.SetFloat(StreetFadeId, PaseoTrainPass.StreetVisibility(seconds));

            // Each rail contact is shared by the body chord and the wheelset.
            var smallRoll = Quaternion.AngleAxis(distance / PaseoTrainPass.CoachRadius * Mathf.Rad2Deg, Vector3.right);
            var largeRoll = Quaternion.AngleAxis(distance / PaseoTrainPass.WheelRadius * Mathf.Rad2Deg, Vector3.right);
            for (int i = 0; i < axles.Length; i++)
            {
                float d = distance + PaseoTrainPass.Axles[i];
                float radius = i < 4 ? PaseoTrainPass.CoachRadius : PaseoTrainPass.WheelRadius;
                var tangent = Quaternion.LookRotation(Point(d + 0.02f) - Point(d - 0.02f));
                contacts[i] = Point(d);
                axles[i].SetLocalPositionAndRotation(contacts[i] + tangent * (Vector3.up * radius),
                    tangent * (i < 4 ? smallRoll : largeRoll));
            }

            // Orient each rigid body along the chord between its outer axles.
            bool closeInView = false;
            for (int i = 0; i < bodies.Length; i++)
            {
                int rear = 2 * i;
                var back = contacts[rear];
                var front = contacts[rear + (i == 2 ? 2 : 1)];
                var center = (front + back) / 2;
                bodies[i].SetLocalPositionAndRotation(center, Quaternion.LookRotation(front - back));
                var heading = Vector3.ProjectOnPlane(front - back, Vector3.up).normalized;
                cars[i] = new Vector4(center.x, center.z, heading.x, heading.z);
                float along = distance + PaseoTrainPass.Centres[i];
                // Avoid submitting fully clipped bodies. Leave the emitter and smoke alive.
                bool visible = along > -4f && along < PaseoTrainPass.TrackLength + 4f;
                if (shells[i].enabled != visible) shells[i].enabled = visible;
                if (!closeInView && PaseoTrainPass.Visibility(along) > 0)
                {
                    var world = bodies[i].position + Vector3.up * 1.5f;
                    if ((world - camera.transform.position).sqrMagnitude < 12f * 12f)
                    {
                        var view = camera.WorldToViewportPoint(world);
                        closeInView = view.z > 0 && view.x > -0.2f && view.x < 1.2f &&
                            view.y > -0.2f && view.y < 1.2f;
                    }
                }
                if (i == 0) continue;
                const float hitch = (0.54f - PaseoStreetTrack.RailHeight) * Scale;
                var a = bodies[i - 1].localPosition + bodies[i - 1].localRotation * new Vector3(0, hitch, 1.14f * Scale);
                var b = bodies[i].localPosition + bodies[i].localRotation * new Vector3(0, hitch, -(i == 2 ? 1.60f : 1.14f) * Scale);
                var link = links[i - 1];
                link.SetLocalPositionAndRotation((a + b) / 2, Quaternion.LookRotation(b - a));
                link.localScale = new Vector3(0.12f * Scale, 0.08f * Scale, (b - a).magnitude);
            }
            street.SetVectorArray(CarsId, cars);
            // Each side has a quarter-turn phase difference. Join the pins of adjacent driving wheels.
            for (int i = 0; i < rods.Length; i++)
            {
                var side = i < 2 ? -1 : 1;
                const float crank = 0.155f * Scale;
                var pin = new Vector3(0.5f * side * PaseoSteamMesh.AxleWidthScale, side > 0 ? crank : 0, side < 0 ? crank : 0);
                int first = 4 + i % 2;
                var a = axles[first].localPosition + axles[first].localRotation * pin;
                var b = axles[first + 1].localPosition + axles[first + 1].localRotation * pin;
                Join(rods[i], a, b, 0.08f, 0.10f);
                if (i % 2 == 0) DrivePiston(i / 2, side, b);
            }
            if (!root.activeSelf)
            {
                root.SetActive(true);
                smoke.Play();
            }
            var emission = smoke.emission;
            emission.rateOverTime = (31 + 13 * Mathf.Cos(2 * distance / PaseoTrainPass.WheelRadius))
                * PaseoTrainPass.Visibility(distance + PaseoTrainPass.Centres[2] + StackOffset);
            UpdateSound(seconds, presence);
            return closeInView;
        }

        // The centre crank drives a fixed-length rod. Solve the slider position in
        // the pitched engine frame so the piston stays on its cylinder axis in bends.
        void DrivePiston(int index, int side, Vector3 crank)
        {
            var engine = bodies[2];
            var rotation = engine.localRotation;
            var pin = Quaternion.Inverse(rotation) * (crank - engine.localPosition);
            var cylinder = new Vector3(0.464f * side, 0.454f - PaseoStreetTrack.RailHeight, 1.16f) * Scale;
            const float length = 1.55f;
            float x = cylinder.x - pin.x, y = cylinder.y - pin.y;
            var slider = cylinder;
            slider.z = pin.z + Mathf.Sqrt(Mathf.Max(0, length * length - x * x - y * y));
            var joint = engine.localPosition + rotation * slider;
            Join(mainRods[index], crank, joint, 0.085f, 0.108f);
            Join(pistons[index], joint, engine.localPosition + rotation * cylinder, 0.061f, 0.061f);
        }

        static void Join(Transform part, Vector3 a, Vector3 b, float width, float height)
        {
            part.SetLocalPositionAndRotation((a + b) / 2, Quaternion.LookRotation(b - a));
            part.localScale = new Vector3(width, height, (b - a).magnitude);
        }

        public void Hide()
        {
            if (root == null || !root.activeSelf) return;
            smoke.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            foreach (var sound in sounds) sound.Stop();
            root.SetActive(false);
        }

        public void Dispose()
        {
            Hide();
            Object.Destroy(root);
            foreach (var item in owned) Object.Destroy(item);
        }
    }
}
