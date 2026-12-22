using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>A building name pinned over its box when two or more share the picture.</summary>
    public readonly struct PaseoTag
    {
        public readonly string Id, Name;
        public readonly Vector2 Position; // bottom centre, panel points
        public readonly bool Selected;

        public PaseoTag(string id, string name, Vector2 position, bool selected)
        {
            Id = id;
            Name = name;
            Position = position;
            Selected = selected;
        }
    }

    /// <summary>
    /// The camera screen (design «Enlozado»): the picture stays clear; «? Ayuda» on top, one enamel sign at the bottom that
    /// says what to do or names the building, and, on a tap on that sign, the signpost of years. Built in code so EditMode
    /// tests can read it without a panel.
    /// </summary>
    public sealed class PaseoCameraView
    {
        public const string IllustrativeNote = "recreación ilustrativa";
        public const string TodayLine = "Como está hoy";
        public const string FoundLine = "¡Lo reconocimos!";
        public const string PickLine = "Toca otro para verlo";
        public const string HintText = "Toca aquí para viajar al pasado";

        public event Action HelpRequested;
        public event Action PlateTapped;
        public event Action ChooserDismissed;
        public event Action<PaseoEpoch> EpochRequested;
        public event Action HistoryRequested;
        public event Action MapRequested;
        public event Action<string> BuildingTapped;

        public VisualElement Root { get; }
        public PaseoGuideState State { get; private set; } = PaseoGuideState.Searching;
        public bool ChooserOpen { get; private set; }
        public bool Travelling => travelSeconds > 0f;
        public PaseoEpoch Epoch { get; private set; } = PaseoEpochs.Default;

        /// <summary>The words of the bottom sign as they read now.</summary>
        public string PlateTitle => State is PaseoGuideState.Found or PaseoGuideState.Located ? name.text : headline.text;
        public string PlateLine => State is PaseoGuideState.Found or PaseoGuideState.Located ? line.text : detail.text;

        readonly Button help, plate, history;
        readonly VisualElement plateMark, chevron, checkDisc;
        readonly Label name, line;
        readonly VisualElement message, messagePlate, spinnerBox, swingAnchor;
        readonly Label headline, detail;
        readonly Button mapButton;
        readonly VisualElement[] corners = new VisualElement[4];
        readonly VisualElement cornerFrame, upArrow, sideTag, sideIconLeft, sideIconRight, hint, tags, chooser, signs, pole, travel, anchorDrop;
        readonly PaseoChain travelChain;
        readonly Label sideName, travelYear, toast;
        readonly List<PaseoSign> yearSigns = new();
        readonly List<Button> tagButtons = new();
        readonly List<string> tagIds = new();
        readonly List<string> tagNames = new();
        Rect[] spots = System.Array.Empty<Rect>();
        bool directionsHidden;

        PaseoScreen screen = new(390, 844, 0, 30, 0, 14);
        string building = "";
        int direction = 1;
        bool hasHistory, hintVisible, suppressed;
        float travelStarted, travelSeconds, travelFrom, travelTo, toastUntil;

        public PaseoCameraView()
        {
            Root = PaseoUiKit.Box("fill camera", "camara");

            cornerFrame = PaseoUiKit.Box("fill", "visor");
            string[] places = { "tl", "tr", "br", "bl" };
            for (int i = 0; i < 4; i++)
            {
                corners[i] = PaseoUiKit.Box("corner corner--" + places[i]);
                cornerFrame.Add(corners[i]);
            }
            Root.Add(cornerFrame);
            // Only while recognizing: otherwise the style sheet rules, so the frame can fade.
            PaseoMotion.Loop(cornerFrame, t => cornerFrame.style.opacity = State == PaseoGuideState.Recognizing
                ? 0.4f + 0.4f * (0.5f + 0.5f * Mathf.Cos(t * 2f * Mathf.PI / 1.2f))
                : new StyleFloat(StyleKeyword.Null));

            tags = PaseoUiKit.Box("fill", "nombres");
            Root.Add(tags);

            upArrow = PaseoUiKit.Box("up", "levanta");
            var circle = PaseoUiKit.Box("up__circle");
            circle.Add(PaseoUiKit.Shadow());
            circle.Add(PaseoUiKit.Icon("flecha-arriba", "up__icon"));
            upArrow.Add(circle);
            PaseoMotion.Bob(circle, 12f, 1.4f);
            Root.Add(upArrow);

            sideTag = PaseoUiKit.Box("side", "fuera-de-vista");
            sideIconLeft = PaseoUiKit.Icon("izquierda", "side__icon");
            sideName = PaseoUiKit.Text("", "side__name " + PaseoUiKit.Title);
            sideIconRight = PaseoUiKit.Icon("derecha", "side__icon");
            sideTag.Add(sideIconLeft);
            sideTag.Add(sideName);
            sideTag.Add(sideIconRight);
            Root.Add(sideTag);

            help = PaseoUiKit.Button(() => HelpRequested?.Invoke(), "help", "ayuda");
            var mark = PaseoUiKit.Box("help__circle");
            mark.Add(PaseoUiKit.Text("?", "help__mark " + PaseoUiKit.Title));
            help.Add(mark);
            help.Add(PaseoUiKit.Text("AYUDA", "help__text " + PaseoUiKit.Title));
            Root.Add(help);

            // The dimmed layer and the signpost come before the bottom sign, which stays usable to close them.
            chooser = PaseoUiKit.Box("fill chooser", "elegir-ano", blocks: true);
            chooser.RegisterCallback<PointerDownEvent>(e =>
            {
                if (e.target == chooser)
                    ChooserDismissed?.Invoke();
            });
            signs = PaseoUiKit.Box("signs", "carteles");
            pole = PaseoUiKit.Box("signs__pole");
            signs.Add(pole);
            foreach (var epoch in new[] { PaseoEpoch.Actualidad, PaseoEpoch.Y2000, PaseoEpoch.Y1980, PaseoEpoch.Y1950 })
            {
                var sign = new PaseoSign(epoch, yearSigns.Count % 2 == 0, e => EpochRequested?.Invoke(e));
                yearSigns.Add(sign);
                signs.Add(sign);
            }
            chooser.Add(signs);
            history = PaseoUiKit.BlueButton("Historia del edificio", () => HistoryRequested?.Invoke(), "historia");
            history.AddToClassList("history-btn");
            chooser.Add(history);
            Root.Add(chooser);

            // The building's sign: tap it to choose a year.
            plate = PaseoUiKit.Button(() => PlateTapped?.Invoke(), "plate plate--name", "placa");
            plate.Add(PaseoUiKit.Shadow());
            plateMark = PaseoUiKit.Anchor("plate__anchor");
            plate.Add(plateMark);
            checkDisc = PaseoUiKit.Box("plate__check");
            checkDisc.Add(PaseoUiKit.Icon("listo", "plate__check-icon"));
            plate.Add(checkDisc);
            var words = PaseoUiKit.Box("plate__words");
            name = PaseoUiKit.Text("", "plate__name " + PaseoUiKit.Title);
            name.name = "placa-nombre";
            line = PaseoUiKit.Text("", "plate__line " + PaseoUiKit.Cond);
            line.name = "placa-linea";
            words.Add(name);
            words.Add(line);
            plate.Add(words);
            chevron = PaseoUiKit.Icon("arriba", "plate__chevron");
            plate.Add(chevron);
            PaseoUiKit.Screws(plate);
            Root.Add(plate);

            // The sign that only says something; it grows with its text.
            message = PaseoUiKit.Box("msg", "aviso");
            messagePlate = PaseoUiKit.Box("plate plate--message");
            messagePlate.Add(PaseoUiKit.Shadow());
            swingAnchor = PaseoUiKit.Anchor("plate__anchor");
            messagePlate.Add(swingAnchor);
            PaseoMotion.Swing(swingAnchor);
            spinnerBox = PaseoUiKit.Box("plate__spinner");
            spinnerBox.Add(new PaseoSpinner());
            spinnerBox.Add(PaseoUiKit.Anchor("plate__spinner-anchor"));
            messagePlate.Add(spinnerBox);
            var said = PaseoUiKit.Box("plate__words");
            headline = PaseoUiKit.Text("", "plate__head " + PaseoUiKit.Title);
            headline.name = "aviso-titulo";
            detail = PaseoUiKit.Text("", "plate__line " + PaseoUiKit.Cond);
            detail.name = "aviso-texto";
            said.Add(headline);
            said.Add(detail);
            messagePlate.Add(said);
            PaseoUiKit.Screws(messagePlate);
            message.Add(messagePlate);
            mapButton = PaseoUiKit.CreamButton("Ver dónde mirar", () => MapRequested?.Invoke(), "ver-donde");
            mapButton.AddToClassList("msg__map");
            message.Add(mapButton);
            Root.Add(message);

            hint = PaseoUiKit.Box("hint", "pista");
            var bubble = PaseoUiKit.Box("hint__bubble");
            bubble.Add(PaseoUiKit.Box("hint__tip"));
            bubble.Add(PaseoUiKit.Text(HintText, "hint__text " + PaseoUiKit.Title));
            hint.Add(bubble);
            PaseoMotion.Bob(bubble, 8f, 1.6f);
            Root.Add(hint);

            travel = PaseoUiKit.Box("fill", "viaje");
            anchorDrop = PaseoUiKit.Box("travel__drop");
            travelChain = new PaseoChain();
            anchorDrop.Add(travelChain);
            anchorDrop.Add(PaseoUiKit.Anchor("anchor--brass travel__anchor"));
            travel.Add(anchorDrop);
            var box = PaseoUiKit.Box("travel__box");
            travelYear = PaseoUiKit.Text("", "travel__year " + PaseoUiKit.Title);
            travelYear.name = "viaje-ano";
            box.Add(travelYear);
            travel.Add(box);
            Root.Add(travel);

            toast = PaseoUiKit.Text("", "toast " + PaseoUiKit.Cond);
            toast.name = "aviso-corto";
            var toastRow = PaseoUiKit.Box("toast-row");
            toastRow.Add(toast);
            Root.Add(toastRow);

            PaseoUiKit.Fades(help, plate, message, chooser, travel, tags, hint, cornerFrame, upArrow, sideTag, toast, history,
                mapButton, words, said);
            foreach (var element in new[] { chooser, travel, tags, cornerFrame, words, said })
                element.AddToClassList("fx-fade");
            foreach (var sign in yearSigns)
                sign.AddToClassList("fx-side");
            PaseoUiKit.Fades(yearSigns.ToArray());

            PaseoUiKit.SetHidden(toast, true);
            PaseoUiKit.SetHidden(travel, true);
            PaseoUiKit.SetHidden(chooser, true);
            Refresh();
        }

        public void Arrange(PaseoScreen next)
        {
            screen = next;
            var s = screen;
            PaseoUiKit.Place(help, right: s.EdgeRight, top: s.EdgeTop, height: 52f);
            PaseoUiKit.Place(plate, left: s.PlateLeft, bottom: s.PlateBottom, width: s.PlateWidth, height: s.PlateHeight);
            PaseoUiKit.Place(message, left: s.PlateLeft, bottom: s.PlateBottom, width: s.PlateWidth);
            plate.EnableInClassList("plate--narrow", s.Land && s.Width < 700f);

            upArrow.style.top = Mathf.Round(s.Height * (s.Land ? 0.2f : 0.33f));
            sideTag.style.top = Mathf.Round(s.Height * 0.42f);
            PaseoUiKit.Place(hint, left: s.PlateLeft, bottom: s.PlateBottom + s.PlateHeight + 14f, width: s.PlateWidth);
            var row = toast.parent;
            PaseoUiKit.Place(row, left: s.EdgeLeft, right: s.EdgeRight, top: s.EdgeTop + 62f);
            ArrangeSigns();
            var box = travelYear.parent;
            PaseoUiKit.Place(box, left: 0f, right: 0f, top: s.EdgeTop + (s.ShortLand ? 0f : 50f));
            travelYear.EnableInClassList("travel__year--low", s.ShortLand);
            Refresh();
        }

        // The viewfinder stays clear of «Ayuda» and a short notice above, and of the sign (and its button) below.
        void PlaceCorners()
        {
            var s = screen;
            if (!s.Valid)
                return;
            float left = s.Land ? s.Left + Mathf.Round(s.Width * 0.16f) : PaseoScreen.Margin + 8f;
            float right = s.Land ? s.Right + Mathf.Round(s.Width * 0.16f) : PaseoScreen.Margin + 8f;
            float top = s.EdgeTop + (s.Land ? 56f : 112f);
            float bottom = s.PlateBottom + s.PlateHeight + (s.Land ? 22f : 40f);
            if (State == PaseoGuideState.TakingLong)
                bottom += 70f;
            PaseoUiKit.Place(corners[0], left: left, top: top);
            PaseoUiKit.Place(corners[1], right: right, top: top);
            PaseoUiKit.Place(corners[2], right: right, bottom: bottom);
            PaseoUiKit.Place(corners[3], left: left, bottom: bottom);
        }

        void ArrangeSigns()
        {
            var s = screen;
            // Upright it crowns the signpost, centred like it; lying down the signpost is aside and it keeps the corner.
            PaseoUiKit.Place(history, left: s.Land ? s.EdgeLeft : (s.Width - 290f) * 0.5f, top: s.EdgeTop, width: 290f, height: 56f);
            float height, gap, width, total;
            if (s.Land)
            {
                float room = s.Height - s.EdgeTop - s.EdgeBottom;
                height = Mathf.Min(62f, Mathf.Floor((room - 24f) / 4f));
                gap = Mathf.Min(16f, Mathf.Floor((room - height * 4f) / 3f));
                width = Mathf.Min(236f, s.Width - (s.PlateLeft + s.PlateWidth) - 60f);
                total = height * 4f + gap * 3f;
                PaseoUiKit.Place(signs, right: s.EdgeRight + 18f, top: s.EdgeTop + (room - total) * 0.5f, width: width);
            }
            else
            {
                height = s.ShortPortrait ? 56f : 64f;
                gap = 10f;
                width = 242f;
                PaseoUiKit.Place(signs, left: (s.Width - width) * 0.5f, bottom: s.PlateBottom + s.PlateHeight + 18f, width: width);
            }
            for (int i = 0; i < yearSigns.Count; i++)
            {
                var sign = yearSigns[i];
                sign.style.height = height;
                sign.style.width = width;
                sign.style.marginTop = i == 0 ? 0f : gap;
                sign.style.left = i % 2 == 0 ? -18f : 18f;
            }
            PaseoUiKit.Place(pole, left: width * 0.5f - 5f, top: -20f, bottom: s.Land ? -60f : -40f);
        }

        /// <summary>The state of the search and the building it speaks of.</summary>
        public void Show(PaseoGuideState state, string buildingName, int turn = 1)
        {
            bool changed = state != State || (buildingName ?? "") != building || turn != direction;
            State = state;
            building = buildingName ?? "";
            direction = turn;
            if (changed)
                Refresh();
        }

        /// <summary>Whether there is a description to open from the signpost.</summary>
        public void SetHistoryAvailable(bool available)
        {
            hasHistory = available;
            PaseoUiKit.SetHidden(history, !available);
        }

        public void SetEpoch(PaseoEpoch epoch)
        {
            Epoch = epoch;
            foreach (var sign in yearSigns)
                sign.SetCurrent(sign.Epoch == epoch);
            Refresh();
        }

        public void SetHint(bool visible)
        {
            if (hintVisible == visible)
                return;
            hintVisible = visible;
            Refresh();
        }

        public void OpenChooser()
        {
            ChooserOpen = true;
            Refresh();
            // The signs arrive one after another, from the top of the post.
            for (int i = 0; i < yearSigns.Count; i++)
                PaseoUiKit.Enter(yearSigns[i], 45 * i);
        }

        public void CloseChooser()
        {
            if (!ChooserOpen)
                return;
            ChooserOpen = false;
            Refresh();
        }

        /// <summary>Hides everything but the toast: a sheet or a team tool is over the picture.</summary>
        public void SetSuppressed(bool value)
        {
            if (suppressed == value)
                return;
            suppressed = value;
            Refresh();
        }

        /// <summary>A short note under the top bar; <paramref name="seconds"/> ≤ 0 clears it.</summary>
        public void Toast(string text, float seconds)
        {
            toast.text = text;
            toastUntil = Time.realtimeSinceStartup + seconds;
            PaseoUiKit.SetHidden(toast, seconds <= 0f || string.IsNullOrEmpty(text));
        }

        static int YearOf(PaseoEpoch epoch) => epoch == PaseoEpoch.Actualidad
            ? DateTime.Now.Year
            : int.Parse(PaseoEpochs.Label(epoch));

        /// <summary>The year counts from one era to the other while the models change and the anchor drops.</summary>
        public void Travel(PaseoEpoch from, PaseoEpoch to, float seconds)
        {
            travelFrom = YearOf(from);
            travelTo = YearOf(to);
            travelStarted = Time.realtimeSinceStartup;
            travelSeconds = Mathf.Max(0.1f, seconds);
            travelYear.text = travelFrom.ToString("0");
            Refresh();
        }

        /// <summary>Advances the timed parts. Call every frame.</summary>
        public void Tick()
        {
            float now = Time.realtimeSinceStartup;
            if (!PaseoUiKit.IsHidden(toast) && now > toastUntil)
                PaseoUiKit.SetHidden(toast, true);
            if (!Travelling)
                return;
            float t = Mathf.Clamp01((now - travelStarted) / travelSeconds);
            float eased = t * t * (3f - 2f * t);
            string year = Mathf.RoundToInt(Mathf.Lerp(travelFrom, travelTo, eased)).ToString();
            if (year != travelYear.text)
            {
                if (year[2] != travelYear.text[2])
                    PaseoHaptics.Tick();
                travelYear.text = year;
            }
            float length = Mathf.Lerp(20f, screen.Height * 0.45f, eased);
            travelChain.style.height = length;
            PaseoUiKit.Place(anchorDrop, right: screen.Right + (screen.Land ? 60f : 28f), top: 0f);
            if (t >= 1f)
            {
                travelSeconds = 0f;
                PaseoHaptics.Settle();
                Refresh();
            }
        }

        /// <summary>Names over the boxes; an empty list hides them.</summary>
        public void SetTags(IReadOnlyList<PaseoTag> items)
        {
            while (tagButtons.Count < items.Count)
            {
                int index = tagButtons.Count;
                var button = PaseoUiKit.TextButton("", () => BuildingTapped?.Invoke(tagIds[index]), "tag " + PaseoUiKit.Title);
                button.Add(PaseoUiKit.Box("tag__rule"));
                tagButtons.Add(button);
                tagIds.Add("");
                tagNames.Add(null);
                tags.Add(button);
            }
            float width = Mathf.Min(172f, screen.Width * 0.44f);
            if (spots.Length < items.Count) spots = new Rect[items.Count];
            for (int i = 0; i < items.Count; i++)
            {
                float left = Mathf.Clamp(items[i].Position.x - width * 0.5f, screen.EdgeLeft, screen.Width - screen.EdgeRight - width);
                float top = Mathf.Clamp(items[i].Position.y - 58f, screen.EdgeTop + 60f, screen.Height - screen.PlateBottom - screen.PlateHeight - 60f);
                spots[i] = new Rect(left, top, width, 48f);
            }
            Separate(spots, screen.EdgeTop + 60f, screen.Height - screen.PlateBottom - screen.PlateHeight - 12f, count: items.Count);
            for (int i = 0; i < tagButtons.Count; i++)
            {
                bool shown = i < items.Count;
                PaseoUiKit.SetHidden(tagButtons[i], !shown);
                if (!shown)
                    continue;
                var item = items[i];
                tagIds[i] = item.Id;
                if (tagNames[i] != item.Name)
                {
                    tagNames[i] = item.Name;
                    tagButtons[i].text = PaseoUiKit.Upper(item.Name);
                }
                tagButtons[i].EnableInClassList("tag--on", item.Selected);
                PaseoUiKit.Place(tagButtons[i], left: spots[i].x, top: spots[i].y, width: spots[i].width, height: spots[i].height);
            }
        }

        /// <summary>
        /// Buildings seen one behind another put their names on the same spot: each name moves down past the ones already
        /// placed, or up when it would leave the picture's band. Their width does not change.
        /// </summary>
        public static void Separate(Rect[] spots, float highest, float lowest, float gap = 8f, int count = -1)
        {
            if (count < 0) count = spots.Length;
            for (int i = 1; i < count; i++)
            {
                var spot = spots[i];
                for (int way = 1; way >= -1; way -= 2)
                {
                    spot = spots[i];
                    for (int moves = 0; moves <= i; moves++)
                    {
                        int hit = -1;
                        for (int j = 0; j < i && hit < 0; j++)
                            if (spot.Overlaps(spots[j]))
                                hit = j;
                        if (hit < 0)
                            break;
                        spot.y = way > 0f ? spots[hit].yMax + gap : spots[hit].yMin - spot.height - gap;
                    }
                    if (spot.yMin >= highest && spot.yMax <= lowest)
                        break;
                }
                spots[i] = spot;
            }
        }

        public bool Picking { get; private set; }

        /// <summary>Two or more buildings share the picture: the sign asks to choose.</summary>
        public void SetPicking(bool picking)
        {
            if (Picking == picking)
                return;
            Picking = picking;
            Refresh();
        }

        internal void SetDirectionsHidden(bool value)
        {
            if (directionsHidden == value) return;
            directionsHidden = value;
            Refresh();
        }

        void Refresh()
        {
            bool located = State is PaseoGuideState.Found or PaseoGuideState.Located;
            bool travelling = Travelling;
            bool open = ChooserOpen && !suppressed;
            bool calm = !suppressed && !travelling;

            PaseoUiKit.SetHidden(help, suppressed || travelling || open);
            PaseoUiKit.SetHidden(plate, !(calm && (located || open)));
            PaseoUiKit.SetHidden(message, !(calm && !located && !open));
            PaseoUiKit.SetHidden(chooser, !open || travelling);
            PaseoUiKit.SetHidden(travel, !travelling || suppressed);
            PaseoUiKit.SetHidden(tags, directionsHidden || !(calm && !open && located));
            PaseoUiKit.SetHidden(hint, !(calm && !open && hintVisible && State == PaseoGuideState.Located));

            bool frame = calm && !open && State is PaseoGuideState.Searching or PaseoGuideState.TakingLong
                or PaseoGuideState.Recognizing or PaseoGuideState.Lost or PaseoGuideState.Found or PaseoGuideState.StepBack;
            // Lying down there is no room for both the frame and the help with its button.
            frame &= !(screen.Land && State == PaseoGuideState.TakingLong);
            PaseoUiKit.SetHidden(cornerFrame, !frame);
            PlaceCorners();
            foreach (var corner in corners)
                corner.EnableInClassList("corner--found", State == PaseoGuideState.Found);
            PaseoUiKit.SetHidden(upArrow, directionsHidden || !(calm && State == PaseoGuideState.LookUp));
            PaseoUiKit.SetHidden(sideTag, directionsHidden || !(calm && State == PaseoGuideState.OffScreen));
            if (State == PaseoGuideState.OffScreen)
            {
                sideName.text = PaseoUiKit.Upper(building);
                PaseoUiKit.SetHidden(sideIconLeft, direction > 0);
                PaseoUiKit.SetHidden(sideIconRight, direction < 0);
                sideTag.style.right = direction > 0 ? screen.EdgeRight : new StyleLength(StyleKeyword.Auto);
                sideTag.style.left = direction < 0 ? screen.EdgeLeft : new StyleLength(StyleKeyword.Auto);
            }

            // Building sign.
            string shownName = name.text, shownLine = line.text, shownHead = headline.text;
            name.text = PaseoUiKit.Upper(building);
            bool found = State == PaseoGuideState.Found && !open;
            line.text = found ? FoundLine
                : Picking && !open ? PickLine
                : Epoch == PaseoEpoch.Actualidad ? TodayLine
                : $"{PaseoEpochs.Label(Epoch)} · {IllustrativeNote}";
            PaseoUiKit.SetHidden(plateMark, found);
            PaseoUiKit.SetHidden(checkDisc, !found);
            PaseoUiKit.SetHidden(chevron, found);
            // With no arrow at the far side, what is left stands in the middle.
            plate.EnableInClassList("plate--centred", found);
            chevron.EnableInClassList("icon--arriba", !open);
            chevron.EnableInClassList("icon--abajo", open);

            // Message sign.
            (string head, string text) = State switch
            {
                PaseoGuideState.TakingLong => ("¿No aparece?", "Muestra toda la fachada,\nde día y desde la vereda."),
                PaseoGuideState.LookUp => ("Levanta el teléfono", "Apunta a la fachada,\na la altura del pecho."),
                PaseoGuideState.Recognizing => ("Casi listo", "Quédate quieto un momento."),
                PaseoGuideState.Lost => ("Se perdió el edificio", "Apunta otra vez a su fachada."),
                PaseoGuideState.StepBack => ("Aléjate un poco", "Tiene que verse\nla fachada completa."),
                PaseoGuideState.OffScreen => (direction > 0 ? "Gira a la derecha" : "Gira a la izquierda", "El edificio quedó\nfuera de la vista."),
                _ => ("Apunta a un edificio", "Desde la vereda.\nMueve el teléfono despacio.")
            };
            headline.text = PaseoUiKit.Upper(head);
            detail.text = text;
            messagePlate.EnableInClassList("plate--red", State == PaseoGuideState.Lost);
            PaseoUiKit.SetHidden(spinnerBox, State != PaseoGuideState.Recognizing);
            PaseoUiKit.SetHidden(swingAnchor, State == PaseoGuideState.Recognizing);
            PaseoUiKit.SetHidden(mapButton, State != PaseoGuideState.TakingLong);
            // New words in a sign that stays on screen fade in instead of jumping.
            if (shownName != name.text || shownLine != line.text)
                PaseoUiKit.Enter(name.parent);
            if (shownHead != headline.text)
                PaseoUiKit.Enter(headline.parent);
        }
    }
}
