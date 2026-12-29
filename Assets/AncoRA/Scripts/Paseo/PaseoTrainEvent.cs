using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    /// <summary>
    /// The mark that calls the first train: a small arrow while its place is out of the picture, a thin ring with one
    /// sentence once it is in it. Both stay light over the camera and fade in and out.
    /// </summary>
    public sealed class PaseoTrainMark
    {
        public const string CallText = "Apunta aquí para llamar al tren", HoldText = "Mantén así…";
        const float Size = 64f, Middle = Size / 2;
        readonly VisualElement ring = PaseoUiKit.Box("fx fx-fade", "tren-1950");
        readonly VisualElement pointer = PaseoUiKit.Box("fx fx-fade", "tren-flecha");
        readonly VisualElement drawing = PaseoUiKit.Box("");
        readonly Label hint = PaseoUiKit.Text(CallText, "train-hint fx fx-fade " + PaseoUiKit.Cond);
        float progress;
        Vector2 centre, arrow;
        PaseoScreen screen;
        public bool Visible { get; private set; }

        public PaseoTrainMark()
        {
            foreach (var element in new[] { ring, pointer, drawing })
            {
                element.style.position = Position.Absolute;
                element.style.width = Size;
                element.style.height = Size;
            }
            ring.generateVisualContent += DrawRing;
            drawing.generateVisualContent += DrawArrow;
            pointer.Add(drawing);
            // A slow nudge towards the side to turn to.
            PaseoMotion.Loop(pointer, t =>
            {
                float step = 3f * (0.5f - 0.5f * Mathf.Cos(t * 2f * Mathf.PI / 1.8f));
                drawing.style.translate = new Translate(arrow.x * step, arrow.y * step);
            });
            // The sentence only has a width once it has been laid out, and it changes with the text.
            hint.RegisterCallback<GeometryChangedEvent>(_ => PlaceHint());
            foreach (var element in new[] { ring, pointer, hint })
                PaseoUiKit.SetHidden(element, true);
        }

        public IPanel Panel => ring.panel;

        public void AddTo(VisualElement parent)
        {
            parent.Add(pointer);
            parent.Add(ring);
            parent.Add(hint);
        }

        /// <param name="at">Panel position of the middle of the mark.</param>
        /// <param name="direction">Side to turn to, or zero when the target is in the picture.</param>
        public void Show(Vector2 at, float held, Vector2 direction, PaseoScreen layout)
        {
            bool guiding = direction != Vector2.zero;
            screen = layout;
            centre = ring.parent.WorldToLocal(at);
            centre.x = Mathf.Clamp(centre.x, screen.EdgeLeft + Middle, screen.Width - screen.EdgeRight - Middle);
            centre.y = Mathf.Clamp(centre.y, screen.EdgeTop + Middle + 20, Bottom - Middle);
            var shown = guiding ? pointer : ring;
            shown.style.left = centre.x - Middle;
            shown.style.top = centre.y - Middle;
            // The arrow keeps its last direction while it fades out.
            if (guiding && arrow != direction)
            {
                arrow = direction;
                drawing.MarkDirtyRepaint();
            }
            if (progress != held)
            {
                progress = held;
                ring.MarkDirtyRepaint();
            }
            Visible = true;
            PaseoUiKit.SetHidden(pointer, !guiding);
            PaseoUiKit.SetHidden(ring, guiding);
            PaseoUiKit.SetHidden(hint, guiding);
            if (guiding) return;
            hint.text = held > 0 ? HoldText : CallText;
            PlaceHint();
        }

        float Bottom => screen.Height - screen.PlateBottom - screen.PlateHeight - 8;

        // Above the ring on short screens or near the bottom plate.
        void PlaceHint()
        {
            if (!Visible || hint.parent == null || PaseoUiKit.IsHidden(hint)) return;
            float width = hint.resolvedStyle.width, height = hint.resolvedStyle.height;
            if (float.IsNaN(width) || float.IsNaN(height)) return;
            float below = centre.y + Middle + 4;
            float above = centre.y - Middle - 4 - height;
            float left = centre.x - width / 2;
            float top = below + height <= Bottom ? below : above;
            if (top < screen.EdgeTop + 58 && screen.Land)
            {
                left = centre.x > screen.Width / 2 ? centre.x - Middle - 6 - width : centre.x + Middle + 6;
                top = centre.y - height / 2;
            }
            hint.style.left = Mathf.Clamp(left, screen.EdgeLeft, screen.Width - screen.EdgeRight - width);
            hint.style.top = top;
        }

        public void Hide()
        {
            if (!Visible) return;
            Visible = false;
            foreach (var element in new[] { ring, pointer, hint })
                PaseoUiKit.SetHidden(element, true);
        }

        public void Remove()
        {
            ring.RemoveFromHierarchy();
            pointer.RemoveFromHierarchy();
            hint.RemoveFromHierarchy();
        }

        static readonly Color Yellow = new(0.95f, 0.72f, 0.02f);
        static readonly Color Edge = new(0.02f, 0.07f, 0.13f, 0.5f);

        void DrawRing(MeshGenerationContext context)
        {
            var paint = context.painter2D;
            var middle = new Vector2(Middle, Middle);
            void Arc(float radius, float width, float degrees, Color color)
            {
                paint.lineWidth = width;
                paint.strokeColor = color;
                paint.BeginPath();
                paint.Arc(middle, radius, -90f, -90f + degrees);
                paint.Stroke();
            }
            Arc(26, 6, 360, Edge);
            Arc(26, 2.5f, 360, new Color(0.96f, 0.945f, 0.894f, 0.95f));
            if (progress > 0) Arc(26, 5, 360 * progress, Yellow);
            Arc(2.5f, 5, 360, Yellow);
        }

        void DrawArrow(MeshGenerationContext context)
        {
            if (arrow == Vector2.zero) return;
            var paint = context.painter2D;
            var middle = new Vector2(Middle, Middle);
            Vector2 side = new(-arrow.y, arrow.x);
            Vector2 At(float x, float y) => middle + arrow * x + side * y;
            // A light stroke with a soft dark edge: legible against the sky without covering the picture.
            void Stroke(Color color, float width)
            {
                paint.lineWidth = width;
                paint.strokeColor = color;
                paint.lineCap = LineCap.Round;
                paint.lineJoin = LineJoin.Round;
                paint.BeginPath();
                paint.MoveTo(At(-15, 0));
                paint.LineTo(At(13, 0));
                paint.Stroke();
                paint.BeginPath();
                paint.MoveTo(At(3, -10));
                paint.LineTo(At(13, 0));
                paint.LineTo(At(3, 10));
                paint.Stroke();
            }
            Stroke(Edge, 8);
            Stroke(Yellow, 4);
        }
    }

    // The train of 1950, in the campus frame with Unity axes (east, up, north). See Docs/ARQUITECTURA.md.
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
        /// <summary>The train is on its way: other marks over the picture step aside.</summary>
        public bool Passing => pass.Running;
        // The train is announced from this far, and its arrow points at it during the first seconds only.
        const float NearMeters = 35f, ArrowSeconds = 7f;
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

        /// <param name="placed">The campus is placed by the live camera.</param>
        /// <param name="unobstructed">Neither a sheet nor the signpost covers the camera. A pass under way goes on behind them.</param>
        public void Tick(Camera camera, PaseoEpoch epoch, bool placed, bool unobstructed, PaseoScreen layout)
        {
            CloseInView = false;
            if (camera != activeCamera)
            {
                if (occlusion != null) occlusion.SuspendForStreet(false);
                activeCamera = camera;
                occlusion = camera != null ? camera.GetComponent<PaseoOcclusion>() : null;
            }
            if (occlusion != null) occlusion.SuspendForStreet(epoch == PaseoEpoch.Y1950);
            if (campus == null || science == null || theology == null || camera == null || mark.Panel == null)
            {
                Reset();
                return;
            }
            var viewer = campus.InverseTransformPoint(camera.transform.position);
            float clearance = PaseoTrainPath.Clearance(viewer.x, viewer.z);
            bool available = placed && ARSession.state == ARSessionState.SessionTracking && epoch == PaseoEpoch.Y1950 &&
                science.IsShown && theology.IsShown && !science.EpochChanging && !theology.EpochChanging &&
                (isConfirmed == null || isConfirmed(science) && isConfirmed(theology)) && clearance >= 1.65f;
            bool inZone = PaseoTrainPass.InZone(viewer.x, viewer.z);

            var point = camera.WorldToViewportPoint(campus.TransformPoint(Target));
            var spot = PaseoTrainPass.Mark(point.x, point.y, point.z);
            var pixels = new Vector2((point.x - 0.5f) * camera.pixelWidth, (point.y - 0.5f) * camera.pixelHeight);
            float tolerance = pass.Progress > 0 ? PaseoTrainPass.KeepTolerance : PaseoTrainPass.AimTolerance;
            bool aimed = inZone && !spot.away && point.z > camera.nearClipPlane &&
                pixels.magnitude <= tolerance * Mathf.Min(camera.pixelWidth, camera.pixelHeight);
            pass.Tick(available, unobstructed && clearance <= NearMeters, aimed, Time.unscaledDeltaTime,
                epoch != PaseoEpoch.Y1950);

            if (available && unobstructed && inZone && pass.Ready)
                ShowMark(camera, spot, point.z, layout);
            else if (available && unobstructed && pass.Running && pass.Seconds < ArrowSeconds)
            {
                // It may come from behind the visitor: a light arrow says from where.
                float ahead = Mathf.Max(0f, pass.Rear + PaseoTrainPass.Centres[2]);
                float station = PaseoTrainPath.Station(ahead);
                var engine = PaseoTrainPath.Point(station);
                var seen = camera.WorldToViewportPoint(campus.TransformPoint(
                    new Vector3(engine.east, PaseoTrainPath.Elevation(station) + 1.8f, engine.north)));
                var where = PaseoTrainPass.Mark(seen.x, seen.y, seen.z);
                if (where.away) ShowMark(camera, where, seen.z, layout);
                else mark.Hide();
            }
            else mark.Hide();
            // Prepare the mesh and sound before they are needed.
            if (available && pass.Soon || pass.Running)
            {
                model ??= new PaseoTrainModel(campus);
                model.PrepareAudio();
            }
            if (pass.Running && pass.Presence > 0f)
                CloseInView = model.Move(pass.Rear, pass.Seconds, camera, pass.Presence);
            else model?.Hide();
        }

        void ShowMark(Camera camera, (float x, float y, bool away, float dx, float dy) spot, float depth, PaseoScreen layout)
        {
            Vector3 screen = camera.ViewportToScreenPoint(new Vector3(spot.x, spot.y, Mathf.Max(depth, 1f)));
            var panel = RuntimePanelUtils.ScreenToPanel(mark.Panel, new Vector2(screen.x, Screen.height - screen.y));
            // Viewport +Y points up, UI +Y points down. Correct for portrait and landscape.
            var arrow = new Vector2(spot.dx * camera.pixelWidth, -spot.dy * camera.pixelHeight).normalized;
            mark.Show(panel, pass.Progress, arrow, layout);
        }

        /// <summary>Everything off at once: the app is not on screen, or the performance lab runs its own train.</summary>
        public void Reset()
        {
            CloseInView = false;
            pass.Stop();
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
