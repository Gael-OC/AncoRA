using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The building info sheet: a floating sheet over the camera with an optional photo, the name, the year it was built and
    /// the description (edificio.json «descripcion», «construido», «foto»). Opened by the card button; closed by its own
    /// button. Built in code so EditMode tests can read it without a panel.
    /// </summary>
    public sealed class PaseoBuildingInfoView
    {
        public const string ClosedClass = "paseo-info--closed";

        readonly VisualElement photo;
        readonly Label title;
        readonly Label built;
        readonly Label description;
        readonly ScrollView scroll;

        public event Action CloseRequested;

        public VisualElement Root { get; }
        public bool IsOpen => !Root.ClassListContains(ClosedClass);
        public string BuildingName => title.text;

        public PaseoBuildingInfoView()
        {
            Root = new VisualElement { name = "ficha" };
            Root.AddToClassList("paseo-info");
            Root.AddToClassList(ClosedClass);

            // Portrait: photo over the text. Landscape: photo on the left, text on the right (USS).
            var body = new VisualElement { name = "ficha-cuerpo" };
            body.AddToClassList("paseo-info__body");
            Root.Add(body);

            photo = new VisualElement { name = "ficha-foto" };
            photo.AddToClassList("paseo-info__photo");
            body.Add(photo);

            scroll = new ScrollView { name = "ficha-scroll" };
            scroll.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            scroll.verticalScrollerVisibility = ScrollerVisibility.Hidden;
            scroll.AddToClassList("paseo-info__scroll");
            body.Add(scroll);

            var row = new VisualElement();
            row.AddToClassList("paseo-info__row");
            var mark = new VisualElement { name = "ficha-marca" };
            mark.AddToClassList("paseo-info__mark");
            row.Add(mark);
            title = PaseoUiKit.Text("", "paseo-info__title", strong: true);
            title.name = "ficha-titulo";
            row.Add(title);
            scroll.Add(row);

            built = PaseoUiKit.Text("", "paseo-info__built");
            built.name = "ficha-construido";
            scroll.Add(built);
            description = PaseoUiKit.Text("", "paseo-info__text");
            description.name = "ficha-texto";
            scroll.Add(description);

            var close = new Button(PressClose) { name = "ficha-volver", text = "Volver a la cámara" };
            close.AddToClassList("paseo-button");
            close.AddToClassList("paseo-button--primary");
            close.AddToClassList(PaseoUiKit.StrongClass);
            Root.Add(close);
        }

        public void PressClose() => CloseRequested?.Invoke();

        /// <summary>Fills and opens the sheet. A blank year or a missing photo hides its element: nothing is left empty.</summary>
        public void Show(string buildingName, string builtYear, string text, Texture2D buildingPhoto)
        {
            title.text = buildingName ?? "";
            bool hasYear = !string.IsNullOrWhiteSpace(builtYear);
            built.text = hasYear ? $"Construido en {builtYear.Trim()}" : "";
            PaseoUiKit.SetHidden(built, !hasYear);
            description.text = text ?? "";
            photo.style.backgroundImage = buildingPhoto != null ? new StyleBackground(buildingPhoto) : new StyleBackground(StyleKeyword.None);
            PaseoUiKit.SetHidden(photo, buildingPhoto == null);
            scroll.scrollOffset = Vector2.zero;
            Root.RemoveFromClassList(ClosedClass);
        }

        public void Hide() => Root.AddToClassList(ClosedClass);
    }
}
