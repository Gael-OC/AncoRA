#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using Object = UnityEngine.Object;

namespace AncorRA.AR
{
    // A small steam locomotive and two coaches. Local +Z follows the track.
    internal sealed class PaseoTrainModel
    {
        readonly GameObject root;
        readonly Transform[] bodies = new Transform[3];
        readonly Transform[] links = new Transform[2];
        readonly Transform[] axles = new Transform[PaseoTrainPass.Axles.Length];
        readonly Transform[] rods = new Transform[4];
        readonly List<Object> owned = new();
        readonly Dictionary<Material, List<CombineInstance>> parts = new();
        readonly Mesh cube = Resources.GetBuiltinResource<Mesh>("Cube.fbx");
        readonly AudioSource sound;
        readonly Task<float[]> soundtrack = Task.Run(PaseoTrainSound.Render);
        readonly ParticleSystem smoke;

        public PaseoTrainModel(Transform campus)
        {
            root = new GameObject("Tren de 1950");
            root.SetActive(false);
            root.transform.SetParent(campus, false);
            for (int i = 0; i < bodies.Length; i++)
            {
                bodies[i] = new GameObject(i == 2 ? "Locomotora" : "Vagón").transform;
                bodies[i].SetParent(root.transform, false);
            }
            var iron = Paint(0x28292D);
            var steel = Paint(0x828582);
            var wood = Paint(0x643F2F);
            BuildTrack(wood, steel);

            // One draw per rigid assembly, with per-vertex finishes instead of one renderer per fitting.
            var finish = new Material(Resources.Load<Shader>("PaseoSteamMetal"));
            owned.Add(finish);
            var carriage = Upload(PaseoSteamMesh.Carriage(), "Coche");
            Attach(bodies[0], carriage, finish);
            Attach(bodies[1], carriage, finish);
            Attach(bodies[2], Upload(PaseoSteamMesh.Engine(), "Locomotora"), finish);
            var small = Upload(PaseoSteamMesh.Axle(PaseoTrainPass.CoachRadius), "Ruedas de coche");
            var large = Upload(PaseoSteamMesh.Axle(PaseoTrainPass.WheelRadius), "Ruedas motrices");
            for (int i = 0; i < axles.Length; i++)
                axles[i] = Part("Eje", i < 4 ? small : large, finish);
            for (int i = 0; i < links.Length; i++)
                links[i] = Part("Enganche", cube, iron);
            for (int i = 0; i < rods.Length; i++)
                rods[i] = Part("Biela", cube, steel);
            smoke = CreateSmoke();
            sound = bodies[1].gameObject.AddComponent<AudioSource>();
            sound.playOnAwake = false;
            sound.spatialBlend = 1;
            sound.minDistance = 5.5f;
            sound.dopplerLevel = 0;
        }

        Transform Part(string name, Mesh mesh, Material material)
        {
            var part = new GameObject(name).transform;
            part.SetParent(root.transform, false);
            Attach(part, mesh, material);
            return part;
        }

        static void Attach(Transform part, Mesh mesh, Material material)
        {
            part.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            part.gameObject.AddComponent<MeshRenderer>().sharedMaterial = material;
        }

        Mesh Upload(PaseoSteamMesh source, string name)
        {
            var vertices = new Vector3[source.Positions.Count];
            var normals = new Vector3[vertices.Length];
            var colors = new Color32[vertices.Length];
            for (int i = 0; i < vertices.Length; i++)
            {
                var p = source.Positions[i];
                var n = source.Normals[i];
                int c = source.Colors[i];
                vertices[i] = new Vector3(p.X, p.Y, p.Z);
                normals[i] = new Vector3(n.X, n.Y, n.Z);
                colors[i] = new Color32((byte)(c >> 16), (byte)(c >> 8), (byte)c, 255);
            }
            var mesh = new Mesh { name = name, vertices = vertices, normals = normals, colors32 = colors };
            mesh.SetTriangles(source.Indices, 0);
            mesh.UploadMeshData(true);
            owned.Add(mesh);
            return mesh;
        }

        static Vector3 Point(float d)
        {
            var p = PaseoTrainPath.Point(d);
            return new Vector3(p.east, PaseoTrainPath.Deck, p.north);
        }

        static Quaternion Heading(float d) =>
            Quaternion.LookRotation(Point(d + 0.02f) - Point(d - 0.02f));

        void BuildTrack(Material wood, Material steel)
        {
            // Short chords on the curve, both rails sharing the same sleeper centres.
            int count = Mathf.CeilToInt(PaseoTrainPath.Length / 0.48f);
            float step = PaseoTrainPath.Length / count;
            for (int i = 0; i < count; i++)
            {
                float d = step * i;
                var a = Point(d);
                var b = Point(d + step);
                var rotation = Quaternion.LookRotation(b - a);
                var mid = (a + b) / 2;
                Add(wood, cube, mid + Vector3.up * 0.0225f, rotation, new Vector3(1.18f, 0.045f, 0.15f));
                for (int side = -1; side <= 1; side += 2)
                {
                    var offset = new Vector3(side * 0.39f, 0.0675f, 0);
                    var start = a + Heading(d) * offset;
                    var end = b + Heading(d + step) * offset;
                    Add(steel, cube, (start + end) / 2, Quaternion.LookRotation(end - start),
                        new Vector3(0.055f, 0.045f, (end - start).magnitude + 0.005f));
                }
                // Raised timber approach over the lower court. Taper the piers into the hillside.
                Add(wood, cube, mid - Vector3.up * 0.065f, rotation, new Vector3(1.12f, 0.13f, step + 0.035f));
                if (i % 3 == 0 && d < 22)
                {
                    float height = Mathf.Lerp(1.6f, 0.18f, Mathf.InverseLerp(13, 21, d));
                    Add(wood, cube, mid - Vector3.up * (height / 2), rotation, new Vector3(0.86f, height, 0.22f));
                }
            }
            Bake(root.transform);
        }

        ParticleSystem CreateSmoke()
        {
            var stack = new GameObject("Humo");
            stack.transform.SetParent(bodies[2], false);
            stack.transform.localPosition = new Vector3(0, 1.89f, 1.01f);
            stack.transform.localRotation = Quaternion.Euler(-90, 0, 0);
            var particles = stack.AddComponent<ParticleSystem>();
            var main = particles.main;
            main.playOnAwake = false;
            main.useUnscaledTime = true;
            // The plume stays in the campus frame when the engine turns or AR corrects its pose.
            main.simulationSpace = ParticleSystemSimulationSpace.Custom;
            main.customSimulationSpace = root.transform;
            main.startSpeed = new ParticleSystem.MinMaxCurve(1.05f, 1.45f);
            main.startLifetime = 2.4f;
            main.maxParticles = 128;
            main.startSize = new ParticleSystem.MinMaxCurve(1.65f, 2.65f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0, 2 * Mathf.PI);
            var shape = particles.shape;
            shape.shapeType = ParticleSystemShapeType.Cone;
            shape.angle = 13;
            shape.radius = 0.073f;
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
            var material = new Material(Resources.Load<Shader>("PaseoTrainSmoke"));
            owned.Add(material);
            stack.GetComponent<ParticleSystemRenderer>().sharedMaterial = material;
            return particles;
        }

        void UpdateSound(float seconds)
        {
            if (sound.clip == null)
            {
                if (!soundtrack.IsCompletedSuccessfully) return;
                var samples = soundtrack.Result;
                var clip = AudioClip.Create("Tren de 1950", samples.Length, 1, PaseoTrainSound.Rate, false);
                clip.SetData(samples, 0);
                owned.Add(clip);
                sound.clip = clip;
            }
            if (!sound.isPlaying && seconds < PaseoTrainPass.Duration - 0.1f)
            {
                sound.time = seconds;
                sound.Play();
            }
        }

        Material Paint(int rgb)
        {
            var material = new Material(Shader.Find("AncoRA/Paseo/Bloques"));
            material.SetColor("_BaseColor", new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255));
            owned.Add(material);
            return material;
        }

        void Add(Material material, Mesh mesh, Vector3 position, Quaternion rotation, Vector3 scale)
        {
            if (!parts.TryGetValue(material, out var list))
                parts[material] = list = new List<CombineInstance>();
            list.Add(new CombineInstance { mesh = mesh, transform = Matrix4x4.TRS(position, rotation, scale) });
        }

        void Bake(Transform parent)
        {
            foreach (var pair in parts)
            {
                var go = new GameObject("Piezas");
                go.transform.SetParent(parent, false);
                var mesh = new Mesh();
                mesh.CombineMeshes(pair.Value.ToArray());
                owned.Add(mesh);
                Attach(go.transform, mesh, pair.Key);
            }
            parts.Clear();
        }

        public void Move(float distance, float seconds)
        {
            // Orient each rigid body along the chord between its outer axles.
            for (int i = 0; i < bodies.Length; i++)
            {
                float d = distance + PaseoTrainPass.Centres[i];
                int rear = 2 * i;
                float half = PaseoTrainPass.Centres[i] - PaseoTrainPass.Axles[rear];
                var back = Point(d - half);
                var front = Point(d + half);
                bodies[i].localPosition = (front + back) / 2;
                bodies[i].localRotation = Quaternion.LookRotation(front - back);
                if (i == 0) continue;
                var a = bodies[i - 1].localPosition + bodies[i - 1].localRotation * (Vector3.forward * 1.14f);
                var b = bodies[i].localPosition - bodies[i].localRotation * (Vector3.forward * (i == 2 ? 1.60f : 1.14f));
                var link = links[i - 1];
                link.localPosition = (a + b) / 2 + Vector3.up * 0.54f;
                link.localRotation = Quaternion.LookRotation(b - a);
                link.localScale = new Vector3(0.12f, 0.08f, (b - a).magnitude);
            }
            for (int i = 0; i < axles.Length; i++)
            {
                float d = distance + PaseoTrainPass.Axles[i];
                float radius = i < 4 ? PaseoTrainPass.CoachRadius : PaseoTrainPass.WheelRadius;
                var roll = Quaternion.AngleAxis(distance / radius * Mathf.Rad2Deg, Vector3.right);
                axles[i].localPosition = Point(d) + Vector3.up * (0.09f + radius);
                axles[i].localRotation = Heading(d) * roll;
            }
            // Each side has a quarter-turn phase difference. Join the pins of adjacent driving wheels.
            for (int i = 0; i < rods.Length; i++)
            {
                var side = i < 2 ? -1 : 1;
                var pin = new Vector3(0.5f * side, side > 0 ? 0.155f : 0, side < 0 ? 0.155f : 0);
                int first = 4 + i % 2;
                var a = axles[first].localPosition + axles[first].localRotation * pin;
                var b = axles[first + 1].localPosition + axles[first + 1].localRotation * pin;
                rods[i].localPosition = (a + b) / 2;
                rods[i].localRotation = Quaternion.LookRotation(b - a);
                rods[i].localScale = new Vector3(0.041f, 0.052f, (b - a).magnitude);
            }
            if (!root.activeSelf)
            {
                root.SetActive(true);
                smoke.Play();
            }
            var emission = smoke.emission;
            emission.rateOverTime = (31 + 13 * Mathf.Cos(2 * distance / PaseoTrainPass.WheelRadius))
                * Mathf.Clamp01(PaseoTrainPass.Duration - seconds);
            UpdateSound(seconds);
        }

        public void Hide()
        {
            if (root == null || !root.activeSelf) return;
            smoke.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            sound.Stop();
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
#endif
