using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// Welcome screen (design «Fondeo», Docs/DISENO-INTERFAZ.md): the bay at night with the level curves of Coquimbo, light
    /// from the surface and bubbles; the brass anchor of the logo hanging large from its chain and swinging; the name, one
    /// sentence of what the app does, the note about the permissions, the start button and the UCN logo at the foot. Built
    /// in code (no UXML) so EditMode tests can build and read it without a panel. In landscape the anchor takes the left
    /// column.
    /// </summary>
    public sealed class PaseoWelcomeView
    {
        public const string DefaultNote = "La app pedirá la cámara y la ubicación.";
        public const string ErrorNoteClass = "paseo-welcome__note--error";
        public const string UniversityName = "Universidad Católica del Norte";
        public const string UniversityCity = "Coquimbo";
        public const string Title = "Suelta el ancla y mira el campus <color=#F2B705>como era antes.</color>";
        public const string Lead = "Apunta el teléfono a un edificio y baja el ancla para viajar en el tiempo.";
        public const float AnchorWidth = 188f;
        /// <summary>The longest the anchor takes to fall off the screen after «Comenzar» (the permission dialogs wait for it).</summary>
        public const float FallSeconds = 0.9f;
        const float LinkWidth = 24f;
        // Portrait: the anchor's top this far below the top of the safe area; landscape: centred in the left column.
        const float PortraitDrop = 76f;
        const float ShortPortraitDrop = 36f;
        const float ShortPortraitHeight = 760f;
        const float LandscapeColumn = 344f;

        static readonly Color[] Bay =
        {
            new Color32(13, 69, 104, 255),
            new Color32(11, 60, 93, 255),
            new Color32(8, 42, 66, 255),
            new Color32(6, 30, 49, 255)
        };

        readonly Label note;
        readonly VisualElement sea;
        readonly PaseoHangingAnchor anchor;
        readonly List<PaseoBubble> bubbles = new();
        readonly System.Random random = new(11);
        IVisualElementScheduledItem ticker;
        float time, lastTick = -1f, bubbleClock;
        float safeTop;
        // «Comenzar» lets the anchor go: it falls until the welcome closes, or comes back up if the camera is refused.
        bool falling;
        float fall, fallVelocity;

        public event Action Started;

        public VisualElement Root { get; }
        public bool Visible => !PaseoUiKit.IsHidden(Root);
        public PaseoHangingAnchor Anchor => anchor;

        public PaseoWelcomeView()
        {
            Root = new VisualElement { name = "bienvenida" };
            Root.AddToClassList("paseo-welcome");

            // The bay: colour, light shafts and bubbles drawn every frame, the level curves on top.
            sea = new VisualElement { name = "bienvenida-mar", pickingMode = PickingMode.Ignore };
            sea.AddToClassList("paseo-welcome__sea");
            sea.generateVisualContent += DrawSea;
            Root.Add(sea);
            var topo = new VisualElement { name = "bienvenida-fondo", pickingMode = PickingMode.Ignore };
            topo.AddToClassList("paseo-welcome__topo");
            Root.Add(topo);

            // The anchor hangs from the top edge of the screen, outside the safe area.
            anchor = new PaseoHangingAnchor(AnchorWidth, LinkWidth);
            anchor.AddToClassList("paseo-welcome__anchor");
            Root.Add(anchor);

            var content = new VisualElement { name = "bienvenida-contenido" };
            content.AddToClassList("paseo-welcome__content");
            Root.Add(content);

            var head = new VisualElement { name = "bienvenida-cabecera" };
            head.AddToClassList("paseo-welcome__head");
            content.Add(head);
            var brand = new VisualElement { name = "bienvenida-marca" };
            brand.AddToClassList("paseo-welcome__brand");
            var logo = new PaseoLogo { Color = new Color32(242, 183, 5, 255) };
            brand.Add(logo);
            brand.Add(PaseoUiKit.Text("AncoRA", "paseo-welcome__kicker", strong: true));
            head.Add(brand);

            var main = new VisualElement { name = "bienvenida-principal" };
            main.AddToClassList("paseo-welcome__main");
            content.Add(main);
            var title = PaseoUiKit.Text(Title, "paseo-welcome__title", strong: true);
            title.name = "bienvenida-titulo";
            title.enableRichText = true;
            main.Add(title);
            var lead = PaseoUiKit.Text(Lead, "paseo-welcome__subtitle");
            lead.name = "bienvenida-texto";
            main.Add(lead);
            var spacer = new VisualElement();
            spacer.AddToClassList("paseo-welcome__spacer");
            main.Add(spacer);
            note = PaseoUiKit.Text(DefaultNote, "paseo-welcome__note");
            note.name = "bienvenida-nota";
            main.Add(note);
            var start = new Button(PressStart) { name = "comenzar", text = "Comenzar" };
            start.AddToClassList("paseo-button");
            start.AddToClassList("paseo-button--primary");
            start.AddToClassList(PaseoUiKit.StrongClass);
            main.Add(start);

            var footer = new VisualElement { name = "bienvenida-pie" };
            footer.AddToClassList("paseo-welcome__footer");
            var ucn = new VisualElement { name = "ucn-logo", pickingMode = PickingMode.Ignore };
            ucn.AddToClassList("paseo-welcome__ucn");
            footer.Add(ucn);
            var university = new VisualElement();
            university.AddToClassList("paseo-welcome__university");
            var universityName = PaseoUiKit.Text(UniversityName, "paseo-welcome__university-name", strong: true);
            universityName.name = "ucn-nombre";
            university.Add(universityName);
            var universityCity = PaseoUiKit.Text(UniversityCity, "paseo-welcome__university-city");
            universityCity.name = "ucn-ciudad";
            university.Add(universityCity);
            footer.Add(university);
            content.Add(footer);

            Root.RegisterCallback<GeometryChangedEvent>(_ => Pose());
            Root.RegisterCallback<AttachToPanelEvent>(_ =>
            {
                lastTick = -1f;
                ticker ??= Root.schedule.Execute(Tick).Every(16);
                ticker.Resume();
            });
            Root.RegisterCallback<DetachFromPanelEvent>(_ => ticker?.Pause());
            Pose();
        }

        public void PressStart()
        {
            if (!falling)
                fallVelocity = Mathf.Max(fallVelocity, 260f);
            falling = true;
            Started?.Invoke();
        }

        /// <summary>The falling anchor has left the screen.</summary>
        public bool AnchorGone => falling && Root.layout.height > 0f && fall > Root.layout.height;

        /// <summary>The anchor is falling after «Comenzar» (it stops when the welcome closes or shows an error).</summary>
        public bool Falling => falling;

        public void Show()
        {
            ShowMessage(DefaultNote);
            Raise();
            fall = 0f;
            PaseoUiKit.SetHidden(Root, false);
        }

        public void Hide() => PaseoUiKit.SetHidden(Root, true);

        void Raise()
        {
            falling = false;
            fallVelocity = Mathf.Min(fallVelocity, 0f);
        }

        /// <summary>A plain message in the note (for example «Responde los permisos…»).</summary>
        public void ShowMessage(string message)
        {
            note.text = message;
            note.RemoveFromClassList(ErrorNoteClass);
        }

        /// <summary>A message that needs attention (camera denied): the note goes red and the way out stays in its text.</summary>
        public void ShowError(string message)
        {
            note.text = message;
            note.AddToClassList(ErrorNoteClass);
            Raise();
        }

        /// <summary>Keeps the content inside the safe area while the sea still reaches the edges (pixels of the panel).</summary>
        public void SetSafeInsets(float left, float top, float right, float bottom)
        {
            Root.style.paddingLeft = left;
            Root.style.paddingTop = top;
            Root.style.paddingRight = right;
            Root.style.paddingBottom = bottom;
            safeTop = top;
            Pose();
        }

        void Tick()
        {
            if (!Visible)
            {
                lastTick = -1f;
                return;
            }
            float now = Time.realtimeSinceStartup;
            float dt = lastTick < 0f ? 0f : Mathf.Min(0.05f, now - lastTick);
            lastTick = now;
            Step(dt);
        }

        /// <summary>Advances the swing, the light and the bubbles by <paramref name="dt"/> seconds.</summary>
        public void Step(float dt)
        {
            time += dt;
            bubbleClock += dt;
            if (falling)
            {
                fallVelocity += 2000f * dt;
                fall += fallVelocity * dt;
            }
            else
            {
                // Back up with a little bounce.
                fall = PaseoFondeo.Spring(fall, 0f, ref fallVelocity, dt, 60f, 0.45f);
            }
            float width = Root.layout.width;
            if (bubbleClock > (falling ? 0.05f : 0.3f) && width > 0f)
            {
                bubbleClock = 0f;
                // From under the anchor's arms, drifting up past the chain.
                var middle = AnchorMiddle(width);
                float x = middle.x + ((float)random.NextDouble() - 0.5f) * AnchorWidth * 0.7f;
                float y = middle.y + anchor.AnchorHeight * 0.3f;
                bubbles.Add(new PaseoBubble { Position = new Vector2(x, y), Radius = 1.5f + (float)random.NextDouble() * 2.5f,
                    Speed = 26f + (float)random.NextDouble() * 30f, Phase = (float)random.NextDouble() * 6.28f });
            }
            for (int i = bubbles.Count - 1; i >= 0; i--)
            {
                var b = bubbles[i];
                b.Position.y -= b.Speed * dt;
                if (b.Position.y < 0f || bubbles.Count > 30)
                    bubbles.RemoveAt(i);
                else
                    bubbles[i] = b;
            }
            Pose();
            sea.MarkDirtyRepaint();
        }

        bool Landscape => Root.ClassListContains("paseo--landscape") || (Root.parent != null && Root.parent.ClassListContains("paseo--landscape"));

        float AnchorCentreX(float width) => Landscape ? Root.resolvedStyle.paddingLeft + LandscapeColumn * 0.5f : width * 0.5f;

        void Pose()
        {
            float width = Root.layout.width;
            float height = Root.layout.height;
            if (float.IsNaN(width) || width <= 0f)
                return;
            bool shortPortrait = !Landscape && height > 0f && height < ShortPortraitHeight;
            Root.EnableInClassList("paseo-welcome--short", shortPortrait);
            float drop = Landscape
                ? Mathf.Max(safeTop + 24f, (height - anchor.AnchorHeight) * 0.5f - 10f)
                : safeTop + (shortPortrait ? ShortPortraitDrop : PortraitDrop);
            anchor.style.left = AnchorCentreX(width) - AnchorWidth * 0.5f;
            // Like an anchor hanging from a boat on the swell: the chain swings from its hook, the anchor turns a little
            // behind it on its ring, and the whole rises and sinks slowly.
            float swell = Mathf.Sin(time * 2f * Mathf.PI / 5.5f) * 10f + Mathf.Sin(time * 2f * Mathf.PI / 2.3f) * 2.5f;
            float swing = Mathf.Sin(time * 2f * Mathf.PI / 4.2f) * 3.4f;
            anchor.SetSwing(swing);
            anchor.Set(drop + swell + fall, PaseoFondeo.Sway(time + 0.6f, 5f) - swing * 0.5f);
        }

        // The middle of the anchor in the welcome's points (for its light and its bubbles).
        Vector2 AnchorMiddle(float width) => new Vector2(AnchorCentreX(width), 0f) + anchor.AnchorMiddleFromHook();

        void DrawSea(MeshGenerationContext context)
        {
            var rect = sea.contentRect;
            if (!(rect.width > 0f))
                return;
            PaseoSeaDraw.Ramp(context, rect, Bay, 1f, 0f, 0f, 24f);
            float cx = AnchorCentreX(rect.width);
            float sway = Mathf.Sin(time * 0.3f) * 18f;
            PaseoSeaDraw.Shaft(context, cx - 70f + sway, 0f, 120f, rect.height * 0.62f, 60f, new Color(1f, 1f, 1f, 0.13f));
            PaseoSeaDraw.Shaft(context, cx + 70f - sway * 0.7f, 0f, 46f, rect.height * 0.45f, 30f, new Color(1f, 1f, 1f, 0.08f));
            PaseoSeaDraw.Shaft(context, cx - 150f - sway * 0.5f, 0f, 30f, rect.height * 0.35f, 24f, new Color(1f, 1f, 1f, 0.06f));
            // A warm light around the anchor, so the brass stands out from the sea; it breathes slowly.
            var middle = AnchorMiddle(rect.width);
            float breathe = 0.85f + 0.15f * Mathf.Sin(time * 1.3f);
            PaseoSeaDraw.Glow(context, middle, AnchorWidth * 1.15f, new Color(0.98f, 0.82f, 0.45f, 0.2f * breathe));
            PaseoSeaDraw.Glow(context, middle, AnchorWidth * 0.6f, new Color(1f, 0.92f, 0.7f, 0.14f * breathe));
            PaseoSeaDraw.Bubbles(context.painter2D, bubbles, time, 0.9f);
        }
    }
}
