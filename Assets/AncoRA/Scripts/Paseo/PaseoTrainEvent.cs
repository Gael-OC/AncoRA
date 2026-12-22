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
        Vector2 centre;

        public PaseoTrainMark()
        {
            ring.style.position = Position.Absolute;
            ring.style.width = Size;
            ring.style.height = Size;
            ring.generateVisualContent += Draw;
            // The sentence only has a width once it has been laid out, and it changes with the text.
            hint.RegisterCallback<GeometryChangedEvent>(_ => PlaceHint());
            Hide();
        }

        public IPanel Panel => ring.panel;

        public void AddTo(VisualElement parent)
        {
            parent.Add(ring);
            parent.Add(hint);
        }

        /// <param name="at">Panel position of the middle of the ring.</param>
        public void Show(Vector2 at, float held, bool away)
        {
            progress = held;
            ring.style.display = hint.style.display = DisplayStyle.Flex;
            centre = ring.parent.WorldToLocal(at);
            ring.style.left = centre.x - Size / 2;
            ring.style.top = centre.y - Size / 2;
            ring.MarkDirtyRepaint();
            hint.text = away ? "Gira hacia el tren" : held > 0 ? "Mantén así…" : "Lleva el círculo al centro";
            PlaceHint();
        }

        // Centred under the ring, but never past the sides of the screen.
        void PlaceHint()
        {
            if (hint.parent == null) return;
            float width = hint.resolvedStyle.width, room = hint.parent.resolvedStyle.width;
            if (float.IsNaN(width) || float.IsNaN(room)) return;
            hint.style.left = Mathf.Clamp(centre.x - width / 2, 16f, Mathf.Max(16f, room - width - 16f));
            hint.style.top = centre.y + Size / 2 + 6;
        }

        public void Hide() => ring.style.display = hint.style.display = DisplayStyle.None;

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
            Arc(34, 13, 360, new Color(0.08f, 0.27f, 0.49f, 0.95f));
            Arc(34, 6, 360, new Color(0.96f, 0.945f, 0.894f, 1f));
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

        public void Tick(Camera camera, PaseoEpoch epoch, bool unobstructed)
        {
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
                mark.Show(panel, pass.Progress, spot.away);
            }
            else mark.Hide();
            // Prepare the mesh and sound while the observer is aiming.
            if (pass.Progress > 0 || pass.Running)
                model ??= new PaseoTrainModel(campus);
            if (pass.Running)
            {
                model.Move(pass.Rear, pass.Seconds);
            }
            else model?.Hide();
        }

        public void Reset()
        {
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
