using System;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The help sheet behind «Ayuda»: a dark scrim with a white card that says how to use the app in three steps and gives
    /// one tip. It replaces reopening the welcome. Built in code so EditMode tests can read it without a panel; it starts
    /// closed.
    /// </summary>
    public sealed class PaseoHelpView
    {
        public const string Title = "Cómo usar AncoRA";
        public const string TipLead = "Consejo.";
        public const string TipText = "Funciona mejor desde la vereda, a unos 15–50 m del edificio, con el teléfono a la altura del pecho.";

        public static readonly string[] Steps =
        {
            "Apunta la cámara a un edificio del paseo.",
            "Espera a que aparezca su nombre y las esquinas se pongan amarillas.",
            "Baja el ancla de la derecha para ver cómo era."
        };

        public event Action CloseRequested;

        public VisualElement Root { get; }
        public bool IsOpen => !PaseoUiKit.IsHidden(Root);

        public PaseoHelpView()
        {
            Root = new VisualElement { name = "ayuda-hoja" };
            Root.AddToClassList("paseo-helpsheet");
            // A tap on the dark area closes it; a tap on the card does not (its target is not the scrim).
            Root.RegisterCallback<PointerDownEvent>(e =>
            {
                if (e.target == Root)
                    PressClose();
            });

            var card = new VisualElement { name = "ayuda-tarjeta" };
            card.AddToClassList("paseo-helpcard");
            Root.Add(card);

            var scroll = new ScrollView(ScrollViewMode.Vertical) { name = "ayuda-scroll" };
            scroll.AddToClassList("paseo-helpcard__scroll");
            scroll.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            scroll.verticalScrollerVisibility = ScrollerVisibility.Hidden;
            card.Add(scroll);

            var title = PaseoUiKit.Text(Title, "paseo-helpcard__title", strong: true);
            title.name = "ayuda-titulo";
            scroll.Add(title);

            var steps = new VisualElement { name = "ayuda-pasos" };
            steps.AddToClassList("paseo-helpcard__steps");
            for (int i = 0; i < Steps.Length; i++)
            {
                var step = new VisualElement();
                step.AddToClassList("paseo-helpstep");
                step.Add(PaseoUiKit.Text((i + 1).ToString(), "paseo-helpstep__number", strong: true));
                step.Add(PaseoUiKit.Text(Steps[i], "paseo-helpstep__text"));
                steps.Add(step);
            }
            scroll.Add(steps);

            var tip = new VisualElement { name = "ayuda-consejo" };
            tip.AddToClassList("paseo-helptip");
            tip.Add(PaseoUiKit.Text(TipLead, "paseo-helptip__lead", strong: true));
            tip.Add(PaseoUiKit.Text(TipText, "paseo-helptip__text"));
            scroll.Add(tip);

            var close = new Button(PressClose) { name = "ayuda-entendido", text = "Entendido" };
            close.AddToClassList("paseo-button");
            close.AddToClassList("paseo-button--primary");
            close.AddToClassList(PaseoUiKit.StrongClass);
            card.Add(close);

            PaseoUiKit.SetHidden(Root, true);
        }

        public void Show() => PaseoUiKit.SetHidden(Root, false);

        public void Hide() => PaseoUiKit.SetHidden(Root, true);

        public void PressClose()
        {
            Hide();
            CloseRequested?.Invoke();
        }

        /// <summary>Keeps the card inside the safe area while the scrim covers the whole screen (pixels of the panel).</summary>
        public void SetSafeInsets(float left, float top, float right, float bottom)
        {
            Root.style.paddingLeft = left;
            Root.style.paddingTop = top;
            Root.style.paddingRight = right;
            Root.style.paddingBottom = bottom;
        }
    }
}
