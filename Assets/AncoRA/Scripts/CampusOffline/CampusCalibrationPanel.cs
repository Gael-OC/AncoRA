using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    internal sealed class CampusCalibrationPanel
    {
        readonly CampusOfflineTour tour;
        readonly PaseoCameraView camera;
        readonly Label target, values, positionMessage, previewMessage;
        readonly PopupField<PaseoMapContent> buildings;
        readonly TextField note;
        readonly VisualElement editor, preview, modes, controls;
        readonly Button capture, undo, restore;
        readonly Button[] tabs;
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
            Root = new VisualElement { name = "calibrar-cajas" };
            Root.style.position = Position.Absolute;
            Root.style.left = 6;
            Root.style.right = 6;
            Root.style.bottom = 3;
            Root.style.maxHeight = Length.Percent(63);
            editor = new ScrollView { name = "muestra-de-calibracion" };
            editor.AddToClassList("paseo-section");
            Root.Add(editor);
            preview = new VisualElement();
            preview.AddToClassList("paseo-section");
            var shortcuts = Row();
            shortcuts.Add(Button("Volver a ajustar", () => Preview(false)));
            shortcuts.Add(Button("Guardar vista", Save));
            preview.Add(shortcuts);
            previewMessage = PaseoUiKit.Text("", "paseo-sheet__hint");
            preview.Add(previewMessage);
            Root.Add(preview);
            Preview(false);

            var header = Row();
            target = PaseoUiKit.Text("Calibrar caja", "paseo-section__title", true);
            target.style.flexGrow = 1;
            header.Add(target);
            header.Add(Button("Ver caja", () => Preview(true)));
            header.Add(Button("Cerrar", Close));
            editor.Add(header);

            var options = tour.Buildings.ToList();
            buildings = new PopupField<PaseoMapContent>(options, 0, b => b?.BuildingName, b => b?.BuildingName)
                { name = "edificio-a-calibrar" };
            buildings.RegisterValueChangedCallback(e => Select(e.newValue));
            editor.Add(buildings);
            values = PaseoUiKit.Text("", "paseo-section__title");
            editor.Add(values);
            modes = Row();
            tabs = new[] { Button("Mover", () => SetMode(0)), Button("Tamaño", () => SetMode(1)), Button("Giro", () => SetMode(2)) };
            foreach (var button in tabs) modes.Add(button);
            editor.Add(modes);
            var steps = Row();
            foreach (float amount in new[] { .05f, .25f, 1f })
            {
                float next = amount;
                var button = Button(amount < 1 ? $"{amount * 100:F0} cm" : "1 m", () =>
                {
                    step = next;
                    foreach (var child in steps.Children()) child.EnableInClassList("paseo-pick--on", child.userData is float f && f == step);
                });
                button.userData = amount;
                button.EnableInClassList("paseo-pick--on", amount == step);
                steps.Add(button);
            }
            editor.Add(steps);
            controls = new VisualElement();
            editor.Add(controls);
            note = new TextField { label = "Desde dónde", maxLength = 160, name = "nota-de-vista",
                tooltip = "Ej.: desde la rampa, mirando la esquina norte" };
            editor.Add(note);
            var recover = Row();
            undo = Button("Deshacer cambios", () => SetBox(tour.Calibration.Saved(building.BuildingId)));
            restore = Button("Usar caja original", () => SetBox(tour.Calibration.Original(building.BuildingId)));
            recover.Add(undo);
            recover.Add(restore);
            editor.Add(recover);
            capture = Button("Guardar vista con fotos", Save);
            capture.AddToClassList("paseo-button--primary");
            editor.Add(capture);
            positionMessage = PaseoUiKit.Text("", "paseo-sheet__hint");
            editor.Add(positionMessage);
            SetMode(0);
            PaseoUiKit.SetHidden(Root, true);
        }

        static VisualElement Row()
        {
            var row = new VisualElement();
            row.style.flexDirection = FlexDirection.Row;
            return row;
        }

        static Button Button(string text, Action action)
        {
            var button = new Button(action) { text = text };
            button.AddToClassList("paseo-button");
            button.style.flexGrow = 1;
            button.style.flexBasis = 0;
            button.style.minHeight = 38;
            button.style.height = 38;
            button.style.marginRight = 3;
            button.style.fontSize = 14;
            return button;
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
            buildings.SetValueWithoutNotify(selected);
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

        void SetMode(int next)
        {
            mode = next;
            for (int i = 0; i < tabs.Length; i++) tabs[i].EnableInClassList("paseo-button--primary", next == i);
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
            var row = Row();
            var caption = PaseoUiKit.Text(label, "paseo-section__title");
            caption.style.width = 72;
            caption.style.alignSelf = Align.Center;
            row.Add(caption);
            row.Add(Button(less, () => action(-1)));
            row.Add(Button(more, () => action(1)));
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

        void Save()
        {
            string view = note.value.Trim();
            if (string.IsNullOrWhiteSpace(view))
            {
                Preview(false);
                positionMessage.text = "Escribe desde dónde estás mirando la caja.";
                note.Focus();
                return;
            }
            note.Blur();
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

        public async void Export(Label message)
        {
            if (saving || sharing) return;
            if (tour.Calibration.Count == 0)
            {
                message.text = "Guarda al menos una vista antes de exportar.";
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
                message.text = $"ZIP listo · {Path.GetFileName(path)}";
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                message.text = $"Error al exportar. {error.Message}";
            }
            finally { sharing = false; }
        }
    }
}
