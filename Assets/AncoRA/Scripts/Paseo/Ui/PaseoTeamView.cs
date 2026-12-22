using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>What the team panel shows right now; the controller fills it a few times a second.</summary>
    public struct PaseoTeamStatus
    {
        public bool Confirmed, Recording, CanRecord, HasZip, CanCalibrate, InReplay, HasReplay, HasFixture, HasOcclusion;
        public string Headline, Detail, Note;
        public int Photos, ElapsedSeconds, Occlusion;
    }

    /// <summary>
    /// The team tools of a DEV build (design «Enlozado»): a «DEV» tag over the camera that opens the panel with five taps, a
    /// status pill, the panel and its diagnostics, the bar of a replay and the chip of a recording. A normal build never
    /// creates it. It only draws and reports taps.
    /// </summary>
    public sealed class PaseoTeamView
    {
        public const string VisitorNote = "Vista de visitante. Toca 5 veces arriba a la izquierda para volver.";

        public event Action Relocate, Record, StopRecording, Share, Calibrate, Export, Replay, Fixture, Live;
        public event Action<bool> VisitorViewChanged;
        public event Action<int> OcclusionChosen;

        public VisualElement Root { get; }
        public bool PanelOpen { get; private set; }
        public bool DiagnosticsOpen { get; private set; }
        public bool VisitorView { get; private set; }

        readonly PaseoTapGesture tap = new();
        readonly Button tag;
        readonly VisualElement tagChip, pillRow, pillDot, dock, rows, replayBar, recording, stop;
        readonly Label pillText, replayText, recordingText;
        readonly Button stopButton;
        PaseoScreen screen = new(390, 844, 0, 30, 0, 14);
        PaseoTeamStatus status;

        // Parts of the open panel that change while it is open.
        Label headline, detail, note;
        VisualElement headlineDot;
        Button recordButton, shareButton, calibrateButton, exportButton, replayButton, fixtureButton;
        readonly List<Button> occlusionButtons = new();
        VisualElement occlusionBlock;
        IReadOnlyList<(string section, string name, string value)> diagnostics =
            Array.Empty<(string, string, string)>();

        public PaseoTeamView()
        {
            Root = PaseoUiKit.Box("fill team t-ui-strong", "equipo");

            pillRow = PaseoUiKit.Box("team-pill-row");
            var pill = PaseoUiKit.Box("team-pill", "estado-equipo");
            pillDot = PaseoUiKit.Box("team-pill__dot");
            pillText = PaseoUiKit.Text("", "team-pill__text");
            pill.Add(pillDot);
            pill.Add(pillText);
            pillRow.Add(pill);
            Root.Add(pillRow);

            replayBar = PaseoUiKit.Box("team-bar", "reproduccion", blocks: true);
            replayText = PaseoUiKit.Text("", "team-bar__text");
            replayBar.Add(replayText);
            replayBar.Add(Row(Team("Siguiente pose", () => Replay?.Invoke(), primary: true), Team("Cámara en vivo", () => Live?.Invoke())));
            Root.Add(replayBar);

            recording = PaseoUiKit.Box("team-rec", "grabando");
            recording.Add(PaseoUiKit.Box("team-rec__dot"));
            recordingText = PaseoUiKit.Text("", "team-rec__text");
            recording.Add(recordingText);
            Root.Add(recording);
            stop = PaseoUiKit.Box("team-stop");
            stopButton = Team("Detener", () => StopRecording?.Invoke());
            stopButton.name = "detener-grabacion";
            stopButton.AddToClassList("team-btn--stop");
            stop.Add(stopButton);
            Root.Add(stop);

            tag = PaseoUiKit.Button(TapTag, "team-tag", "marca-dev");
            tagChip = PaseoUiKit.Box("team-tag__chip");
            tagChip.Add(PaseoUiKit.Text("DEV", "t-ui-strong"));
            tagChip.pickingMode = PickingMode.Ignore;
            tag.Add(tagChip);
            Root.Add(tag);

            // Over the tag: a panel tall enough to reach it covers it.
            dock = PaseoUiKit.Box("dock", "panel-equipo", blocks: true);
            Root.Add(dock);

            PaseoUiKit.Fades(dock, pillRow, replayBar, recording, stop);
            pillRow.AddToClassList("fx-fade");

            rows = new VisualElement();
            Refresh(default);
            PaseoUiKit.SetHidden(dock, true);
        }

        void TapTag()
        {
            if (!tap.Tap(Time.realtimeSinceStartup))
                return;
            if (VisitorView)
            {
                SetVisitorView(false);
                Open();
            }
            else if (PanelOpen || DiagnosticsOpen)
                Close();
            else
                Open();
        }

        public void Arrange(PaseoScreen next)
        {
            screen = next;
            var s = screen;
            PaseoUiKit.Place(tag, left: s.EdgeLeft, top: s.EdgeTop);
            pillRow.style.top = s.EdgeTop + 60f;
            // Under «Ayuda», so neither covers it nor the bottom sign.
            PaseoUiKit.Place(recording, right: s.EdgeRight, top: s.EdgeTop + 60f);
            PaseoUiKit.Place(stop, right: s.EdgeRight, top: s.EdgeTop + 108f);
            float width = s.Land ? Mathf.Min(372f, s.Width * 0.6f) : Mathf.Min(s.Width - 2f * PaseoScreen.Margin, 440f);
            PaseoUiKit.Place(replayBar, left: s.Land ? s.Width - s.EdgeRight - width : (s.Width - width) * 0.5f,
                top: s.EdgeTop + (s.Land ? 64f : 60f), width: width);
            if (PanelOpen) Open();
            else if (DiagnosticsOpen) OpenDiagnostics();
        }

        public void SetVisitorView(bool visitor)
        {
            if (VisitorView == visitor)
                return;
            VisitorView = visitor;
            if (visitor)
                Close();
            Refresh(status);
            VisitorViewChanged?.Invoke(visitor);
        }

        public void Close()
        {
            PanelOpen = DiagnosticsOpen = false;
            occlusionButtons.Clear();
            headline = detail = note = null;
            PaseoUiKit.SetHidden(dock, true);
            if (!PaseoUiKit.Animate)
                dock.Clear();
            else
                // Its content stays while it fades out.
                dock.schedule.Execute(() =>
                {
                    if (PaseoUiKit.IsHidden(dock))
                        dock.Clear();
                }).StartingIn(PaseoUiKit.LeaveMs);
            Refresh(status);
        }

        public void Open()
        {
            PanelOpen = true;
            DiagnosticsOpen = false;
            var (body, head) = Dock("Equipo", screen.ShortLand ? null : "AncoRA DEV · solo para el equipo");
            bool wide = Wide;
            var diagnose = Team("Diagnóstico", OpenDiagnostics);
            diagnose.name = "abrir-diagnostico";

            var card = PaseoUiKit.Box("team-status");
            headlineDot = PaseoUiKit.Box("team-pill__dot");
            card.Add(headlineDot);
            var words = PaseoUiKit.Box("team-status__text");
            headline = PaseoUiKit.Text("", "team-status__text");
            detail = PaseoUiKit.Text("", "team-note");
            words.Add(headline);
            words.Add(detail);
            card.Add(words);
            if (screen.ShortLand)
                head.Insert(1, diagnose);
            else
            {
                card.Add(diagnose);
                body.Add(card);
            }

            var blocks = PaseoUiKit.Box(wide ? "dock__columns" : "");
            var view = PaseoUiKit.Box("segmented");
            view.Add(Segment("Visitante", false, () => SetVisitorView(true)));
            view.Add(Segment("Equipo", true, () => { }));
            blocks.Add(Block("Vista de la cámara", view));
            blocks.Add(Block("Localización", Team("Volver a localizar", () => { Relocate?.Invoke(); Close(); })));
            recordButton = Team("Grabar", () => { Record?.Invoke(); }, primary: true);
            recordButton.name = "grabar";
            shareButton = Team("Compartir ZIP", () => Share?.Invoke());
            blocks.Add(Block("Recorrido", Row(recordButton, shareButton)));
            calibrateButton = Team("Calibrar", () => Calibrate?.Invoke());
            calibrateButton.name = "calibrar";
            exportButton = Team("Exportar", () => Export?.Invoke());
            blocks.Add(Block("Cajas del campus", Row(calibrateButton, exportButton)));
            var depth = PaseoUiKit.Box("segmented");
            string[] modes = { "Sin", "Cercana", "Normal" };
            for (int i = 0; i < modes.Length; i++)
            {
                int mode = i;
                var button = Segment(modes[i], false, () => OcclusionChosen?.Invoke(mode));
                occlusionButtons.Add(button);
                depth.Add(button);
            }
            occlusionBlock = Block("Oclusión", depth);
            blocks.Add(occlusionBlock);
            replayButton = Team("Reproducir", () => { Replay?.Invoke(); Close(); });
            replayButton.name = "reproducir";
            fixtureButton = Team("Foto de prueba", () => { Fixture?.Invoke(); Close(); });
            blocks.Add(Block("Pruebas sin salir", Row(replayButton, fixtureButton)));
            body.Add(blocks);
            note = PaseoUiKit.Text("", "team-note");
            body.Add(note);
            Refresh(status);
        }

        public void OpenDiagnostics()
        {
            DiagnosticsOpen = true;
            PanelOpen = false;
            occlusionButtons.Clear();
            headline = detail = note = null;
            var (body, _) = Dock("Diagnóstico", "Del último intento");
            rows.Clear();
            rows.EnableInClassList("dock__columns", Wide);
            body.Add(rows);
            FillDiagnostics();
            Refresh(status);
        }

        public void SetDiagnostics(IReadOnlyList<(string section, string name, string value)> values)
        {
            diagnostics = values;
            if (DiagnosticsOpen)
                FillDiagnostics();
        }

        void FillDiagnostics()
        {
            rows.Clear();
            VisualElement block = null;
            string section = null;
            foreach (var (s, name, value) in diagnostics)
            {
                if (s != section)
                {
                    section = s;
                    block = Block(section);
                    rows.Add(block);
                }
                var line = PaseoUiKit.Box("team-line");
                line.Add(PaseoUiKit.Text(name, "team-line__name t-ui"));
                line.Add(PaseoUiKit.Text(value, "team-line__value"));
                block.Add(line);
            }
        }

        bool Wide => screen.Land && screen.Height < 700f;

        (ScrollView body, VisualElement head) Dock(string title, string subtitle)
        {
            var s = screen;
            dock.Clear();
            occlusionButtons.Clear();
            PaseoUiKit.SetHidden(dock, false);
            bool side = s.Land;
            dock.EnableInClassList("fx-side", side);
            dock.EnableInClassList("dock--side", side);
            dock.EnableInClassList("dock--sheet", !side);
            // The panel reaches the edges of the glass; what is in it keeps away from them.
            float aside = side ? Mathf.Max(s.Right, 12f) : 0f;
            dock.style.paddingBottom = Mathf.Max(s.Bottom, 14f);
            dock.style.paddingRight = aside;
            dock.style.paddingTop = side ? Mathf.Max(s.Top, 10f) : 0f;
            if (side)
            {
                float width = Wide ? Mathf.Min(600f, s.Width * 0.72f) : Mathf.Min(372f, s.Width * 0.74f);
                PaseoUiKit.Place(dock, right: 0f, top: 0f, bottom: 0f, width: width + aside);
                dock.style.maxHeight = StyleKeyword.None;
            }
            else
            {
                float width = Mathf.Min(s.Width, 480f);
                PaseoUiKit.Place(dock, left: (s.Width - width) * 0.5f, bottom: 0f, width: width);
                // As tall as its content, up to the camera cut-out: on a small phone the last row still shows, and a panel
                // that tall covers the whole DEV tag instead of leaving its edge peeking.
                dock.style.maxHeight = s.Height - s.EdgeTop + 4f;
            }
            var head = PaseoUiKit.Box("dock__head");
            var titles = PaseoUiKit.Box("dock__titles");
            titles.Add(PaseoUiKit.Text(title, "dock__title"));
            if (subtitle != null)
                titles.Add(PaseoUiKit.Text(subtitle, "dock__sub t-ui"));
            head.Add(titles);
            var close = PaseoUiKit.Button(DiagnosticsOpen ? (Action)Open : Close, "team-close", "cerrar-equipo");
            close.Add(PaseoUiKit.Icon("cerrar", "team-close__icon"));
            head.Add(close);
            dock.Add(head);
            var body = new ScrollView(ScrollViewMode.Vertical);
            body.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            body.verticalScrollerVisibility = ScrollerVisibility.Hidden;
            body.AddToClassList("dock__body");
            dock.Add(body);
            return (body, head);
        }

        /// <summary>The state of the tools; cheap enough to call a few times a second.</summary>
        public void Refresh(PaseoTeamStatus next)
        {
            status = next;
            bool overlay = !VisitorView && !PanelOpen && !DiagnosticsOpen;
            PaseoUiKit.SetHidden(tagChip, VisitorView);
            pillText.text = status.Headline ?? "";
            pillDot.EnableInClassList("team-pill__dot--good", status.Confirmed);
            PaseoUiKit.SetHidden(pillRow, !overlay || status.InReplay || status.Recording || string.IsNullOrEmpty(status.Headline));
            PaseoUiKit.SetHidden(replayBar, !overlay || !status.InReplay);
            replayText.text = status.Headline ?? "";
            PaseoUiKit.SetHidden(recording, !status.Recording);
            recordingText.text = $"{status.ElapsedSeconds / 60:00}:{status.ElapsedSeconds % 60:00}";
            PaseoUiKit.SetHidden(stop, !status.Recording || PanelOpen || DiagnosticsOpen);
            stopButton.text = $"Detener · {status.Photos} fotos";

            if (headline == null)
                return;
            headline.text = status.Headline ?? "";
            detail.text = status.Detail ?? "";
            headlineDot.EnableInClassList("team-pill__dot--good", status.Confirmed);
            note.text = status.Note ?? "";
            PaseoUiKit.SetHidden(note, string.IsNullOrEmpty(status.Note));
            recordButton.SetEnabled(status.CanRecord);
            PaseoUiKit.SetHidden(shareButton, !status.HasZip);
            calibrateButton.SetEnabled(!status.Recording && status.CanCalibrate);
            PaseoUiKit.SetHidden(replayButton, !status.HasReplay || status.Recording);
            PaseoUiKit.SetHidden(fixtureButton, !status.HasFixture || status.Recording);
            PaseoUiKit.SetHidden(occlusionBlock, !status.HasOcclusion);
            for (int i = 0; i < occlusionButtons.Count; i++)
                occlusionButtons[i].EnableInClassList("seg--on", i == status.Occlusion);
        }

        internal static Button Team(string text, Action action, bool primary = false)
        {
            var button = PaseoUiKit.TextButton(text, action, "team-btn " + PaseoUiKit.UiStrong);
            if (primary)
                button.AddToClassList("team-btn--primary");
            return button;
        }

        internal static VisualElement Row(params Button[] buttons)
        {
            var row = PaseoUiKit.Box("team-row");
            for (int i = 0; i < buttons.Length; i++)
            {
                if (i == buttons.Length - 1)
                    buttons[i].AddToClassList("team-btn--last");
                row.Add(buttons[i]);
            }
            return row;
        }

        static Button Segment(string text, bool on, Action action)
        {
            var button = PaseoUiKit.TextButton(text, action, "seg " + PaseoUiKit.UiStrong);
            button.EnableInClassList("seg--on", on);
            return button;
        }

        static VisualElement Block(string name, VisualElement content = null)
        {
            var block = PaseoUiKit.Box("block");
            block.Add(PaseoUiKit.Text(PaseoUiKit.Upper(name), "block__name"));
            if (content != null)
                block.Add(content);
            return block;
        }
    }
}
