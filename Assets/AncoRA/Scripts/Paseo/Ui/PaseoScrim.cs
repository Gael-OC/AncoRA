using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// A vertical shade (UI Toolkit has no gradients): <see cref="Top"/> at the top edge fading to <see cref="Bottom"/>.
    /// Over the camera it keeps white text readable on a bright sky; on the welcome it is the bay.
    /// </summary>
    public sealed class PaseoScrim : VisualElement
    {
        Color[] stops;

        public PaseoScrim(params Color[] stops)
        {
            this.stops = stops;
            pickingMode = PickingMode.Ignore;
            AddToClassList("paseo-scrim");
            generateVisualContent += context => PaseoSeaDraw.Ramp(context, contentRect, this.stops, 1f, 0f, 0f, 24f);
        }

        public void SetStops(params Color[] value)
        {
            stops = value;
            MarkDirtyRepaint();
        }
    }
}
