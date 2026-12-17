using System;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The overlay on the camera (design v3): a corner frame whose colour says where the search is, the status pill on top
    /// with the search activity under it (team tools), the «Recreación ilustrativa» chip while a past era is on, the help
    /// button, the switch of the animated park (team profile only) and one floating panel at the bottom that holds the card
    /// (a hint, or the building that was recognised) and, once the building is confirmed, the row of years. The year is
    /// shown large for a moment after each change.
    /// </summary>
    public sealed class PaseoCameraView
    {
        public const string EnteringClass = "paseo-panel--entering";
        public const string PopClass = "paseo-activity--pop";
        public const string TeamClass = "paseo-camera--team";
        public const string HintPanelClass = "paseo-panel--hint";
        public const string ConfirmingPanelClass = "paseo-panel--confirming";
        public const string LocatedPanelClass = "paseo-panel--located";
        public const string PendingMarkClass = "paseo-mark--pending";
        public const string ParkOffClass = "paseo-park--off";
        public const string EpochOnClass = "paseo-epoch--on";
        public const string EpochFlashShownClass = "paseo-epoch-flash--shown";
        public const string IllustrativeNote = "Recreación ilustrativa";

        const int FinderCorners = 4;

        readonly VisualElement pill;
        readonly Label status;
        readonly VisualElement activity;
        readonly Label activityText;
        readonly Label recording;
        readonly VisualElement finder;
        readonly VisualElement panel;
        readonly VisualElement card;
        readonly Label title;
        readonly VisualElement mark;
        readonly Button info;
        readonly VisualElement epochs;
        readonly VisualElement eraChip;
        readonly bool teamTools;
        PaseoStatusLevel statusLevel;
        readonly Label subtitle;
        readonly Button stopCapture;
        bool capturing;
        bool erasAvailable = true;
        PaseoEpoch epoch = PaseoEpochs.Default;
        PaseoActivityLine shownActivity;

        readonly Button park;
        readonly Button[] epochButtons = new Button[PaseoEpochs.Count];
        readonly VisualElement epochFlash;
        readonly Label epochFlashYear;
        IVisualElementScheduledItem epochFlashHide;

        public event Action HelpRequested;
        public event Action ParkToggled;
        public event Action InfoRequested;
        public event Action<PaseoEpoch> EpochRequested;
        public event Action StopCaptureRequested;

        public VisualElement Root { get; }
        public PaseoCard Card { get; private set; } = PaseoCard.None;

        /// <summary>The era marked in the years row.</summary>
        public PaseoEpoch Epoch => epoch;

        /// <summary>The state the corner frame shows now (hidden while no card is on screen).</summary>
        public PaseoFinderState Finder { get; private set; } = PaseoFinderState.Hidden;

        public PaseoCameraView() : this(PaseoDebug.Enabled) { }

        public PaseoCameraView(bool teamTools)
        {
            this.teamTools = teamTools;
            Root = new VisualElement { name = "camara", pickingMode = PickingMode.Ignore };
            Root.AddToClassList("paseo-camera");
            Root.EnableInClassList(TeamClass, teamTools);

            // Four corners over the camera that never intercept a touch; the colour comes from the state class.
            finder = new VisualElement { name = "visor", pickingMode = PickingMode.Ignore };
            finder.AddToClassList("paseo-finder");
            string[] corners = { "tl", "tr", "br", "bl" };
            for (int i = 0; i < FinderCorners; i++)
            {
                var corner = new VisualElement { name = $"visor-{corners[i]}", pickingMode = PickingMode.Ignore };
                corner.AddToClassList("paseo-finder__corner");
                corner.AddToClassList($"paseo-finder__corner--{corners[i]}");
                finder.Add(corner);
            }
            PaseoUiKit.SetHidden(finder, true);
            Root.Add(finder);

            var top = new VisualElement { pickingMode = PickingMode.Ignore };
            top.AddToClassList("paseo-top");
            eraChip = PaseoUiKit.Text(IllustrativeNote, "paseo-era-chip", strong: true);
            eraChip.name = "epoca-aviso";
            eraChip.pickingMode = PickingMode.Ignore;
            PaseoUiKit.SetHidden(eraChip, true);
            top.Add(eraChip);
            pill = new VisualElement { name = "estado" };
            pill.AddToClassList("paseo-pill");
            var dot = new VisualElement();
            dot.AddToClassList("paseo-pill__dot");
            pill.Add(dot);
            status = PaseoUiKit.Text("", "paseo-pill__text");
            status.name = "estado-texto";
            pill.Add(status);
            top.Add(pill);
            if (teamTools)
            {
                activity = new VisualElement { name = "actividad", pickingMode = PickingMode.Ignore };
                activity.AddToClassList("paseo-activity");
                var activityDot = new VisualElement();
                activityDot.AddToClassList("paseo-activity__dot");
                activity.Add(activityDot);
                activityText = PaseoUiKit.Text("", "paseo-activity__text");
                activityText.name = "actividad-texto";
                activity.Add(activityText);
                top.Add(activity);
                PaseoUiKit.SetHidden(activity, true);
                recording = PaseoUiKit.Text("", "paseo-recording", strong: true);
                recording.name = "grabando";
                top.Add(recording);
                PaseoUiKit.SetHidden(recording, true);
            }
            Root.Add(top);

            // «?» in a circle plus the word: a bare question mark is easy to miss.
            var help = new Button(PressHelp) { name = "ayuda" };
            help.AddToClassList("paseo-help");
            var helpCircle = new VisualElement { pickingMode = PickingMode.Ignore };
            helpCircle.AddToClassList("paseo-help__circle");
            var helpMark = PaseoUiKit.Text("?", "paseo-help__mark", strong: true);
            helpMark.pickingMode = PickingMode.Ignore;
            helpCircle.Add(helpMark);
            help.Add(helpCircle);
            var helpText = PaseoUiKit.Text("Ayuda", "paseo-help__text", strong: true);
            helpText.pickingMode = PickingMode.Ignore;
            help.Add(helpText);
            Root.Add(help);

            // The park stays as configured (on by default); only the team can switch it.
            if (teamTools)
            {
                park = new Button(PressPark) { name = "parque", text = "Parque" };
                park.AddToClassList("paseo-park");
                park.AddToClassList(PaseoUiKit.StrongClass);
                Root.Add(park);
            }

            var bottom = new VisualElement { pickingMode = PickingMode.Ignore };
            bottom.AddToClassList("paseo-bottom");
            if (teamTools)
            {
                stopCapture = new Button(() => StopCaptureRequested?.Invoke()) { name = "detener-captura", text = "Detener captura y guardar" };
                stopCapture.AddToClassList("paseo-button");
                bottom.Add(stopCapture);
                PaseoUiKit.SetHidden(stopCapture, true);
            }

            // One floating panel: the card, then the years once the building is confirmed.
            panel = new VisualElement { name = "panel" };
            panel.AddToClassList("paseo-panel");
            card = new VisualElement { name = "tarjeta" };
            card.AddToClassList("paseo-card");
            var row = new VisualElement();
            row.AddToClassList("paseo-card__row");
            // Square status mark left of the title: green = located, amber = confirming.
            mark = new VisualElement { name = "tarjeta-marca" };
            mark.AddToClassList("paseo-mark");
            row.Add(mark);
            title = PaseoUiKit.Text("", "paseo-card__title", strong: true);
            title.name = "tarjeta-titulo";
            row.Add(title);
            info = new Button(PressInfo) { name = "conocer", text = "Conocer ›" };
            info.AddToClassList("paseo-button");
            info.AddToClassList("paseo-button--outline");
            info.AddToClassList("paseo-card__info");
            info.AddToClassList(PaseoUiKit.StrongClass);
            row.Add(info);
            PaseoUiKit.SetHidden(info, true);
            card.Add(row);
            subtitle = PaseoUiKit.Text("", "paseo-card__subtitle");
            subtitle.name = "tarjeta-texto";
            card.Add(subtitle);
            panel.Add(card);

            epochs = new VisualElement { name = "epocas" };
            epochs.AddToClassList("paseo-epochs");
            foreach (var era in PaseoEpochs.All)
            {
                var button = new Button(() => EpochRequested?.Invoke(era)) { name = $"epoca-{PaseoEpochs.Key(era)}", text = PaseoEpochs.Label(era) };
                button.AddToClassList("paseo-epoch");
                button.AddToClassList(PaseoUiKit.StrongClass);
                if (era == PaseoEpochs.All[0])
                    button.AddToClassList("paseo-epoch--first");
                epochButtons[(int)era] = button;
                epochs.Add(button);
            }
            PaseoUiKit.SetHidden(epochs, true);
            panel.Add(epochs);
            PaseoUiKit.SetHidden(panel, true);
            bottom.Add(panel);
            Root.Add(bottom);

            // The year, large in the middle of the screen, for a moment after each change.
            epochFlash = new VisualElement { name = "epoca-anuncio", pickingMode = PickingMode.Ignore };
            epochFlash.AddToClassList("paseo-epoch-flash");
            epochFlashYear = PaseoUiKit.Text("", "paseo-epoch-flash__year", strong: true);
            epochFlash.Add(epochFlashYear);
            Root.Add(epochFlash);
        }

        public void PressHelp() => HelpRequested?.Invoke();

        public void PressPark() => ParkToggled?.Invoke();

        public void PressInfo() => InfoRequested?.Invoke();

        /// <summary>Reflects whether the animated park is on: the button greys out when it is off. No-op without team tools.</summary>
        public void SetPark(bool on) => park?.EnableInClassList(ParkOffClass, !on);

        /// <summary>
        /// Marks the era on show in the years row and, for a past era, keeps the «Recreación ilustrativa» chip on the
        /// screen until it is «Hoy» again.
        /// </summary>
        public void SetEpoch(PaseoEpoch value)
        {
            epoch = value;
            foreach (var era in PaseoEpochs.All)
                epochButtons[(int)era].EnableInClassList(EpochOnClass, era == value);
            PaseoUiKit.SetHidden(eraChip, value == PaseoEpoch.Actualidad);
        }

        /// <summary>The recorder shows the camera as it is: it has no years to offer.</summary>
        public void SetErasAvailable(bool available)
        {
            erasAvailable = available;
            Refresh();
        }

        /// <summary>Shows the year large for a moment (the chip, not a footnote, says the models are illustrative).</summary>
        public void FlashEpoch(PaseoEpoch value)
        {
            epochFlashYear.text = PaseoEpochs.Label(value);
            epochFlash.AddToClassList(EpochFlashShownClass);
            epochFlashHide?.Pause();
            epochFlashHide = epochFlash.schedule.Execute(() => epochFlash.RemoveFromClassList(EpochFlashShownClass));
            epochFlashHide.ExecuteLater((long)(PaseoEpochs.TotalSeconds * 1000f));
        }

        public void SetStatus(string text, PaseoStatusLevel level)
        {
            status.text = text;
            statusLevel = level;
            UpdatePill();
            pill.EnableInClassList("paseo-pill--ok", level == PaseoStatusLevel.Ok);
            pill.EnableInClassList("paseo-pill--error", level == PaseoStatusLevel.Error);
        }

        // One message at a time for the visitor: the pill gives way to the panel, except for an error (never hidden).
        // The team always sees it.
        void UpdatePill() =>
            PaseoUiKit.SetHidden(pill, !teamTools && !PaseoUiKit.IsHidden(panel) && statusLevel != PaseoStatusLevel.Error);

        /// <summary>What the search is doing (PaseoActivity). A new match or discard pops so the eye catches it.</summary>
        public void SetActivity(PaseoActivityLine line)
        {
            if (activity == null || (line.Tone == shownActivity.Tone && line.Text == shownActivity.Text))
                return;
            shownActivity = line;
            PaseoUiKit.SetHidden(activity, line.Tone == PaseoActivityTone.None);
            if (line.Tone == PaseoActivityTone.None)
                return;
            activityText.text = line.Text;
            activity.EnableInClassList("paseo-activity--match", line.Tone == PaseoActivityTone.Match);
            activity.EnableInClassList("paseo-activity--discarded", line.Tone == PaseoActivityTone.Discarded);
            if (line.Tone == PaseoActivityTone.Searching)
                return;
            activity.AddToClassList(PopClass);
            activity.schedule.Execute(() => activity.RemoveFromClassList(PopClass)).ExecuteLater(30);
        }

        /// <summary>Record mode badge («● X1-C-30m · 12 s · 9 imágenes»); null or empty hides it. <paramref name="warning"/> turns it amber.</summary>
        public void SetRecording(string text, bool warning = false)
        {
            if (recording == null) return;
            PaseoUiKit.SetHidden(recording, string.IsNullOrEmpty(text));
            if (string.IsNullOrEmpty(text))
                return;
            recording.text = text;
            recording.EnableInClassList("paseo-recording--warning", warning);
        }

        public void SetCaptureState(bool busy, bool recording)
        {
            if (stopCapture == null) return;
            capturing = busy;
            PaseoUiKit.SetHidden(stopCapture, !busy);
            stopCapture.SetEnabled(recording);
            stopCapture.text = recording ? "Detener captura y guardar" : "Preparando o guardando…";
            Refresh();
        }

        public void SetCard(PaseoCard next)
        {
            if (next.Equals(Card))
                return;
            bool newContent = next.Kind != Card.Kind || next.Title != Card.Title;
            Card = next;
            Refresh();
            if (next.Kind == PaseoCardKind.None)
                return;
            title.text = next.Title;
            subtitle.text = next.Subtitle ?? "";
            PaseoUiKit.SetHidden(subtitle, string.IsNullOrEmpty(next.Subtitle));
            PaseoUiKit.SetHidden(mark, next.Kind != PaseoCardKind.Building);
            mark.EnableInClassList(PendingMarkClass, !next.Confirmed);
            panel.EnableInClassList(HintPanelClass, next.Kind == PaseoCardKind.Hint);
            panel.EnableInClassList(ConfirmingPanelClass, next.Kind == PaseoCardKind.Building && !next.Confirmed);
            panel.EnableInClassList(LocatedPanelClass, next.Located);
            if (!newContent)
                return;
            // Start below and transparent; the USS transition brings it up once the class goes on the next frames.
            panel.AddToClassList(EnteringClass);
            panel.schedule.Execute(() => panel.RemoveFromClassList(EnteringClass)).ExecuteLater(30);
        }

        // Visibility that depends on the card, the capture state and whether the years are on offer.
        void Refresh()
        {
            bool shown = !capturing && Card.Kind != PaseoCardKind.None;
            PaseoUiKit.SetHidden(panel, !shown);
            // The info button and the years belong to a confirmed building only.
            PaseoUiKit.SetHidden(info, !(shown && Card.Located && Card.HasInfo));
            PaseoUiKit.SetHidden(epochs, !(shown && Card.Located && erasAvailable));
            Finder = shown ? PaseoFinder.For(Card) : PaseoFinderState.Hidden;
            PaseoUiKit.SetHidden(finder, Finder == PaseoFinderState.Hidden);
            finder.EnableInClassList(PaseoFinder.SearchingClass, Finder == PaseoFinderState.Searching);
            finder.EnableInClassList(PaseoFinder.ConfirmingClass, Finder == PaseoFinderState.Confirming);
            finder.EnableInClassList(PaseoFinder.LocatedClass, Finder == PaseoFinderState.Located);
            UpdatePill();
        }
    }
}
