using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AncorRA.AR;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace AncorRA.Editor
{
    /// <summary>
    /// Renders every model from the places people walk (vistas-paseo.json) and checks that leaving out the hidden
    /// sides, and drawing front faces only, changes nothing that can be seen from there.
    /// </summary>
    public sealed class PaseoHiddenSidesTests
    {
        const int Size = 512;
        static readonly string[] Buildings = { "CienciasBasicas", "EIC", "Teologia", "X1" };

        [Serializable] sealed class Walk { public Vector3[] puntos; }
        [Serializable] sealed class Boxes { public Box[] cajas; }
        [Serializable] sealed class Box { public string id; public float[] posicion, tamano; public float giro; }

        [Test]
        public void EveryBuildingKeepsAtLeastTheSideTheWalkStartsFrom()
        {
            foreach (var id in Buildings)
                Assert.That(PaseoHiddenSides.Parse(Config(id).carasOcultas), Is.InRange(1, 14), id);
            Assert.Throws<FormatException>(() => PaseoHiddenSides.Parse(new[] { "norte" }));
        }

        [Test, Timeout(900000)] // Thousands of renders: a few minutes.
        public void NothingSeenFromTheWalkDisappears()
        {
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                Assert.Ignore("Necesita gráficos (sin -nographics).");
            var shader = AssetDatabase.LoadAssetAtPath<Shader>("Assets/AncoRA/Editor/Tests/VistaCaras.shader");
            var walk = JsonUtility.FromJson<Walk>(File.ReadAllText("Assets/AncoRA/Editor/CampusOffline/vistas-paseo.json"));
            var boxes = JsonUtility.FromJson<Boxes>(File.ReadAllText("Assets/CampusData/cajas.json")).cajas;
            Assert.That(walk.puntos.Length, Is.GreaterThan(100));
            var both = new Material(shader);
            both.SetFloat("_Cull", (float)CullMode.Off);
            var front = new Material(shader);
            front.SetFloat("_Cull", (float)CullMode.Back);
            var target = new RenderTexture(Size, Size, 24, RenderTextureFormat.ARGBFloat);
            var pixels = new Texture2D(Size, Size, TextureFormat.RGBAFloat, false);
            var report = new List<string>();
            var failures = new List<string>();
            var owned = new List<UnityEngine.Object> { both, front, target, pixels };
            try
            {
                CheckCulling(front, target, pixels);
                foreach (var id in Buildings)
                {
                    var box = boxes.Single(b => b.id == id);
                    var config = Config(id);
                    var size = new Vector3(box.tamano[0], box.tamano[1], box.tamano[2]);
                    var metres = PaseoMapContent.ModelScale(size, config.margenModelo);
                    var pose = Matrix4x4.TRS(new Vector3(box.posicion[0], box.posicion[1], box.posicion[2]),
                                   Quaternion.Euler(0f, box.giro, 0f), Vector3.one) *
                               Matrix4x4.TRS(PaseoMapContent.ModelPosition(config.margenModelo), Quaternion.identity, metres);
                    int mask = PaseoHiddenSides.Parse(config.carasOcultas);
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Resources/CampusModelos/{id}.prefab");
                    foreach (var (era, key) in new[] { (PaseoEpoch.Y1950, "1950"), (PaseoEpoch.Y1980, "1980"), (PaseoEpoch.Y2000, "2000") })
                    {
                        // Imported model: its shader already throws back faces away.
                        var full = AssetDatabase.LoadAssetAtPath<Mesh>($"Assets/AncoRA/Paseo/_Modelos/{id}-{key}.asset");
                        var trimmed = prefab.transform.Find(key).GetComponent<MeshFilter>().sharedMesh;
                        Assert.That(trimmed.vertexCount, Is.LessThan(full.vertexCount), $"{id} {key}: Prepare sin correr");
                        Compare($"{id} {key} importado", full, front, trimmed, front);

                        // Procedural facade (DEV): drawn with both faces until now.
                        var source = PaseoPeriodBuilding.Create(id, metres.x, metres.y, metres.z, era);
                        if (source == null) continue;
                        var whole = Facade(source, metres);
                        source.RemoveHidden(mask, metres);
                        var cut = Facade(source, metres);
                        owned.Add(whole);
                        owned.Add(cut);
                        Compare($"{id} {key} fachada solo-frentes", whole, both, whole, front);
                        Compare($"{id} {key} fachada sin-ocultas", whole, both, cut, both);

                        void Compare(string name, Mesh before, Material beforeWith, Mesh after, Material afterWith)
                        {
                            int worst = 0, total = 0, seen = 0;
                            Color[] worstView = null;
                            var worstPoint = Vector3.zero;
                            var bounds = before.bounds;
                            foreach (var point in walk.puntos)
                                foreach (var (view, projection) in Views(point, pose, bounds))
                                {
                                    var a = Render(before, beforeWith, pose, view, projection, target, pixels);
                                    var b = Render(after, afterWith, pose, view, projection, target, pixels);
                                    int different = 0;
                                    for (int i = 0; i < a.Length; i++)
                                    {
                                        if (a[i].a > 0.5f) seen++;
                                        bool changed = Mathf.Abs(a[i].a - b[i].a) > 0.5f || Mathf.Abs(a[i].r - b[i].r) > 0.01f ||
                                                       Mathf.Abs(a[i].g - b[i].g) > 0.01f || Mathf.Abs(a[i].b - b[i].b) > 0.01f;
                                        if (changed) different++;
                                        // Picture of the view: model colours, what changed in magenta.
                                        b[i] = changed ? Color.magenta : new Color(a[i].r + .5f, a[i].g * .6f + .3f, a[i].b + .5f, 1) * a[i].a;
                                        b[i].a = 1;
                                    }
                                    total += different;
                                    if (different > worst)
                                    {
                                        worst = different;
                                        worstView = b;
                                        worstPoint = point;
                                    }
                                }
                            double share = seen > 0 ? (double)total / seen : 1;
                            report.Add($"{name}: {after.triangles.Length / 3} triángulos de {before.triangles.Length / 3}; " +
                                       $"píxeles distintos {total} de {seen} ({share:P4}), peor vista {worst} desde {worstPoint - new Vector3(box.posicion[0], 0, box.posicion[2])}");
                            // Stray pixels along edges are allowed (at most 0.04 % of one view, a hairline gap); a missing piece is thousands.
                            if (share > 0.0002 || worst > 100) failures.Add(name);
                            if (worstView == null || worst <= 100) return;
                            var picture = new Texture2D(Size, Size, TextureFormat.RGBA32, false);
                            picture.SetPixels(worstView);
                            Directory.CreateDirectory("Logs/caras");
                            File.WriteAllBytes($"Logs/caras/{name.Replace(' ', '-')}.png", picture.EncodeToPNG());
                            UnityEngine.Object.DestroyImmediate(picture);
                        }
                    }
                }
            }
            finally
            {
                foreach (var item in owned) UnityEngine.Object.DestroyImmediate(item);
                Directory.CreateDirectory("Logs");
                File.WriteAllLines("Logs/caras-ocultas.txt", report);
            }
            Assert.That(failures, Is.Empty, string.Join("\n", report));
        }

        static PaseoBuildingConfig Config(string id) =>
            PaseoConfig.Parse(File.ReadAllText($"Assets/AncoRA/Paseo/{id}/{PaseoConfig.FileName}"));

        static Mesh Facade(PaseoPeriodBuilding source, Vector3 metres)
        {
            var mesh = new Mesh { indexFormat = IndexFormat.UInt32 };
            mesh.SetVertices(source.Positions.ConvertAll(p => new Vector3(p.X / metres.x, p.Y / metres.y, p.Z / metres.z)));
            mesh.SetTriangles(source.Indices, 0);
            mesh.RecalculateBounds();
            return mesh;
        }

        // One view fitted to the building, or the four sides and the sky when it surrounds the viewer.
        static IEnumerable<(Matrix4x4, Matrix4x4)> Views(Vector3 eye, Matrix4x4 pose, Bounds bounds)
        {
            const float near = 0.1f, far = 300f;
            var corners = new Vector3[8];
            for (int i = 0; i < 8; i++)
                corners[i] = pose.MultiplyPoint3x4(bounds.center + Vector3.Scale(bounds.extents,
                    new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1)));
            var look = Quaternion.LookRotation(pose.MultiplyPoint3x4(bounds.center) - eye);
            var seen = corners.Select(c => Quaternion.Inverse(look) * (c - eye)).ToArray();
            if (seen.All(c => c.z > 0.5f))
            {
                var x = seen.Select(c => c.x / c.z).ToArray();
                var y = seen.Select(c => c.y / c.z).ToArray();
                yield return (ViewMatrix(eye, look),
                    Matrix4x4.Frustum(x.Min() * near, x.Max() * near, y.Min() * near, y.Max() * near, near, far));
                yield break;
            }
            var square = Matrix4x4.Perspective(90f, 1f, near, far);
            foreach (var side in new[] { Quaternion.identity, Quaternion.Euler(0, 90, 0), Quaternion.Euler(0, 180, 0),
                         Quaternion.Euler(0, 270, 0), Quaternion.Euler(-90, 0, 0) })
                yield return (ViewMatrix(eye, side), square);
        }

        static Matrix4x4 ViewMatrix(Vector3 eye, Quaternion look) =>
            Matrix4x4.Scale(new Vector3(1, 1, -1)) * Matrix4x4.TRS(eye, look, Vector3.one).inverse;

        static Color[] Render(Mesh mesh, Material material, Matrix4x4 pose, Matrix4x4 view, Matrix4x4 projection,
            RenderTexture target, Texture2D pixels)
        {
            var previous = RenderTexture.active;
            using (var commands = new CommandBuffer())
            {
                commands.SetRenderTarget(target);
                commands.ClearRenderTarget(true, true, Color.clear);
                commands.SetViewProjectionMatrices(view, projection);
                for (int s = 0; s < mesh.subMeshCount; s++)
                    commands.DrawMesh(mesh, pose, material, s, 0);
                Graphics.ExecuteCommandBuffer(commands);
            }
            RenderTexture.active = target;
            pixels.ReadPixels(new Rect(0, 0, Size, Size), 0, 0);
            RenderTexture.active = previous;
            return pixels.GetPixels();
        }

        // The comparison is only worth something if «front faces only» culls the way the app does.
        static void CheckCulling(Material front, RenderTexture target, Texture2D pixels)
        {
            var quad = new Mesh
            {
                vertices = new[] { new Vector3(-1, -1, 0), new Vector3(-1, 1, 0), new Vector3(1, 1, 0), new Vector3(1, -1, 0) },
                triangles = new[] { 0, 1, 2, 0, 2, 3 },
            };
            var projection = Matrix4x4.Perspective(60f, 1f, 0.1f, 10f);
            int Lit(Vector3 eye) => Render(quad, front, Matrix4x4.identity,
                ViewMatrix(eye, Quaternion.LookRotation(-eye)), projection, target, pixels).Count(c => c.a > 0.5f);
            // Clockwise as seen from -z, which is what Unity calls the front.
            Assert.That(Lit(new Vector3(0, 0, -3)), Is.GreaterThan(1000), "la cara delantera se dibuja");
            Assert.That(Lit(new Vector3(0, 0, 3)), Is.Zero, "la trasera no");
            UnityEngine.Object.DestroyImmediate(quad);
        }
    }
}
