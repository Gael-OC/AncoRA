using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// Portrait or landscape for the UI: the root carries <c>paseo--landscape</c> while the panel is wider than tall, and
    /// the landscape rules of Paseo.uss hang from that class.
    /// </summary>
    public static class PaseoOrientation
    {
        public const string LandscapeClass = "paseo--landscape";

        public static bool IsLandscape(float width, float height) => width > height;

        /// <summary>Sets or clears the class from the panel size. A size not yet laid out (zero, NaN) leaves it as it was.</summary>
        /// <returns>True when the root is in landscape afterwards.</returns>
        public static bool Apply(VisualElement root, float width, float height)
        {
            if (root == null)
                return false;
            if (!(width > 0f) || !(height > 0f))
                return root.ClassListContains(LandscapeClass);
            bool landscape = IsLandscape(width, height);
            root.EnableInClassList(LandscapeClass, landscape);
            return landscape;
        }
    }
}
