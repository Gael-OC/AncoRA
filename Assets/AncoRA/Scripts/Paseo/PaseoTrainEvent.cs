#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    // Shared XR Space, Unity axes (east, up, north). See Docs/Tren1950.md.
    internal sealed class PaseoTrainEvent
    {
        internal static readonly Vector3 Target = new(PaseoTrainPath.TargetEast, PaseoTrainPath.TargetHeight, PaseoTrainPath.TargetNorth);
        internal static readonly Vector3 View = new(PaseoTrainPass.ViewEast, 2.6f, PaseoTrainPass.ViewNorth);
        readonly PaseoTrainPass pass = new();
        readonly VisualElement ring = new() { name = "tren-1950", pickingMode = PickingMode.Ignore };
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
            ring.style.position = Position.Absolute;
            ring.style.width = 64;
            ring.style.height = 64;
            ring.style.display = DisplayStyle.None;
            ring.generateVisualContent += Draw;
            parent.Add(ring);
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
                ring.panel == null || (isConfirmed != null && (!isConfirmed(science) || !isConfirmed(theology))))
            {
                Reset();
                return;
            }
            var viewer = campus.InverseTransformPoint(camera.transform.position);
            bool inZone = PaseoTrainPass.InZone(viewer.x, viewer.z);
            if (PaseoTrainPath.Clearance(viewer.x, viewer.z) < 1.65f) { Reset(); return; }

            var point = camera.WorldToViewportPoint(campus.TransformPoint(Target));
            bool visible = point.z > camera.nearClipPlane && point.x > 0 && point.x < 1 && point.y > 0 && point.y < 1;
            var pixels = new Vector2((point.x - 0.5f) * camera.pixelWidth, (point.y - 0.5f) * camera.pixelHeight);
            float tolerance = pass.Progress > 0 ? 0.095f : 0.07f;
            bool aimed = visible && pixels.magnitude <= tolerance * Mathf.Min(camera.pixelWidth, camera.pixelHeight);
            pass.Tick(true, inZone, aimed, Time.unscaledDeltaTime);

            bool showRing = inZone && visible && pass.Ready;
            ring.style.display = showRing ? DisplayStyle.Flex : DisplayStyle.None;
            if (showRing)
            {
                Vector3 screen = camera.ViewportToScreenPoint(point);
                var panel = RuntimePanelUtils.ScreenToPanel(ring.panel, new Vector2(screen.x, Screen.height - screen.y));
                var pos = ring.parent.WorldToLocal(panel);
                ring.style.left = pos.x - 32;
                ring.style.top = pos.y - 32;
                ring.MarkDirtyRepaint();
            }
            // Prepare the mesh and sound while the observer is aiming.
            if (pass.Progress > 0 || pass.Running)
                model ??= new PaseoTrainModel(campus);
            if (pass.Running)
            {
                model.Move(pass.Distance, pass.Seconds);
            }
            else model?.Hide();
        }

        void Draw(MeshGenerationContext context)
        {
            var paint = context.painter2D;
            var centre = new Vector2(32, 32);
            void Arc(float radius, float width, float degrees, Color color)
            {
                paint.lineWidth = width;
                paint.strokeColor = color;
                paint.BeginPath();
                paint.Arc(centre, radius, -90f, -90f + degrees);
                paint.Stroke();
            }
            Arc(24, 9, 360, new Color(0.09f, 0.06f, 0.04f, 0.8f));
            Arc(24, 4, 360, new Color(1f, 0.97f, 0.85f, 0.8f));
            if (pass.Progress > 0) Arc(24, 6, 360 * pass.Progress, new Color(1f, 0.65f, 0.13f));
            Arc(3, 4, 360, Color.white);
        }

        public void Reset()
        {
            pass.Tick(false, false, false, 0);
            ring.style.display = DisplayStyle.None;
            model?.Hide();
        }

        public void Dispose()
        {
            if (occlusion != null) occlusion.SuspendForStreet(false);
            ring.RemoveFromHierarchy();
            model?.Dispose();
            model = null;
        }
    }
}
#endif
