using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The Fondeo era control (Docs/DISENO-INTERFAZ.md, «Fondeo»): a drawer on the right edge of the camera. Closed, only
    /// a tab shows (a small anchor and the year on show); a tap or a swipe on it slides out a column of water with one mark
    /// per era, today at the surface and 1950 on the sand, and the brass anchor of the logo hanging from its chain.
    /// Dragging the anchor (or anywhere in the water) down goes back in time; letting go sends it with a spring to the
    /// nearest era. A tap on a year does the same. It sways on its chain, leans while it moves, lets out bubbles and rings
    /// once when it settles; then the drawer closes by itself. A tap outside it closes it too.
    /// </summary>
    public sealed class PaseoAnchorGauge
    {
        public const float WaterWidth = 64f;
        public const float LabelsWidth = 76f;
        public const float AnchorWidth = 56f;
        public const float LinkWidth = 14f;
        public const string MarkClass = "paseo-gauge__mark";
        public const string MarkOnClass = "paseo-gauge__mark--on";
        public const string IdleClass = "paseo-gauge--idle";
        public const string OpenClass = "paseo-gauge--open";
        public const string InviteClass = "paseo-gauge__tab--invite";

        const float SurfaceMark = 44f;
        // The year labels are 44 points tall (an easier tap) around a 19-point text.
        const float MarkHeight = 44f;
        // The oldest era sits on the sand: the anchor comes to rest in it at the bottom of the screen, and the scale
        // takes the whole height (portrait or landscape).
        const float FloorGap = PaseoWater.SandHeight * 0.78f;
        // The drawer closes this long after the anchor settles on a chosen era, or after this long untouched.
        const float CloseAfterChoice = 1.1f;
        const float CloseWhenIdle = 7f;
        // A finger that moves this far left on the tab opens the drawer (a tap opens it too).
        const float SwipeOpen = 12f;
        const float GrabReach = 48f;
        const float RingSeconds = 0.8f;
        // The water while there is nothing to travel: still there, a little paler.
        const float DimAlpha = 0.7f;
        const float TeaseDelay = 0.5f;
        const float TeaseSeconds = TeaseDelay + 1.4f;
        const float TeaseDepth = 0.05f;

        readonly VisualElement drawer;
        readonly VisualElement catcher;
        readonly VisualElement tab;
        readonly Label tabYear;
        readonly VisualElement shade;
        readonly PaseoWater water;
        readonly PaseoHangingAnchor anchor;
        readonly VisualElement ring;
        readonly Dictionary<PaseoEpoch, Label> marks = new();
        readonly List<PaseoBubble> bubbles;
        readonly System.Random random = new(5);
        IVisualElementScheduledItem ticker;

        PaseoEpoch epoch = PaseoEpochs.Default;
        bool interactive = true;
        bool open;
        bool laidOut;
        float insetTop, insetBottom;
        float idleClock, closeClock = -1f;
        float tabDownX = float.NaN;
        bool dragging;
        bool settlePending;
        float depth, velocity, target;
        float grabOffset;
        float tilt, tiltVelocity;
        float alpha = DimAlpha;
        float time, lastTick = -1f;
        float ringAge = -1f;
        float trailClock, ambientClock;
        int shownYear = -1;
        // When a building is first located the anchor dips twice, to show that it moves.
        float teaseAge = -1f;
        PaseoEpoch marked = PaseoEpochs.Default;
        float inviteAge = -1f;

        /// <summary>The anchor was let go nearer another era, or a year was tapped.</summary>
        public event Action<PaseoEpoch> EpochRequested;
        /// <summary>The year under the anchor changed (a counter while it moves, the era once it settles).</summary>
        public event Action<int> YearChanged;
        /// <summary>The anchor passed an era mark while dragged (a light tick).</summary>
        public event Action MarkPassed;
        /// <summary>The drawer came out (true) or went away (false).</summary>
        public event Action<bool> OpenChanged;
        /// <summary>The anchor came to rest on an era (a firm tick).</summary>
        public event Action Anchored;

        public VisualElement Root { get; }
        public PaseoEpoch Epoch => epoch;
        public bool Interactive => interactive;
        /// <summary>The water column is out (the tab is in while it is).</summary>
        public bool IsOpen => open;
        public VisualElement Tab => tab;
        public bool Dragging => dragging;
        /// <summary>0 at the surface to 1 on the sand.</summary>
        public float Depth => depth;
        public float TargetDepth => target;
        public PaseoHangingAnchor Anchor => anchor;
        public PaseoWater Water => water;

        public PaseoAnchorGauge()
        {
            Root = new VisualElement { name = "fondeo", pickingMode = PickingMode.Ignore };
            Root.AddToClassList("paseo-gauge");

            // While the drawer is out, a tap anywhere else puts it away (and does nothing else).
            catcher = new VisualElement { name = "fondeo-fuera" };
            catcher.AddToClassList("paseo-gauge__catcher");
            catcher.RegisterCallback<PointerDownEvent>(e =>
            {
                Close();
                e.StopPropagation();
            });
            Root.Add(catcher);

            drawer = new VisualElement { name = "fondeo-cajon", pickingMode = PickingMode.Ignore };
            drawer.AddToClassList("paseo-gauge__drawer");
            Root.Add(drawer);

            // Behind the years: a shade with an irregular, moving edge instead of a dark box.
            shade = new VisualElement { name = "fondeo-sombra", pickingMode = PickingMode.Ignore };
            shade.AddToClassList("paseo-gauge__shade");
            shade.generateVisualContent += context =>
                PaseoSeaDraw.Fade(context, shade.contentRect, new Color(0.016f, 0.08f, 0.13f, 0.72f), time);
            drawer.Add(shade);

            water = new PaseoWater { pickingMode = PickingMode.Position };
            water.AddToClassList("paseo-gauge__water");
            bubbles = water.Bubbles;
            drawer.Add(water);

            foreach (var era in PaseoFondeo.TopDown)
            {
                var label = PaseoUiKit.Text(PaseoEpochs.Label(era), MarkClass, strong: true);
                label.name = $"fondeo-{PaseoEpochs.Key(era)}";
                var chosen = era;
                label.RegisterCallback<PointerDownEvent>(_ => PressMark(chosen));
                marks[era] = label;
                drawer.Add(label);
            }

            ring = new VisualElement { name = "fondeo-anillo", pickingMode = PickingMode.Ignore };
            ring.AddToClassList("paseo-gauge__ring");
            ring.style.opacity = 0f;
            drawer.Add(ring);

            anchor = new PaseoHangingAnchor(AnchorWidth, LinkWidth);
            anchor.style.left = LabelsWidth + (WaterWidth - AnchorWidth) * 0.5f;
            drawer.Add(anchor);

            // Closed: a tab on the edge with a small anchor and the year on show.
            tab = new VisualElement { name = "fondeo-pestana" };
            tab.AddToClassList("paseo-gauge__tab");
            var tabAnchor = new VisualElement { name = "fondeo-pestana-ancla", pickingMode = PickingMode.Ignore };
            tabAnchor.AddToClassList("paseo-gauge__tab-anchor");
            tabAnchor.AddToClassList("paseo-anchor__image");
            tab.Add(tabAnchor);
            tabYear = PaseoUiKit.Text(PaseoEpochs.Label(epoch), "paseo-gauge__tab-year", strong: true);
            tabYear.name = "fondeo-pestana-anio";
            tabYear.pickingMode = PickingMode.Ignore;
            tab.Add(tabYear);
            tab.RegisterCallback<PointerDownEvent>(e =>
            {
                tabDownX = e.position.x;
                tab.CapturePointer(e.pointerId);
                e.StopPropagation();
            });
            tab.RegisterCallback<PointerMoveEvent>(e =>
            {
                if (!float.IsNaN(tabDownX) && tabDownX - e.position.x > SwipeOpen)
                {
                    tabDownX = float.NaN;
                    Open();
                }
            });
            tab.RegisterCallback<PointerUpEvent>(e =>
            {
                if (tab.HasPointerCapture(e.pointerId))
                    tab.ReleasePointer(e.pointerId);
                if (float.IsNaN(tabDownX))
                    return;
                tabDownX = float.NaN;
                Open();
            });
            Root.Add(tab);

            water.RegisterCallback<PointerDownEvent>(OnPointerDown);
            water.RegisterCallback<PointerMoveEvent>(OnPointerMove);
            water.RegisterCallback<PointerUpEvent>(OnPointerUp);
            water.RegisterCallback<PointerCaptureOutEvent>(_ => Release());
            water.RegisterCallback<GeometryChangedEvent>(_ => Layout());
            Root.RegisterCallback<AttachToPanelEvent>(_ => StartTicking());
            Root.RegisterCallback<DetachFromPanelEvent>(_ => ticker?.Pause());

            depth = target = PaseoFondeo.Depth(epoch);
            ApplyInteractive();
            ApplyOpen();
            ApplyMarks();
        }

        /// <summary>Slides the water column out (a tap or a swipe on the tab).</summary>
        public void Open()
        {
            if (open || !interactive)
                return;
            open = true;
            idleClock = 0f;
            closeClock = -1f;
            inviteAge = -1f;
            // The anchor dips twice once it is out, to show that it moves.
            teaseAge = 0f;
            ApplyOpen();
        }

        /// <summary>Puts the water column away; the anchor is let go first if a finger still has it.</summary>
        public void Close()
        {
            if (!open)
                return;
            if (dragging)
                Release();
            open = false;
            closeClock = -1f;
            ApplyOpen();
        }

        /// <summary>
        /// The safe area in the panel's points: the water reaches the edges of the screen, but the surface mark and the
        /// tab stay clear of the status bar and the oldest era clear of the navigation bar.
        /// </summary>
        public void SetInsets(float top, float bottom)
        {
            insetTop = Mathf.Max(0f, top);
            insetBottom = Mathf.Max(0f, bottom);
            Layout();
        }

        /// <summary>A building was just located: the tab nudges out twice to say the past is there.</summary>
        public void Invite()
        {
            if (!open && interactive)
                inviteAge = 0f;
        }

        /// <summary>The era on show: the anchor goes to its mark (at once before the first layout).</summary>
        public void SetEpoch(PaseoEpoch value)
        {
            epoch = value;
            if (!dragging && !settlePending)
                tabYear.text = PaseoEpochs.Label(value);
            if (!dragging)
            {
                marked = value;
                ApplyMarks();
            }
            if (dragging)
                return;
            target = PaseoFondeo.Depth(value);
            if (!laidOut)
            {
                depth = target;
                velocity = 0f;
                return;
            }
            settlePending = true;
        }

        /// <summary>The eras are on offer (the recorder has none): otherwise the drawer closes and the tab dims.</summary>
        public void SetInteractive(bool value)
        {
            if (interactive == value)
                return;
            interactive = value;
            if (!value)
                Close();
            ApplyInteractive();
        }

        /// <summary>The building was lost: the anchor drags on the bottom and swings back.</summary>
        public void Drag()
        {
            tiltVelocity -= 320f;
            for (int i = 0; i < 6; i++)
                Bubble(AnchorCentre() + new Vector2((float)random.NextDouble() * 16f - 8f, 10f), 1f);
        }

        /// <summary>A tap on a year label (also what accessibility would call): settle on that era.</summary>
        public void PressMark(PaseoEpoch era)
        {
            if (!interactive)
                return;
            target = PaseoFondeo.Depth(era);
            settlePending = true;
            closeClock = 0f;
            idleClock = 0f;
            if (era != epoch)
                EpochRequested?.Invoke(era);
        }

        /// <summary>
        /// Holds the anchor at <paramref name="at"/> (0..1) as if a finger had it there, or lets it go when
        /// <paramref name="held"/> is false. For the PNG preview and the tests, which have no pointer.
        /// </summary>
        public void Hold(float at, bool held = true)
        {
            if (held)
            {
                dragging = true;
                depth = target = Mathf.Clamp01(at);
                velocity = 0f;
                return;
            }
            Release();
        }

        // ---- Pointer ----

        void OnPointerDown(PointerDownEvent e)
        {
            if (!interactive || !laidOut || !open)
                return;
            float anchorY = water.YOf(depth);
            float y = e.localPosition.y;
            // Grabbed on the anchor: keep the finger where it took it. Elsewhere in the water: the anchor comes to the finger.
            grabOffset = Mathf.Abs(y - anchorY) <= GrabReach ? anchorY - y : 0f;
            dragging = true;
            target = water.DepthOf(y + grabOffset);
            water.CapturePointer(e.pointerId);
            e.StopPropagation();
        }

        void OnPointerMove(PointerMoveEvent e)
        {
            if (!dragging || !water.HasPointerCapture(e.pointerId))
                return;
            target = water.DepthOf(e.localPosition.y + grabOffset);
        }

        void OnPointerUp(PointerUpEvent e)
        {
            if (!dragging)
                return;
            if (water.HasPointerCapture(e.pointerId))
                water.ReleasePointer(e.pointerId);
            Release();
        }

        void Release()
        {
            if (!dragging)
                return;
            dragging = false;
            var era = PaseoFondeo.Nearest(target);
            target = PaseoFondeo.Depth(era);
            settlePending = true;
            closeClock = 0f;
            idleClock = 0f;
            if (era != epoch)
                EpochRequested?.Invoke(era);
        }

        // ---- Animation ----

        void StartTicking()
        {
            lastTick = -1f;
            ticker ??= Root.schedule.Execute(Tick).Every(16);
            ticker.Resume();
        }

        void Tick()
        {
            if (PaseoUiKit.IsHidden(Root))
            {
                lastTick = -1f;
                return;
            }
            float now = UnityEngine.Time.realtimeSinceStartup;
            float dt = lastTick < 0f ? 0f : Mathf.Min(0.05f, now - lastTick);
            lastTick = now;
            Step(dt);
        }

        /// <summary>Advances the animation by <paramref name="dt"/> seconds (the panel calls it every frame).</summary>
        public void Step(float dt)
        {
            time += dt;
            float before = depth;
            // Under the finger it follows fast; let go it settles with the gentler spring of the design.
            depth = dragging
                ? PaseoFondeo.Spring(depth, target, ref velocity, dt, 800f, 0.9f)
                : PaseoFondeo.Spring(depth, target, ref velocity, dt);
            depth = Mathf.Clamp(depth, -0.04f, 1.02f);
            if (dragging && PaseoFondeo.MarksCrossed(before, depth) > 0)
                MarkPassed?.Invoke();

            float span = Mathf.Max(1f, water.ScaleBottom - water.ScaleTop);
            float speed = velocity * span;
            // The lean follows the speed through a soft, swinging spring: it keeps swinging a little after a stop.
            tilt = PaseoFondeo.Spring(tilt, PaseoFondeo.Lean(speed), ref tiltVelocity, dt, 55f, 0.3f);

            alpha = Mathf.MoveTowards(alpha, interactive ? 1f : DimAlpha, dt * 1.6f);
            water.Alpha = alpha;
            water.Time = time;

            Bubbles(dt, speed);
            Ring(dt);
            Invitation(dt);

            if (settlePending && !dragging && Mathf.Abs(depth - target) < 0.004f && Mathf.Abs(velocity) < 0.06f)
            {
                settlePending = false;
                ringAge = 0f;
                if (interactive)
                    Anchored?.Invoke();
            }
            water.ActiveDepth = interactive && !dragging && !settlePending ? PaseoFondeo.Depth(epoch) : -1f;
            // While it moves, the year it would settle on lights up.
            var next = dragging ? PaseoFondeo.Nearest(depth) : epoch;
            if (next != marked)
            {
                marked = next;
                ApplyMarks();
            }
            if (teaseAge >= 0f)
            {
                teaseAge += dt;
                if (teaseAge > TeaseSeconds || dragging)
                    teaseAge = -1f;
            }
            // Put away once the choice has settled, or when nobody touched it for a while.
            if (open)
            {
                idleClock = dragging ? 0f : idleClock + dt;
                if (closeClock >= 0f && !dragging && !settlePending)
                    closeClock += dt;
                if (closeClock > CloseAfterChoice || idleClock > CloseWhenIdle)
                    Close();
            }

            int year = PaseoFondeo.YearAt(depth);
            if (dragging || settlePending)
            {
                if (year != shownYear)
                {
                    shownYear = year;
                    TabYear(year);
                    YearChanged?.Invoke(year);
                }
            }
            else if (shownYear != PaseoFondeo.Year(epoch))
            {
                shownYear = PaseoFondeo.Year(epoch);
                TabYear(shownYear);
                YearChanged?.Invoke(shownYear);
            }

            ApplyPose();
            // Off screen the water needs no new frame (the tab is plain elements).
            if (open || settlePending || dragging)
            {
                water.MarkDirtyRepaint();
                shade.MarkDirtyRepaint();
            }
        }

        // The tab slides out a little and back, twice, after a building is located.
        void Invitation(float dt)
        {
            if (inviteAge < 0f)
                return;
            inviteAge += dt;
            float t = inviteAge - TeaseDelay;
            float nudge = t <= 0f ? 0f : Mathf.Abs(Mathf.Sin(Mathf.Clamp01(t / (TeaseSeconds - TeaseDelay)) * Mathf.PI * 2f)) * 14f;
            tab.style.translate = new Translate(-nudge, 0f);
            tab.EnableInClassList(InviteClass, inviteAge < TeaseSeconds);
            if (inviteAge > TeaseSeconds)
            {
                inviteAge = -1f;
                tab.style.translate = StyleKeyword.Null;
            }
        }

        void TabYear(int year) =>
            tabYear.text = year == PaseoFondeo.TodayYear ? PaseoEpochs.Label(PaseoEpoch.Actualidad) : year.ToString();

        void Bubbles(float dt, float speed)
        {
            trailClock += dt;
            ambientClock += dt;
            if (Mathf.Abs(speed) > 70f && trailClock > 0.07f)
            {
                trailClock = 0f;
                Bubble(AnchorCentre() + new Vector2((float)random.NextDouble() * 20f - 10f, 6f), 1f);
            }
            if (ambientClock > 1.9f && laidOut)
            {
                ambientClock = 0f;
                float x = WaterWidth * (0.3f + 0.5f * (float)random.NextDouble());
                Bubble(new Vector2(x, water.contentRect.height - PaseoWater.SandHeight * 0.6f), 0.8f);
            }
            for (int i = bubbles.Count - 1; i >= 0; i--)
            {
                var b = bubbles[i];
                b.Position.y -= b.Speed * dt;
                if (b.Position.y < 6f)
                    bubbles.RemoveAt(i);
                else
                    bubbles[i] = b;
            }
        }

        void Bubble(Vector2 at, float size)
        {
            if (bubbles.Count > 40)
                return;
            bubbles.Add(new PaseoBubble
            {
                Position = at,
                Radius = (1f + (float)random.NextDouble() * 1.8f) * size,
                Speed = 34f + (float)random.NextDouble() * 40f,
                Phase = (float)random.NextDouble() * 6.28f
            });
        }

        // The anchor's crown in the water's points.
        Vector2 AnchorCentre() =>
            new(WaterWidth * 0.5f, water.YOf(depth) + anchor.AnchorHeight * (0.85f - PaseoHangingAnchor.StockY));

        void Ring(float dt)
        {
            if (ringAge < 0f)
                return;
            ringAge += dt;
            float t = Mathf.Clamp01(ringAge / RingSeconds);
            float scale = Mathf.Lerp(0.45f, 1.7f, 1f - (1f - t) * (1f - t));
            ring.style.scale = new Scale(new Vector3(scale, scale, 1f));
            ring.style.opacity = interactive ? 1f - t : 0f;
            ring.style.top = water.YOf(depth) - 32f;
            if (t >= 1f)
                ringAge = -1f;
        }

        void Layout()
        {
            float height = water.contentRect.height;
            if (!(height > 0f))
                return;
            water.ScaleTop = insetTop + SurfaceMark;
            water.ScaleBottom = Mathf.Max(water.ScaleTop + 120f, height - insetBottom * 0.5f - FloorGap);
            foreach (var pair in marks)
                pair.Value.style.top = water.YOf(PaseoFondeo.Depth(pair.Key)) - MarkHeight * 0.5f;
            laidOut = true;
            ApplyPose();
            water.MarkDirtyRepaint();
        }

        void ApplyPose()
        {
            if (!laidOut)
                return;
            // A little bob while it waits at a dim water.
            float bob = interactive ? 0f : Mathf.Sin(time * 1.4f) * 2f;
            float drop = water.YOf(depth + Tease()) - anchor.AnchorHeight * PaseoHangingAnchor.StockY + bob;
            anchor.Set(drop, tilt + PaseoFondeo.Sway(time, interactive ? 2.4f : 1.4f));
            water.Light = new Vector2(WaterWidth * 0.5f + PaseoWater.WaveAmplitude * 0.5f, drop + anchor.AnchorHeight * 0.55f);
        }

        // Two soft dips down and back (never above today), half a second after the building is located.
        float Tease()
        {
            float t = teaseAge - TeaseDelay;
            if (teaseAge < 0f || t < 0f)
                return 0f;
            float pulse = Mathf.Sin(Mathf.Clamp01(t / (TeaseSeconds - TeaseDelay)) * Mathf.PI * 2f);
            return Mathf.Abs(pulse) * TeaseDepth * (depth > 0.9f ? -1f : 1f);
        }

        void ApplyInteractive()
        {
            Root.EnableInClassList(IdleClass, !interactive);
            foreach (var label in marks.Values)
                label.pickingMode = interactive ? PickingMode.Position : PickingMode.Ignore;
        }

        void ApplyOpen()
        {
            bool changed = Root.ClassListContains(OpenClass) != open;
            Root.EnableInClassList(OpenClass, open);
            if (changed)
                OpenChanged?.Invoke(open);
            PaseoUiKit.SetHidden(catcher, !open);
            tab.pickingMode = open ? PickingMode.Ignore : PickingMode.Position;
            if (open)
            {
                inviteAge = -1f;
                tab.style.translate = StyleKeyword.Null;
                tab.RemoveFromClassList(InviteClass);
            }
        }

        void ApplyMarks()
        {
            foreach (var pair in marks)
                pair.Value.EnableInClassList(MarkOnClass, pair.Key == marked);
        }
    }
}
