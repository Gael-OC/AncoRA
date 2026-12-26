using System;
using System.Runtime.CompilerServices;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// Pieces shared by the views of design «Enlozado» (enamel street signs, Docs/DISENO-INTERFAZ.md): text, boxes, the
    /// enamel plate, its screws and shadow, icons, the anchor and the two kinds of button. Colours, fonts and pictures live
    /// in Paseo.uss; positions are set by each view from a <see cref="PaseoScreen"/>.
    /// </summary>
    public static class PaseoUiKit
    {
        public const string HiddenClass = "is-hidden";

        // Type: the signs use Barlow Condensed, reading text uses Barlow, the team screens use Inter.
        public const string Title = "t-title";
        public const string Cond = "t-cond";
        public const string Body = "t-text";
        public const string Strong = "t-strong";
        public const string Ui = "t-ui";
        public const string UiStrong = "t-ui-strong";

        static void AddClasses(VisualElement element, string classes)
        {
            if (string.IsNullOrEmpty(classes))
                return;
            foreach (var name in classes.Split(' '))
                if (name.Length > 0)
                    element.AddToClassList(name);
        }

        public static Label Text(string text, string classes)
        {
            var label = new Label(text) { pickingMode = PickingMode.Ignore };
            AddClasses(label, classes);
            return label;
        }

        /// <summary>A plain box. It lets touches through unless <paramref name="blocks"/>.</summary>
        public static VisualElement Box(string classes, string name = null, bool blocks = false)
        {
            var box = new VisualElement { pickingMode = blocks ? PickingMode.Position : PickingMode.Ignore };
            if (name != null)
                box.name = name;
            AddClasses(box, classes);
            return box;
        }

        /// <summary>A button without the theme's text: its content is added as children.</summary>
        public static Button Button(Action action, string classes, string name = null)
        {
            var button = new Button(action) { text = "" };
            if (name != null)
                button.name = name;
            button.AddToClassList("btn");
            AddClasses(button, classes);
            return button;
        }

        public static Button TextButton(string text, Action action, string classes, string name = null)
        {
            var button = Button(action, classes, name);
            button.text = text;
            return button;
        }

        /// <summary>Cream sign button with a blue rule inside («Comenzar», «Abrir ajustes»).</summary>
        public static Button CreamButton(string text, Action action, string name = null)
        {
            var button = TextButton(Upper(text), action, "cream-btn " + Title, name);
            button.Add(Box("cream-btn__rule"));
            return button;
        }

        /// <summary>Blue enamel button with a cream rule inside.</summary>
        public static Button BlueButton(string text, Action action, string name = null)
        {
            var button = TextButton(Upper(text), action, "blue-btn " + Cond, name);
            button.Add(Box("blue-btn__rule"));
            return button;
        }

        public static VisualElement Icon(string icon, string classes = null)
        {
            var element = Box("icon icon--" + icon);
            AddClasses(element, classes);
            return element;
        }

        public static VisualElement Anchor(string classes = null)
        {
            var element = Box("anchor");
            AddClasses(element, classes);
            return element;
        }

        /// <summary>The soft shadow under a sign; add it first so the sign covers its middle.</summary>
        public static VisualElement Shadow() => Box("shadow");

        public static void Screws(VisualElement plate, bool four = false)
        {
            if (!four)
            {
                plate.Add(Box("screw screw--left"));
                plate.Add(Box("screw screw--right"));
                return;
            }
            foreach (var corner in new[] { "tl", "tr", "bl", "br" })
                plate.Add(Box("screw screw--" + corner));
        }

        /// <summary>USS has no text-transform: the signs' capitals are made here.</summary>
        public static string Upper(string text) => text?.ToUpperInvariant() ?? "";

        /// <summary>
        /// On while the app runs: elements marked «fx» fade in and out. The preview and the tests leave it off and see every
        /// change at once.
        /// </summary>
        public static bool Animate;

        /// <summary>When something last moved or was touched (seconds since start); see <see cref="PaseoFrameRate"/>.</summary>
        public static float LastMotion { get; private set; } = float.NegativeInfinity;

        public static void Moved() => LastMotion = UnityEngine.Time.realtimeSinceStartup;

        const string LeavingClass = "is-leaving", OffClass = "fx--off";
        /// <summary>How long a fade out takes in Paseo.uss, in milliseconds.</summary>
        public const long LeaveMs = 170;
        const long EnterDelayMs = 20;

        // The end of each fade out under way, so showing the element again calls it off.
        static readonly ConditionalWeakTable<VisualElement, IVisualElementScheduledItem> leaving = new();

        static void CallOffLeave(VisualElement element)
        {
            if (!leaving.TryGetValue(element, out var end))
                return;
            end.Pause();
            leaving.Remove(element);
        }

        public static void Fades(params VisualElement[] elements)
        {
            foreach (var element in elements)
                element.AddToClassList("fx");
        }

        /// <summary>
        /// Shows or hides. With <see cref="Animate"/> an «fx» element fades: <see cref="IsHidden"/> answers for the new state
        /// at once, the element leaves the layout when the fade ends.
        /// </summary>
        public static void SetHidden(VisualElement element, bool hidden)
        {
            if (!Animate || element.panel == null || !element.ClassListContains("fx"))
            {
                CallOffLeave(element);
                element.RemoveFromClassList(LeavingClass);
                element.RemoveFromClassList(OffClass);
                element.EnableInClassList(HiddenClass, hidden);
                return;
            }
            if (hidden == IsHidden(element))
                return;
            Moved();
            CallOffLeave(element);
            if (hidden)
            {
                element.AddToClassList(LeavingClass);
                var end = element.schedule.Execute(() =>
                {
                    leaving.Remove(element);
                    element.RemoveFromClassList(LeavingClass);
                    element.AddToClassList(HiddenClass);
                });
                end.StartingIn(LeaveMs);
                leaving.Add(element, end);
                return;
            }
            bool gone = element.ClassListContains(HiddenClass);
            element.RemoveFromClassList(LeavingClass);
            element.RemoveFromClassList(HiddenClass);
            if (gone)
                Enter(element);
        }

        /// <summary>Fades an «fx» element in from nothing, after <paramref name="delay"/> milliseconds.</summary>
        public static void Enter(VisualElement element, long delay = 0)
        {
            if (!Animate || element == null)
                return;
            Moved();
            element.AddToClassList(OffClass);
            // Removed a frame later, so there is a starting point to move from.
            element.schedule.Execute(() => element.RemoveFromClassList(OffClass)).StartingIn(EnterDelayMs + delay);
        }

        public static bool IsHidden(VisualElement element) =>
            element.ClassListContains(HiddenClass) || element.ClassListContains(LeavingClass);

        /// <summary>
        /// Pins an element to its parent. An edge not given is free; a size not given stays as Paseo.uss says.
        /// </summary>
        public static void Place(VisualElement element, float? left = null, float? top = null, float? right = null,
            float? bottom = null, float? width = null, float? height = null)
        {
            var s = element.style;
            s.position = Position.Absolute;
            s.left = left.HasValue ? left.Value : new StyleLength(StyleKeyword.Auto);
            s.top = top.HasValue ? top.Value : new StyleLength(StyleKeyword.Auto);
            s.right = right.HasValue ? right.Value : new StyleLength(StyleKeyword.Auto);
            s.bottom = bottom.HasValue ? bottom.Value : new StyleLength(StyleKeyword.Auto);
            s.width = width.HasValue ? width.Value : new StyleLength(StyleKeyword.Null);
            s.height = height.HasValue ? height.Value : new StyleLength(StyleKeyword.Null);
        }
    }
}
