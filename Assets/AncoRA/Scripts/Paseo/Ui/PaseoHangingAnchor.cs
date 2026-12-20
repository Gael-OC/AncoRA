using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>
    /// The brass anchor of the logo hanging from its chain (Marca/ancla-bronce.png and Marca/eslabon.png, from
    /// Tools/GenerarFondeo.py). The element starts at the top of its parent; <see cref="Set"/> says how far down the anchor
    /// hangs and how much it leans. The chain is a column of links laid from the anchor upwards, so it pays out with it.
    /// </summary>
    public sealed class PaseoHangingAnchor : VisualElement
    {
        // Geometry of ancla-bronce.png (144 × 166 units): top of the ring and the stock, as fractions of the height.
        public const float Aspect = 166f / 144f;
        public const float RingTop = 11f / 166f;
        public const float StockY = 63f / 166f;
        // eslabon.png is one link every 44 units on a 20-unit width.
        const float LinkAspect = 44f / 20f;
        const int MaxLinks = 80;

        readonly VisualElement chain;
        readonly VisualElement anchor;
        readonly List<VisualElement> links = new();
        readonly float linkWidth;

        public float AnchorWidth { get; }
        public float AnchorHeight => AnchorWidth * Aspect;
        /// <summary>Distance from the top of the element to the top of the anchor picture.</summary>
        public float Drop { get; private set; }
        public float Tilt { get; private set; }

        public PaseoHangingAnchor(float anchorWidth, float linkWidth)
        {
            AnchorWidth = anchorWidth;
            this.linkWidth = linkWidth;
            name = "ancla";
            pickingMode = PickingMode.Ignore;
            AddToClassList("paseo-anchor");
            style.position = Position.Absolute;
            style.top = 0;
            style.width = anchorWidth;
            // Swung as a whole (chain and anchor) from the hook at the top.
            style.transformOrigin = new TransformOrigin(Length.Percent(50f), 0f);

            chain = new VisualElement { name = "ancla-cadena", pickingMode = PickingMode.Ignore };
            chain.AddToClassList("paseo-anchor__chain");
            chain.style.position = Position.Absolute;
            chain.style.top = 0;
            chain.style.left = (anchorWidth - linkWidth) * 0.5f;
            chain.style.width = linkWidth;
            chain.style.overflow = Overflow.Hidden;
            Add(chain);

            anchor = new VisualElement { name = "ancla-figura", pickingMode = PickingMode.Ignore };
            anchor.AddToClassList("paseo-anchor__image");
            anchor.style.position = Position.Absolute;
            anchor.style.left = 0;
            anchor.style.width = anchorWidth;
            anchor.style.height = AnchorHeight;
            // It swings from the ring.
            anchor.style.transformOrigin = new TransformOrigin(Length.Percent(50f), Length.Percent(RingTop * 100f + 2f));
            Add(anchor);
            Set(0f, 0f);
        }

        public float Swing { get; private set; }

        /// <summary>Swings the whole chain from its hook, in degrees (positive turns the anchor to the left).</summary>
        public void SetSwing(float degrees)
        {
            Swing = degrees;
            style.rotate = new Rotate(Angle.Degrees(degrees));
        }

        /// <summary>Where the middle of the anchor is, relative to the hook, once the swing is applied.</summary>
        public Vector2 AnchorMiddleFromHook()
        {
            float length = Drop + AnchorHeight * 0.55f;
            float a = Swing * Mathf.Deg2Rad;
            return new Vector2(-Mathf.Sin(a) * length, Mathf.Cos(a) * length);
        }

        /// <summary>The number of links drawn now (they are made as the chain grows, never more than needed).</summary>
        public int LinkCount => links.Count;

        public void Set(float drop, float tilt)
        {
            Drop = Mathf.Max(0f, drop);
            Tilt = tilt;
            style.height = Drop + AnchorHeight;
            anchor.style.top = Drop;
            anchor.style.rotate = new Rotate(Angle.Degrees(tilt));
            // The chain ends a little inside the ring, so no gap shows when the anchor swings.
            float length = Drop + AnchorHeight * RingTop + linkWidth * 0.35f;
            chain.style.height = length;
            float linkHeight = linkWidth * LinkAspect;
            int needed = Mathf.Min(MaxLinks, Mathf.CeilToInt(length / linkHeight) + 1);
            while (links.Count < needed)
            {
                var link = new VisualElement { pickingMode = PickingMode.Ignore };
                link.AddToClassList("paseo-anchor__link");
                link.style.position = Position.Absolute;
                link.style.left = 0;
                link.style.width = linkWidth;
                link.style.height = linkHeight;
                links.Add(link);
                chain.Add(link);
            }
            for (int i = 0; i < links.Count; i++)
            {
                bool used = i < needed;
                links[i].style.display = used ? DisplayStyle.Flex : DisplayStyle.None;
                if (used)
                    links[i].style.top = length - (i + 1) * linkHeight;
            }
        }
    }
}
