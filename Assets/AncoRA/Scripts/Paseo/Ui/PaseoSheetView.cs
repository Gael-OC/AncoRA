using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    public enum PaseoSheetKind
    {
        None,
        Help,
        History,
        Map,
        Leave
    }

    /// <summary>
    /// The cream sheets over the camera: help, the history of a building, where to look, and the question before leaving.
    /// Upright they rise from the bottom; lying down they stand on the right; on a tablet they are centred cards. Built in
    /// code so EditMode tests can read it without a panel; it starts closed.
    /// </summary>
    public sealed class PaseoSheetView
    {
        public const string HelpTitle = "Cómo usar AncoRA";
        public const string HelpTip = "Funciona mejor de día,\na unos 15 a 50 metros.";
        public const string IllustrativeNote = "Las vistas del pasado son\nrecreaciones ilustrativas.";

        public static readonly string[] Steps =
        {
            "Apunta el teléfono a un edificio\ndesde la vereda.",
            "Espera a que aparezca\nsu nombre abajo.",
            "Toca el nombre y elige un año."
        };

        public event Action MapRequested;
        public event Action Closed;
        public event Action ExitRequested;

        public VisualElement Root { get; }
        public PaseoSheetKind Kind { get; private set; }
        public bool IsOpen => Kind != PaseoSheetKind.None;
        public string Heading { get; private set; } = "";

        PaseoScreen screen = new(390, 844, 0, 30, 0, 14);
        (string name, string year, string text, Texture2D photo) info;
        IReadOnlyList<PaseoPlan.Block> plan = Array.Empty<PaseoPlan.Block>();

        public PaseoSheetView()
        {
            Root = PaseoUiKit.Box("fill scrim", "hoja", blocks: true);
            // A tap on the dark area closes it; a tap on the sheet does not (its target is not the scrim).
            Root.RegisterCallback<PointerDownEvent>(e =>
            {
                if (e.target == Root)
                    Close();
            });
            PaseoUiKit.Fades(Root);
            Root.AddToClassList("fx-fade");
            PaseoUiKit.SetHidden(Root, true);
        }

        public void Arrange(PaseoScreen next)
        {
            screen = next;
            if (IsOpen)
                Build();
        }

        public void ShowHelp() => Open(PaseoSheetKind.Help);

        /// <summary>A blank year or a missing photo leaves no empty place.</summary>
        public void ShowHistory(string name, string builtYear, string text, Texture2D photo)
        {
            info = (name, builtYear, text, photo);
            Open(PaseoSheetKind.History);
        }

        public void ShowMap(IReadOnlyList<PaseoPlan.Block> buildings)
        {
            plan = buildings;
            Open(PaseoSheetKind.Map);
        }

        public void ShowLeave() => Open(PaseoSheetKind.Leave);

        public void Close()
        {
            if (!IsOpen)
                return;
            Kind = PaseoSheetKind.None;
            PaseoUiKit.SetHidden(Root, true);
            if (!PaseoUiKit.Animate)
                Root.Clear();
            else
                // What was on it stays while it fades out.
                Root.schedule.Execute(() =>
                {
                    if (!IsOpen)
                        Root.Clear();
                }).StartingIn(PaseoUiKit.LeaveMs);
            Closed?.Invoke();
        }

        void Open(PaseoSheetKind kind)
        {
            bool entering = Kind != kind;
            Kind = kind;
            PaseoUiKit.SetHidden(Root, false);
            Build();
            // Rearranging an open sheet does not move it; opening one does.
            if (entering)
                PaseoUiKit.Enter(Root.Q("papel") ?? Root.Q("salir"));
        }

        void Build()
        {
            Root.Clear();
            var s = screen;
            switch (Kind)
            {
                case PaseoSheetKind.Help: BuildHelp(s); break;
                case PaseoSheetKind.History: BuildHistory(s); break;
                case PaseoSheetKind.Map: BuildMap(s); break;
                case PaseoSheetKind.Leave: BuildLeave(s); break;
            }
        }

        // Height of a sheet standing beside the picture (lying down).
        float room;

        // The sheet's frame: blue enamel heading with its close button, a scrolling body and a footer that never scrolls.
        (ScrollView body, VisualElement footer) Paper(PaseoScreen s, string title, float wide = 0f)
        {
            Heading = title;
            var sheet = PaseoUiKit.Box("paper", "papel", blocks: true);
            VisualElement place = Root;
            if (s.Tablet)
            {
                float w = Mathf.Min(wide > 0f ? wide : 560f, s.Width - 64f);
                sheet.AddToClassList("paper--card");
                sheet.style.width = w;
                sheet.style.maxHeight = s.Height - s.EdgeTop - s.EdgeBottom - 24f;
                Root.AddToClassList("scrim--centred");
            }
            else
            {
                Root.RemoveFromClassList("scrim--centred");
                if (s.Land)
                {
                    float w = Mathf.Min(wide > 0f ? wide : 440f, s.Width * (wide > 0f ? 0.82f : 0.62f));
                    float above = Mathf.Max(s.Top + 6f, 12f), below = Mathf.Max(s.Bottom + 8f, 14f);
                    room = s.Height - above - below;
                    // As tall as what it says, in the middle of the height; a sheet as wide as the plan, in the middle.
                    place = PaseoUiKit.Box("paper-side");
                    PaseoUiKit.Place(place, top: above, bottom: below, width: w,
                        left: wide > 0f ? (s.Width - w) * 0.5f : null,
                        right: wide > 0f ? null : Mathf.Max(s.Right + 8f, 14f));
                    Root.Add(place);
                    sheet.AddToClassList("paper--card");
                    sheet.style.maxHeight = room;
                }
                else
                {
                    float below = Mathf.Max(s.Bottom + 8f, 16f);
                    PaseoUiKit.Place(sheet, left: 12f, right: 12f, bottom: below);
                    sheet.style.maxHeight = s.Height - s.Top - below - 58f;
                    // Its lower corners run along the curve of the glass instead of cutting across it.
                    float round = Mathf.Clamp(s.Corner - 16f, 16f, 36f);
                    sheet.style.borderBottomLeftRadius = round;
                    sheet.style.borderBottomRightRadius = round;
                }
            }
            sheet.EnableInClassList("paper--low", s.ShortLand);
            var head = PaseoUiKit.Box("paper__head");
            head.Add(PaseoUiKit.Text(PaseoUiKit.Upper(title), "paper__title " + PaseoUiKit.Title));
            var close = PaseoUiKit.Button(Close, "paper__close", "cerrar");
            close.Add(PaseoUiKit.Icon("cerrar", "paper__close-icon"));
            head.Add(close);
            sheet.Add(head);
            var body = new ScrollView(ScrollViewMode.Vertical) { name = "papel-texto" };
            body.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            body.verticalScrollerVisibility = ScrollerVisibility.Auto;
            body.AddToClassList("paper__body");
            sheet.Add(body);
            var footer = PaseoUiKit.Box("paper__foot");
            sheet.Add(footer);
            place.Add(sheet);
            PaseoUiKit.Fades(sheet);
            sheet.EnableInClassList("fx-side", s.Land && !s.Tablet && wide <= 0f);
            return (body, footer);
        }

        void BuildHelp(PaseoScreen s)
        {
            var (body, footer) = Paper(s, HelpTitle);
            for (int i = 0; i < Steps.Length; i++)
            {
                var step = PaseoUiKit.Box("step");
                var number = PaseoUiKit.Box("step__circle");
                number.Add(PaseoUiKit.Text((i + 1).ToString(), "step__number " + PaseoUiKit.Title));
                step.Add(number);
                // Lying down each step fits on one line; upright it is cut where it reads best.
                step.Add(PaseoUiKit.Text(s.Land ? Steps[i].Replace('\n', ' ') : Steps[i], "step__text " + PaseoUiKit.Body));
                body.Add(step);
            }
            var tip = PaseoUiKit.Box("tip");
            tip.Add(PaseoUiKit.Icon("sol", "tip__icon"));
            tip.Add(PaseoUiKit.Text(HelpTip, "tip__text " + PaseoUiKit.Body));
            body.Add(tip);

            var map = PaseoUiKit.TextButton("Ver dónde mirar", () => MapRequested?.Invoke(), "link-btn " + PaseoUiKit.Cond, "ayuda-mapa");
            var ok = PaseoUiKit.BlueButton("Entendido", Close, "ayuda-entendido");
            if (s.ShortLand)
            {
                footer.AddToClassList("paper__foot--row");
                footer.Add(map);
                footer.Add(ok);
                return;
            }
            footer.Add(ok);
            footer.Add(map);
        }

        void BuildHistory(PaseoScreen s)
        {
            var (body, footer) = Paper(s, info.name ?? "");
            if (info.photo != null)
            {
                var photo = PaseoUiKit.Box("history__photo");
                photo.style.backgroundImage = new StyleBackground(info.photo);
                photo.style.height = Mathf.Min(170f, s.Height * 0.27f);
                body.Add(photo);
            }
            if (!string.IsNullOrWhiteSpace(info.year))
                body.Add(PaseoUiKit.Text(PaseoUiKit.Upper("Construido en " + info.year.Trim()), "history__built " + PaseoUiKit.Title));
            body.Add(PaseoUiKit.Text(info.text ?? "", "history__text " + PaseoUiKit.Body));
            body.Add(PaseoUiKit.Text(IllustrativeNote, "history__note " + PaseoUiKit.Body));
            footer.Add(PaseoUiKit.BlueButton("Volver a la cámara", Close, "ficha-volver"));
        }

        void BuildMap(PaseoScreen s)
        {
            float wide = s.ShortLand ? Mathf.Min(560f, s.Width * 0.8f) : 0f;
            var (body, footer) = Paper(s, "Dónde mirar", wide);
            var map = new PaseoPlan();
            map.Set(plan);
            var note = PaseoUiKit.Text("Párate en la vereda,\nfrente a uno de ellos.\nPlano aproximado.", "map__note " + PaseoUiKit.Body);
            if (s.ShortLand)
            {
                var row = PaseoUiKit.Box("map__row");
                map.style.flexGrow = 1f;
                map.style.height = room - 96f;
                row.Add(map);
                var side = PaseoUiKit.Box("map__side");
                side.Add(note);
                side.Add(PaseoUiKit.BlueButton("Volver", Close, "mapa-volver"));
                row.Add(side);
                body.Add(row);
                PaseoUiKit.SetHidden(footer, true);
                return;
            }
            map.style.height = s.Tablet ? Mathf.Min(440f, s.Height - 330f)
                : s.Land ? Mathf.Min(420f, room - 206f)
                : Mathf.Min(360f, s.Height - 390f);
            body.Add(map);
            body.Add(note);
            footer.Add(PaseoUiKit.BlueButton("Volver a la cámara", Close, "mapa-volver"));
        }

        void BuildLeave(PaseoScreen s)
        {
            Heading = "¿Salir de AncoRA?";
            Root.AddToClassList("scrim--centred");
            var card = PaseoUiKit.Box("card", "salir", blocks: true);
            card.style.width = Mathf.Min(360f, s.Width - 2f * PaseoScreen.Margin - s.Left - s.Right);
            card.EnableInClassList("card--low", s.ShortLand);
            PaseoUiKit.Fades(card);
            card.Add(PaseoUiKit.Text(PaseoUiKit.Upper(Heading), "card__title " + PaseoUiKit.Title));
            var stay = PaseoUiKit.BlueButton("Seguir mirando", Close, "seguir");
            stay.style.height = 60f;
            card.Add(stay);
            card.Add(PaseoUiKit.TextButton("Salir", () => ExitRequested?.Invoke(), "link-btn " + PaseoUiKit.Cond, "salir-confirmar"));
            Root.Add(card);
        }
    }
}
