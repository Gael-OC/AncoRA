using System;
using System.IO;
using AncorRA.AR;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace AncorRA.Tests
{
    public sealed class PaseoTrainFadeTests
    {
        [Test]
        public void TrainAndStreetDissolveInsteadOfBeingCut()
        {
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                Assert.Ignore("Run with graphics to verify the dissolve.");
            // The model is internal to the app and only the app moves it.
            var type = typeof(PaseoTrainPass).Assembly.GetType("AncorRA.AR.PaseoTrainModel", true);
            var campus = new GameObject("Campus de prueba");
            var host = new GameObject("Vista del tren");
            var picture = new Texture2D(512, 384, TextureFormat.RGB24, false);
            var target = RenderTexture.GetTemporary(512, 384, 24);
            var previous = RenderTexture.active;
            try
            {
                var model = Activator.CreateInstance(type, new object[] { campus.transform });
                var move = type.GetMethod("Move");
                var camera = host.AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = Color.magenta;
                camera.allowHDR = camera.allowMSAA = false;
                camera.targetTexture = target;
                host.transform.position = new Vector3(PaseoTrainPass.ViewEast, 2.6f, PaseoTrainPass.ViewNorth);
                host.transform.LookAt(new Vector3(PaseoTrainPath.TargetEast, PaseoTrainPath.TargetHeight, PaseoTrainPath.TargetNorth));
                Directory.CreateDirectory("Logs/tren");
                float Covered(float presence)
                {
                    const float seconds = 15f;
                    move.Invoke(model, new object[] { PaseoTrainPass.RearAt(seconds), seconds, camera, presence });
                    camera.Render();
                    RenderTexture.active = target;
                    picture.ReadPixels(new Rect(0, 0, 512, 384), 0, 0);
                    picture.Apply();
                    File.WriteAllBytes($"Logs/tren/presencia-{presence * 100:0}.png", picture.EncodeToPNG());
                    int drawn = 0;
                    var pixels = picture.GetPixels32();
                    foreach (var p in pixels)
                        if (!(p.r > 200 && p.g < 60 && p.b > 200)) drawn++;
                    return drawn / (float)pixels.Length;
                }
                float whole = Covered(1f), half = Covered(0.5f), gone = Covered(0f);
                Assert.Greater(whole, 0.1f, "El tren y la calle se ven.");
                // Behind a dissolved pixel there may be another surface, never the whole picture at once.
                Assert.That(half, Is.InRange(whole * 0.35f, whole * 0.75f));
                Assert.Less(gone, 0.002f);
            }
            finally
            {
                RenderTexture.active = previous;
                Object.DestroyImmediate(host);
                Object.DestroyImmediate(campus);
                Object.DestroyImmediate(picture);
                RenderTexture.ReleaseTemporary(target);
            }
        }
    }
}
