using System;
using System.IO;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The team's box calibration (DEV only): move, resize and turn a building box while looking at it, check it without the
    /// panel and save a view with a note. Laid out like the team panel (PaseoTeamView).
    /// </summary>
    internal sealed class CampusCalibrationPanel
    {
        readonly CampusOfflineTour tour;
        readonly PaseoCameraView camera;
        readonly Label buildingName, values, positionMessage, previewMessage;
        readonly ScrollView body;
        readonly VisualElement editor, list, preview, dialog, modes, controls;
        readonly TextField note;
        readonly Button capture, undo, restore;
        readonly Button[] tabs, steps;
        PaseoMapContent building;
        PaseoEpoch previousEpoch;
        bool saving, sharing, previewing;
        float step = .25f;
        int mode;

        public VisualElement Root { get; }
        public bool Active => building != null;

        public CampusCalibrationPanel(CampusOfflineTour tour, PaseoCameraView camera)
        {
            this.tour = tour;
            this.camera = camera;
            Root = PaseoUiKit.Box("fill team t-ui-strong", "calibrar-cajas");

            editor = PaseoUiKit.Box("dock", "muestra-de-calibracion", blocks: true);
            PaseoUiKit.Fades(Root);
            Root.AddToClassList("fx-fade");
            var header = PaseoUiKit.Box("dock__head");
            var pick = PaseoUiKit.Button(() => PaseoUiKit.SetHidden(list, !PaseoUiKit.IsHidden(list)), "calib-pick", "edificio-a-calibrar");
            var titles = PaseoUiKit.Box("dock__titles");
            buildingName = PaseoUiKit.Text("", "calib-pick__name");
            values = PaseoUiKit.Text("", "dock__sub t-ui");
            titles.Add(buildingName);
            titles.Add(values);
            pick.Add(titles);
            pick.Add(PaseoUiKit.Icon("abajo", "calib-pick__icon"));
            header.Add(pick);
            var close = PaseoUiKit.Button(Close, "team-close", "cerrar-calibracion");
            close.Add(PaseoUiKit.Icon("cerrar", "team-close__icon"));
            header.Add(close);
            editor.Add(header);

            body = new ScrollView(ScrollViewMode.Vertical);
            body.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            body.verticalScrollerVisibility = ScrollerVisibility.Hidden;
            body.AddToClassList("dock__body");
            list = PaseoUiKit.Box("block");
            foreach (var option in tour.Buildings)
            {
                var chosen = option;
                var button = PaseoTeamView.Team(option.BuildingName, () =>
                {
                    Select(chosen);
                    PaseoUiKit.SetHidden(list, true);
                });
                button.style.marginBottom = 6;
                list.Add(button);
            }
            body.Add(list);
            tabs = new[]
            {
                PaseoTeamView.Team("Mover", () => SetMode(0)), PaseoTeamView.Team("Tamaño", () => SetMode(1)),
                PaseoTeamView.Team("Giro", () => SetMode(2))
            };
            modes = PaseoTeamView.Row(tabs);
            modes.AddToClassList("team-row--steps");
            body.Add(modes);
            var amounts = new[] { .05f, .25f, 1f };
            steps = new Button[amounts.Length];
            for (int i = 0; i < amounts.Length; i++)
            {
                float next = amounts[i];
                steps[i] = PaseoTeamView.Team(next < 1 ? $"{next * 100:F0} cm" : "1 m", () => SetStep(next));
                steps[i].userData = next;
            }
            var stepRow = PaseoTeamView.Row(steps);
            stepRow.AddToClassList("team-row--steps");
            body.Add(stepRow);
            controls = new VisualElement();
            body.Add(controls);
            positionMessage = PaseoUiKit.Text("", "team-note");
            body.Add(positionMessage);
            editor.Add(body);

            var foot = PaseoUiKit.Box("dock__foot");
            undo = PaseoTeamView.Team("Deshacer", () => SetBox(tour.Calibration.Saved(building.BuildingId)));
            restore = PaseoTeamView.Team("Original", () => SetBox(tour.Calibration.Original(building.BuildingId)));
            capture = PaseoTeamView.Team("Guardar", AskNote, primary: true);
            capture.name = "guardar-vista";
            foot.Add(PaseoTeamView.Row(undo, restore, PaseoTeamView.Team("Ver caja", () => Preview(true)), capture));
            editor.Add(foot);
            Root.Add(editor);

            preview = PaseoUiKit.Box("team-bar", "vista-de-caja", blocks: true);
            previewMessage = PaseoUiKit.Text("Mira la caja sobre el edificio.", "team-bar__text");
            preview.Add(previewMessage);
            preview.Add(PaseoTeamView.Row(PaseoTeamView.Team("Volver a ajustar", () => Preview(false)),
                PaseoTeamView.Team("Guardar vista", AskNote, primary: true)));
            Root.Add(preview);

            dialog = PaseoUiKit.Box("calib-dialog", "nota", blocks: true);
            dialog.Add(PaseoUiKit.Text("¿Desde dónde miras?", "calib-dialog__title"));
            dialog.Add(PaseoUiKit.Text("Sirve para comparar después. Ej.: desde la rampa, mirando la esquina norte.", "team-note"));
            note = new TextField { maxLength = 160, name = "nota-de-vista" };
            dialog.Add(note);
            dialog.Add(PaseoTeamView.Row(PaseoTeamView.Team("Cancelar", () => PaseoUiKit.SetHidden(dialog, true)),
                PaseoTeamView.Team("Guardar vista", Save, primary: true)));
            Root.Add(dialog);

            SetStep(step);
            SetMode(0);
            Preview(false);
            PaseoUiKit.SetHidden(list, true);
            PaseoUiKit.SetHidden(dialog, true);
            PaseoUiKit.SetHidden(Root, true);
        }

        public void Arrange(PaseoScreen s)
        {
            bool side = s.Land;
            editor.EnableInClassList("dock--side", side);
            editor.EnableInClassList("dock--sheet", !side);
            editor.EnableInClassList("dock--low", s.ShortLand);
            float aside = side ? Mathf.Max(s.Right, 12f) : 0f;
            editor.style.paddingBottom = Mathf.Max(s.Bottom, s.ShortLand ? 10f : 14f);
            editor.style.paddingRight = aside;
            editor.style.paddingTop = side ? Mathf.Max(s.Top, 10f) : 0f;
            float width;
            if (side)
            {
                width = Mathf.Min(360f, s.Width * 0.55f);
                PaseoUiKit.Place(editor, right: 0f, top: 0f, bottom: 0f, width: width + aside);
                editor.style.maxHeight = StyleKeyword.None;
                PaseoUiKit.Place(preview, right: s.EdgeRight, bottom: s.EdgeBottom, width: width);
            }
            else
            {
                width = Mathf.Min(s.Width, 480f);
                PaseoUiKit.Place(editor, left: (s.Width - width) * 0.5f, bottom: 0f, width: width);
                editor.style.maxHeight = s.Height * 0.62f;
                PaseoUiKit.Place(preview, left: (s.Width - width) * 0.5f + PaseoScreen.Margin, bottom: s.EdgeBottom,
                    width: width - 2f * PaseoScreen.Margin);
            }
            float dialogWidth = Mathf.Min(360f, s.Width - 32f);
            PaseoUiKit.Place(dialog, left: (s.Width - dialogWidth) * 0.5f, top: s.EdgeTop + (s.ShortLand ? 0f : 80f), width: dialogWidth);
        }

        public bool Open(PaseoMapContent suggested)
        {
            if (Active || !tour.CanCalibrate) return false;
            previousEpoch = PaseoEpochs.Parse(PlayerPrefs.GetString("AncoRA.Campus.Epoca"));
            tour.SetEpoch(PaseoEpoch.Actualidad);
            camera.SetEpoch(PaseoEpoch.Actualidad);
            tour.SetCalibrationMode(true);
            Select(suggested ?? tour.Buildings[0]);
            Preview(false);
            positionMessage.text = "Los movimientos siguen tu vista. Guarda una muestra desde cada lado que quieras comparar.";
            PaseoUiKit.SetHidden(Root, false);
            return true;
        }

        public void Close()
        {
            if (!Active) return;
            if (saving) tour.SetCalibrationMode(false);
            SetBox(tour.Calibration.Saved(building.BuildingId));
            building.SetDiagnosticBox(true);
            building = null;
            tour.SetCalibrationMode(false);
            tour.SetEpoch(previousEpoch);
            camera.SetEpoch(previousEpoch);
            PaseoUiKit.SetHidden(list, true);
            PaseoUiKit.SetHidden(dialog, true);
            PaseoUiKit.SetHidden(Root, true);
        }

        void Select(PaseoMapContent selected)
        {
            if (selected == null || selected == building) return;
            if (building != null)
            {
                SetBox(tour.Calibration.Saved(building.BuildingId));
                building.SetDiagnosticBox(true);
            }
            building = selected;
            buildingName.text = selected.BuildingName;
            note.SetValueWithoutNotify("");
            building.Box.SetOutlineOnly(true);
            RefreshValues();
        }

        void Preview(bool show)
        {
            previewing = show;
            PaseoUiKit.SetHidden(editor, show);
            PaseoUiKit.SetHidden(preview, !show);
        }

        public void Tick()
        {
            if (!Active || saving) return;
            capture.SetEnabled(tour.CanCalibrate);
            if (!tour.CanCalibrate)
            {
                positionMessage.text = "Se perdió el seguimiento. Cierra el ajuste y vuelve a localizar.";
                previewMessage.text = positionMessage.text;
            }
        }

        void SetStep(float amount)
        {
            step = amount;
            foreach (var button in steps)
                button.EnableInClassList("team-btn--primary", button.userData is float f && f == step);
        }

        void SetMode(int next)
        {
            mode = next;
            for (int i = 0; i < tabs.Length; i++) tabs[i].EnableInClassList("team-btn--primary", next == i);
            controls.Clear();
            if (mode == 2)
            {
                AddSteppers("Giro", "−1°", "+1°", amount => Rotate(amount));
                AddSteppers("Giro rápido", "−5°", "+5°", amount => Rotate(5 * amount));
                return;
            }
            if (mode == 1)
            {
                AddSteppers("Ancho", "−", "+", amount => Resize(Vector3.right * amount));
                AddSteppers("Alto", "−", "+", amount => Resize(Vector3.up * amount));
                AddSteppers("Fondo", "−", "+", amount => Resize(Vector3.forward * amount));
                return;
            }
            AddSteppers("Lado", "Izquierda", "Derecha", amount => Move(amount, 0, 0));
            AddSteppers("Distancia", "Acercar", "Alejar", amount => Move(0, amount, 0));
            AddSteppers("Altura", "Bajar", "Subir", amount => Move(0, 0, amount));
        }

        void AddSteppers(string label, string less, string more, Action<int> action)
        {
            var row = PaseoUiKit.Box("calib-row");
            row.Add(PaseoUiKit.Text(label, "calib-row__name"));
            row.Add(PaseoTeamView.Team(less, () => action(-1)));
            row.Add(PaseoTeamView.Team(more, () => action(1)));
            controls.Add(row);
        }

        void Move(float right, float away, float up)
        {
            if (!Active || !tour.CanCalibrate) return;
            var view = tour.Camera.transform;
            Vector3 position = CampusBoxCalibration.MoveFromView(building.LocalPosition, tour.CampusRoot.worldToLocalMatrix,
                view.forward, view.right, right * step, away * step, up * step);
            building.SetPose(position, building.LocalYaw, true);
            RefreshValues();
        }

        void Resize(Vector3 direction)
        {
            if (!Active || !tour.CanCalibrate) return;
            Vector3 size = Vector3.Max(Vector3.one * .25f, building.SizeMeters + direction * step);
            building.SetSize(size, building.Box.Solid);
            building.Box.SetOutlineOnly(true);
            RefreshValues();
        }

        void Rotate(int degrees)
        {
            if (!Active || !tour.CanCalibrate) return;
            building.SetPose(building.LocalPosition, Mathf.Repeat(building.LocalYaw + degrees, 360f), true);
            RefreshValues();
        }

        void SetBox(CampusBoxValues value)
        {
            value.Apply(building);
            building.Box.SetOutlineOnly(true);
            RefreshValues();
        }

        void RefreshValues()
        {
            var s = building.SizeMeters;
            values.text = $"{s.x:F2} × {s.y:F2} × {s.z:F2} m · {building.LocalYaw:F0}°";
        }

        void AskNote()
        {
            if (!Active || saving) return;
            PaseoUiKit.SetHidden(dialog, false);
            note.Focus();
        }

        void Save()
        {
            string view = note.value.Trim();
            if (string.IsNullOrWhiteSpace(view))
            {
                note.Focus();
                return;
            }
            note.Blur();
            PaseoUiKit.SetHidden(dialog, true);
            var sample = new CampusBoxObservation
            {
                vista = view, firma_campus = tour.Calibration.Signature,
                original = tour.Calibration.Original(building.BuildingId),
                anterior = tour.Calibration.Saved(building.BuildingId),
                ajustada = CampusBoxValues.Read(building)
            };
            saving = true;
            PaseoUiKit.SetHidden(Root, true);
            tour.CaptureAdjustment(sample, message =>
            {
                saving = false;
                PaseoUiKit.SetHidden(Root, !Active);
                positionMessage.text = message;
                previewMessage.text = message;
                Preview(previewing);
            });
        }

        public async void Export(Action<string> report)
        {
            if (saving || sharing) return;
            if (tour.Calibration.Count == 0)
            {
                report("Guarda al menos una vista antes de exportar.");
                return;
            }
            sharing = true;
            try
            {
                var log = tour.Calibration;
                string path = Path.Combine(CampusBoxCalibration.ExportDirectory(),
                    $"AncoRA-Calibracion-{DateTime.Now:yyyyMMdd-HHmmss}-{Guid.NewGuid().ToString("N")[..6]}.zip");
                var write = log.PrepareExport();
                await Task.Run(() => write(path));
                CampusBoxCalibration.Share(path);
                report($"ZIP listo · {Path.GetFileName(path)}");
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                report($"Error al exportar. {error.Message}");
            }
            finally { sharing = false; }
        }
    }
}
