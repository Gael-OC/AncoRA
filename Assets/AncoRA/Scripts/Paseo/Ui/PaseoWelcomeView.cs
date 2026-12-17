using System;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// Welcome screen (design v3, version D): white with level curves, the 5E logo and the name, two steps with a glyph,
    /// the note about the permissions, the start button and the UCN logo at the foot. Built in code (no UXML) so EditMode
    /// tests can build and read it without a panel. In landscape the curves and the UCN logo take the left column.
    /// </summary>
    public sealed class PaseoWelcomeView
    {
        public const string DefaultNote = "La app pedirá la cámara y la ubicación.";
        public const string ErrorNoteClass = "paseo-welcome__note--error";
        public const string UniversityName = "Universidad Católica del Norte";
        public const string UniversityCity = "Coquimbo";

        static readonly string[] Steps =
        {
            "Apunta la cámara a un edificio.",
            "Mira cómo era antes."
        };

        static readonly PaseoGlyphKind[] StepGlyphs = { PaseoGlyphKind.Viewfinder, PaseoGlyphKind.Clock };

        readonly Label note;

        public event Action Started;

        public VisualElement Root { get; }
        public bool Visible => !PaseoUiKit.IsHidden(Root);

        public PaseoWelcomeView()
        {
            Root = new VisualElement { name = "bienvenida" };
            Root.AddToClassList("paseo-welcome");

            // Level curves behind everything; the picture changes with the orientation (USS).
            var topo = new VisualElement { name = "bienvenida-fondo", pickingMode = PickingMode.Ignore };
            topo.AddToClassList("paseo-welcome__topo");
            Root.Add(topo);

            var content = new VisualElement { name = "bienvenida-contenido" };
            content.AddToClassList("paseo-welcome__content");
            Root.Add(content);

            // Name and subtitle: on top in portrait, over the curves on the left in landscape (USS).
            var head = new VisualElement { name = "bienvenida-cabecera" };
            head.AddToClassList("paseo-welcome__head");
            content.Add(head);
            var brand = new VisualElement { name = "bienvenida-marca" };
            brand.AddToClassList("paseo-welcome__brand");
            brand.Add(new PaseoLogo());
            var title = new VisualElement();
            title.AddToClassList("paseo-welcome__titlerow");
            title.Add(PaseoUiKit.Text("Anco", "paseo-welcome__title", strong: true));
            var accent = PaseoUiKit.Text("RA", "paseo-welcome__title", strong: true);
            accent.AddToClassList("paseo-welcome__title--accent");
            title.Add(accent);
            brand.Add(title);
            head.Add(brand);
            head.Add(PaseoUiKit.Text("Paseo por la Escuela de Ingeniería", "paseo-welcome__subtitle"));

            var main = new VisualElement { name = "bienvenida-principal" };
            main.AddToClassList("paseo-welcome__main");
            content.Add(main);

            // Only the steps scroll (a very small screen); the note and the button stay in view.
            var scroll = new ScrollView(ScrollViewMode.Vertical) { name = "bienvenida-scroll" };
            scroll.AddToClassList("paseo-welcome__scroll");
            scroll.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            scroll.verticalScrollerVisibility = ScrollerVisibility.Hidden;
            main.Add(scroll);

            var steps = new VisualElement { name = "bienvenida-pasos" };
            steps.AddToClassList("paseo-welcome__steps");
            for (int i = 0; i < Steps.Length; i++)
            {
                var step = new VisualElement();
                step.AddToClassList("paseo-step");
                var badge = new VisualElement();
                badge.AddToClassList("paseo-step__badge");
                badge.Add(new PaseoGlyph(StepGlyphs[i]));
                step.Add(badge);
                step.Add(PaseoUiKit.Text(Steps[i], "paseo-step__text", strong: true));
                steps.Add(step);
            }
            scroll.Add(steps);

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
        }

        public void PressStart() => Started?.Invoke();

        public void Show()
        {
            ShowMessage(DefaultNote);
            PaseoUiKit.SetHidden(Root, false);
        }

        public void Hide() => PaseoUiKit.SetHidden(Root, true);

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
        }

        /// <summary>Keeps the content inside the safe area while the curves still reach the edges (pixels of the panel).</summary>
        public void SetSafeInsets(float left, float top, float right, float bottom)
        {
            Root.style.paddingLeft = left;
            Root.style.paddingTop = top;
            Root.style.paddingRight = right;
            Root.style.paddingBottom = bottom;
        }
    }
}
