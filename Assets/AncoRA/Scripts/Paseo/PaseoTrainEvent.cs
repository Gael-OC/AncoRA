#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    /// <summary>The mark that calls the train, with the one sentence that says what to do with it.</summary>
    public sealed class PaseoTrainMark
    {
        const float Size = 88f;
        readonly VisualElement ring = new() { name = "tren-1950", pickingMode = PickingMode.Ignore };
        readonly Label hint = PaseoUiKit.Text("", "train-hint");
        float progress;
        Vector2 centre, arrow;
        PaseoScreen screen;
        public bool Visible { get; private set; }

        public PaseoTrainMark()
        {
            ring.style.position = Position.Absolute;
            ring.style.width = Size;
            ring.style.height = Size;
            ring.generateVisualContent += Draw;
            // The sentence only has a width once it has been laid out, and it changes with the text.
            hint.RegisterCallback<GeometryChangedEvent>(_ => PlaceHint());
            ring.style.display = hint.style.display = DisplayStyle.None;
        }

        public IPanel Panel => ring.panel;

        public void AddTo(VisualElement parent)
        {
            parent.Add(ring);
            parent.Add(hint);
        }

        /// <param name="at">Panel position of the middle of the ring.</param>
        public void Show(Vector2 at, float held, Vector2 direction, PaseoScreen layout)
        {
            bool redraw = !Visible || progress != held || arrow != direction;
            arrow = direction;
            screen = layout;
            progress = held;
            bool guiding = arrow != Vector2.zero;
            if (!Visible) ring.style.display = DisplayStyle.Flex;
            hint.style.display = guiding ? DisplayStyle.None : DisplayStyle.Flex;
            Visible = true;
            centre = ring.parent.WorldToLocal(at);
            centre.x = Mathf.Clamp(centre.x, screen.EdgeLeft + Size / 2, screen.Width - screen.EdgeRight - Size / 2);
            centre.y = Mathf.Clamp(centre.y, screen.EdgeTop + Size / 2 + 20, Bottom - Size / 2);
            ring.style.left = centre.x - Size / 2;
            ring.style.top = centre.y - Size / 2;
            if (redraw) ring.MarkDirtyRepaint();
            if (guiding) return;
            hint.text = held > 0 ? "Mantén así…" : "Centra el círculo del tren";
            PlaceHint();
        }

        float Bottom => screen.Height - screen.PlateBottom - screen.PlateHeight - 8;

        // Above the ring on short screens or near the bottom plate.
        void PlaceHint()
        {
            if (!Visible || arrow != Vector2.zero || hint.parent == null) return;
            float width = hint.resolvedStyle.width, height = hint.resolvedStyle.height;
            if (float.IsNaN(width) || float.IsNaN(height)) return;
            float below = centre.y + Size / 2 + 6;
            float above = centre.y - Size / 2 - 6 - height;
            float left = centre.x - width / 2;
            float top = below + height <= Bottom ? below : above;
            if (top < screen.EdgeTop + 58 && screen.Land)
            {
                left = centre.x > screen.Width / 2 ? centre.x - Size / 2 - 6 - width : centre.x + Size / 2 + 6;
                top = centre.y - height / 2;
            }
            hint.style.left = Mathf.Clamp(left, screen.EdgeLeft, screen.Width - screen.EdgeRight - width);
            hint.style.top = top;
        }

        public void Hide()
        {
            if (!Visible) return;
            Visible = false;
            ring.style.display = hint.style.display = DisplayStyle.None;
        }

        public void Remove()
        {
            ring.RemoveFromHierarchy();
            hint.RemoveFromHierarchy();
        }

        void Draw(MeshGenerationContext context)
        {
            var paint = context.painter2D;
            var centre = new Vector2(Size / 2, Size / 2);
            void Arc(float radius, float width, float degrees, Color color)
            {
                paint.lineWidth = width;
                paint.strokeColor = color;
                paint.BeginPath();
                paint.Arc(centre, radius, -90f, -90f + degrees);
                paint.Stroke();
            }
            var yellow = new Color(0.95f, 0.72f, 0.02f);
            var blue = new Color(0.08f, 0.27f, 0.49f, 0.95f);
            var cream = new Color(0.96f, 0.945f, 0.894f, 1f);
            if (arrow != Vector2.zero)
            {
                // Only the arrow silhouette. A dark edge keeps it legible against the sky.
                Vector2 side = new(-arrow.y, arrow.x);
                Vector2 At(float x, float y) => centre + arrow * x + side * y;
                void Arrow(Color color, float tip, float baseX, float wing, float shaft, float tail)
                {
                    paint.fillColor = color;
                    paint.BeginPath();
                    paint.MoveTo(At(tip, 0));
                    paint.LineTo(At(baseX, wing));
                    paint.LineTo(At(baseX, shaft));
                    paint.LineTo(At(tail, shaft));
                    paint.LineTo(At(tail, -shaft));
                    paint.LineTo(At(baseX, -shaft));
                    paint.LineTo(At(baseX, -wing));
                    paint.ClosePath();
                    paint.Fill();
                }
                Arrow(blue, 40, -1, 35, 12, -34);
                Arrow(yellow, 33, 3, 26, 8, -30);
                return;
            }
            Arc(34, 13, 360, blue);
            Arc(34, 6, 360, cream);
            if (progress > 0) Arc(34, 9, 360 * progress, yellow);
            Arc(5, 9, 360, yellow);
        }
    }

    // Shared XR Space, Unity axes (east, up, north). See Docs/Tren1950.md.
    internal sealed class PaseoTrainEvent
    {
        internal static readonly Vector3 Target = new(PaseoTrainPath.TargetEast, PaseoTrainPath.TargetHeight, PaseoTrainPath.TargetNorth);
        internal static readonly Vector3 View = new(PaseoTrainPass.ViewEast, 2.6f, PaseoTrainPass.ViewNorth);
        readonly PaseoTrainPass pass = new();
        readonly PaseoTrainMark mark = new();
        readonly PaseoMapContent science, theology;
        readonly Transform campus;
        readonly Func<PaseoMapContent, bool> isConfirmed;
        PaseoTrainModel model;
        PaseoOcclusion occlusion;
        Camera activeCamera;
        public bool Guiding => mark.Visible;
        public bool CloseInView { get; private set; }

        public PaseoTrainEvent(IReadOnlyList<PaseoMapContent> contents, VisualElement parent,
            Func<PaseoMapContent, bool> isConfirmed = null)
        {
            this.isConfirmed = isConfirmed;
            if (contents == null) return;
            foreach (var content in contents)
            {
                if (content == null || content.ReferenceMapId != 0) continue;
                if (content.BuildingId == "CienciasBasicas") science = content;
                if (content.BuildingId == "Teologia") theology = content;
            }
            if (science == null || theology == null || science.transform.parent != theology.transform.parent) return;
            campus = science.transform.parent;
            mark.AddTo(parent);
        }

        public void Tick(Camera camera, PaseoEpoch epoch, bool unobstructed, PaseoScreen layout)
        {
            CloseInView = false;
            if (camera != activeCamera)
            {
                if (occlusion != null) occlusion.SuspendForStreet(false);
                activeCamera = camera;
                occlusion = camera != null ? camera.GetComponent<PaseoOcclusion>() : null;
            }
            if (occlusion != null) occlusion.SuspendForStreet(epoch == PaseoEpoch.Y1950);
            bool tracking = ARSession.state == ARSessionState.SessionTracking;
            if (campus == null || science == null || theology == null || camera == null ||
                !unobstructed || !tracking || !Application.isFocused || epoch != PaseoEpoch.Y1950 ||
                !science.IsShown || !theology.IsShown || science.EpochChanging || theology.EpochChanging ||
                mark.Panel == null || (isConfirmed != null && (!isConfirmed(science) || !isConfirmed(theology))))
            {
                Reset();
                return;
            }
            var viewer = campus.InverseTransformPoint(camera.transform.position);
            bool inZone = PaseoTrainPass.InZone(viewer.x, viewer.z);
            if (PaseoTrainPath.Clearance(viewer.x, viewer.z) < 1.65f) { Reset(); return; }

            var point = camera.WorldToViewportPoint(campus.TransformPoint(Target));
            var spot = PaseoTrainPass.Mark(point.x, point.y, point.z);
            var pixels = new Vector2((point.x - 0.5f) * camera.pixelWidth, (point.y - 0.5f) * camera.pixelHeight);
            float tolerance = pass.Progress > 0 ? PaseoTrainPass.KeepTolerance : PaseoTrainPass.AimTolerance;
            bool aimed = !spot.away && point.z > camera.nearClipPlane &&
                pixels.magnitude <= tolerance * Mathf.Min(camera.pixelWidth, camera.pixelHeight);
            pass.Tick(true, inZone, aimed, Time.unscaledDeltaTime);

            if (inZone && pass.Ready)
            {
                Vector3 screen = camera.ViewportToScreenPoint(new Vector3(spot.x, spot.y, Mathf.Max(point.z, 1f)));
                var panel = RuntimePanelUtils.ScreenToPanel(mark.Panel, new Vector2(screen.x, Screen.height - screen.y));
                // Viewport +Y points up, UI +Y points down. Correct for portrait and landscape.
                var arrow = new Vector2(spot.dx * camera.pixelWidth, -spot.dy * camera.pixelHeight).normalized;
                mark.Show(panel, pass.Progress, arrow, layout);
            }
            else mark.Hide();
            // Prepare the mesh and sound while the observer is aiming.
            if (pass.Progress > 0 || pass.Running)
            {
                model ??= new PaseoTrainModel(campus);
                model.PrepareAudio();
            }
            if (pass.Running)
            {
                CloseInView = model.Move(pass.Rear, pass.Seconds, camera);
            }
            else model?.Hide();
        }

        public void Reset()
        {
            CloseInView = false;
            pass.Tick(false, false, false, 0);
            mark.Hide();
            model?.Hide();
        }

        public void Dispose()
        {
            if (occlusion != null) occlusion.SuspendForStreet(false);
            mark.Remove();
            model?.Dispose();
            model = null;
        }
    }
}
#endif
