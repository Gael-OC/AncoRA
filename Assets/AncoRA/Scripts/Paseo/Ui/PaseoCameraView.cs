using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The overlay on the camera (design «Fondeo», Docs/DISENO-INTERFAZ.md): a shade on top so white text reads on the sky,
    /// the help button and under it the year on show with the «Recreación ilustrativa» chip; the
    /// corner frame whose colour says where the search is; the status pill with the search activity (team tools); the
    /// Fondeo control on the right edge (the brass anchor in a column of water: drag it down to go back in time); and
    /// one dark bar at the bottom with the card (a hint, or the building that was recognised and its «Historia ›»).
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
        public const string YearPopClass = "paseo-heading__year--pop";
        public const string HeadingShownClass = "paseo-heading--shown";
        public const string IllustrativeNote = "Recreación ilustrativa";
        public const string InfoText = "Historia ›";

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
        readonly VisualElement eraChip;
        readonly VisualElement heading;
        readonly bool teamTools;
        PaseoStatusLevel statusLevel;
        readonly Label subtitle;
        readonly Button stopCapture;
        bool capturing;
        bool erasAvailable = true;
        PaseoEpoch epoch = PaseoEpochs.Default;
        PaseoActivityLine shownActivity;

        readonly Button park;
        readonly VisualElement epochFlash;
        readonly Label epochFlashYear;
        IVisualElementScheduledItem yearPopEnd;

        public event Action HelpRequested;
        public event Action ParkToggled;
        public event Action InfoRequested;
        public event Action<PaseoEpoch> EpochRequested;
        public event Action StopCaptureRequested;

        public VisualElement Root { get; }
        public PaseoCard Card { get; private set; } = PaseoCard.None;

        /// <summary>The era on show (the anchor rests on its mark).</summary>
        public PaseoEpoch Epoch => epoch;

        /// <summary>The Fondeo control: the anchor in the water on the right edge.</summary>
        public PaseoAnchorGauge Gauge { get; }

        /// <summary>The state the corner frame shows now (hidden while no card is on screen).</summary>
        public PaseoFinderState Finder { get; private set; } = PaseoFinderState.Hidden;

        public PaseoCameraView() : this(PaseoDebug.Enabled) { }

        public PaseoCameraView(bool teamTools)
        {
            this.teamTools = teamTools;
            Root = new VisualElement { name = "camara", pickingMode = PickingMode.Ignore };
            Root.AddToClassList("paseo-camera");
            Root.EnableInClassList(TeamClass, teamTools);

            // A shade under the top of the screen: white text stays readable on a bright sky.
            var shade = new PaseoScrim(new Color(0.016f, 0.08f, 0.13f, 0.6f), new Color(0.016f, 0.08f, 0.13f, 0.22f), new Color(0.016f, 0.08f, 0.13f, 0f))
                { name = "sombra" };
            shade.AddToClassList("paseo-camera__shade");
            Root.Add(shade);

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

            // Top left, under the help button: the year on show and, for a past era, the chip (the name is in the bar).
            heading = new VisualElement { name = "encabezado", pickingMode = PickingMode.Ignore };
            heading.AddToClassList("paseo-heading");
            epochFlash = new VisualElement { name = "epoca-anuncio", pickingMode = PickingMode.Ignore };
            epochFlash.AddToClassList("paseo-heading__yearbox");
            epochFlashYear = PaseoUiKit.Text(PaseoEpochs.Label(epoch), "paseo-heading__year", strong: true);
            epochFlashYear.name = "epoca-anio";
            epochFlash.Add(epochFlashYear);
            heading.Add(epochFlash);
            eraChip = PaseoUiKit.Text(IllustrativeNote, "paseo-era-chip", strong: true);
            eraChip.name = "epoca-aviso";
            eraChip.pickingMode = PickingMode.Ignore;
            PaseoUiKit.SetHidden(eraChip, true);
            heading.Add(eraChip);
            Root.Add(heading);

            var top = new VisualElement { pickingMode = PickingMode.Ignore };
            top.AddToClassList("paseo-top");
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

            // The era control on the right edge, under the bar so the bar's buttons stay on top.
            Gauge = new PaseoAnchorGauge();
            Gauge.EpochRequested += era => EpochRequested?.Invoke(era);
            Gauge.YearChanged += ShowYear;
            Gauge.MarkPassed += PaseoHaptics.Tick;
            Gauge.Anchored += PaseoHaptics.Settle;
            Root.Add(Gauge.Root);

            var bottom = new VisualElement { pickingMode = PickingMode.Ignore };
            bottom.AddToClassList("paseo-bottom");
            if (teamTools)
            {
                stopCapture = new Button(() => StopCaptureRequested?.Invoke()) { name = "detener-captura", text = "Detener captura y guardar" };
                stopCapture.AddToClassList("paseo-button");
                bottom.Add(stopCapture);
                PaseoUiKit.SetHidden(stopCapture, true);
            }

            // One dark bar: the hint, or the building and its «Historia ›».
            panel = new VisualElement { name = "panel" };
            panel.AddToClassList("paseo-panel");
            card = new VisualElement { name = "tarjeta" };
            card.AddToClassList("paseo-card");
            var row = new VisualElement();
            row.AddToClassList("paseo-card__row");
            // Round status mark left of the title: yellow = located, white and pulsing = confirming.
            mark = new VisualElement { name = "tarjeta-marca" };
            mark.AddToClassList("paseo-mark");
            row.Add(mark);
            title = PaseoUiKit.Text("", "paseo-card__title", strong: true);
            title.name = "tarjeta-titulo";
            row.Add(title);
            info = new Button(PressInfo) { name = "conocer", text = InfoText };
            info.AddToClassList("paseo-card__info");
            info.AddToClassList(PaseoUiKit.StrongClass);
            row.Add(info);
            PaseoUiKit.SetHidden(info, true);
            card.Add(row);
            subtitle = PaseoUiKit.Text("", "paseo-card__subtitle");
            subtitle.name = "tarjeta-texto";
            card.Add(subtitle);
            panel.Add(card);

            PaseoUiKit.SetHidden(panel, true);
            bottom.Add(panel);
            Root.Add(bottom);
            Refresh();
        }

        public void PressHelp() => HelpRequested?.Invoke();

        public void PressPark() => ParkToggled?.Invoke();

        public void PressInfo() => InfoRequested?.Invoke();

        /// <summary>Reflects whether the animated park is on: the button greys out when it is off. No-op without team tools.</summary>
        public void SetPark(bool on) => park?.EnableInClassList(ParkOffClass, !on);

        /// <summary>
        /// The era on show: the anchor goes to its mark, the year on top says it and, for a past era, the «Recreación
        /// ilustrativa» chip stays on the screen until it is «Hoy» again.
        /// </summary>
        public void SetEpoch(PaseoEpoch value)
        {
            epoch = value;
            Gauge.SetEpoch(value);
            if (!Gauge.Dragging)
                epochFlashYear.text = PaseoEpochs.Label(value);
            PaseoUiKit.SetHidden(eraChip, value == PaseoEpoch.Actualidad);
        }

        /// <summary>The recorder shows the camera as it is: it has no years to offer.</summary>
        public void SetErasAvailable(bool available)
        {
            erasAvailable = available;
            Refresh();
        }

        /// <summary>The year on top pops once (the chip, not a footnote, says the models are illustrative).</summary>
        public void FlashEpoch(PaseoEpoch value)
        {
            epochFlashYear.text = PaseoEpochs.Label(value);
            epochFlashYear.AddToClassList(YearPopClass);
            yearPopEnd?.Pause();
            yearPopEnd = epochFlashYear.schedule.Execute(() => epochFlashYear.RemoveFromClassList(YearPopClass));
            yearPopEnd.ExecuteLater(180);
        }

        // The counter while the anchor moves; «Hoy» for today.
        void ShowYear(int year) =>
            epochFlashYear.text = year == PaseoFondeo.TodayYear ? PaseoEpochs.Label(PaseoEpoch.Actualidad) : year.ToString();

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
            // A building that was located and is gone: the anchor drags on the bottom (and a refusal under the finger).
            if (Card.Located && !next.Located)
            {
                Gauge.Drag();
                PaseoHaptics.Lost();
            }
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
            // The info button and travelling in time belong to a confirmed building only.
            PaseoUiKit.SetHidden(info, !(shown && Card.Located && Card.HasInfo));
            bool travel = shown && Card.Located && erasAvailable;
            Gauge.SetInteractive(travel);
            PaseoUiKit.SetHidden(Gauge.Root, !erasAvailable || capturing);
            heading.EnableInClassList(HeadingShownClass, travel);
            PaseoUiKit.SetHidden(heading, !travel);
            Finder = shown ? PaseoFinder.For(Card) : PaseoFinderState.Hidden;
            PaseoUiKit.SetHidden(finder, Finder == PaseoFinderState.Hidden);
            finder.EnableInClassList(PaseoFinder.SearchingClass, Finder == PaseoFinderState.Searching);
            finder.EnableInClassList(PaseoFinder.ConfirmingClass, Finder == PaseoFinderState.Confirming);
            finder.EnableInClassList(PaseoFinder.LocatedClass, Finder == PaseoFinderState.Located);
            UpdatePill();
        }
    }
}
