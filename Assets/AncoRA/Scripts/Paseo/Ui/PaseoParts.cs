using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>Small drawn and animated elements of design «Enlozado».</summary>
    internal static class PaseoMotion
    {
        /// <summary>Calls <paramref name="step"/> with the seconds since start while the element is on screen.</summary>
        public static void Loop(VisualElement element, Action<float> step) =>
            element.schedule.Execute(() =>
            {
                if (element.resolvedStyle.display != DisplayStyle.None)
                    step(Time.realtimeSinceStartup);
            }).Every(16);

        /// <summary>A hanging anchor: swings from its top edge.</summary>
        public static void Swing(VisualElement element, float degrees = 7f, float seconds = 2.6f) =>
            Loop(element, t => element.style.rotate = new Rotate(new Angle(
                Mathf.Sin(t * 2f * Mathf.PI / seconds) * degrees, AngleUnit.Degree)));

        public static void Bob(VisualElement element, float points, float seconds) =>
            Loop(element, t => element.style.translate = new Translate(0f,
                -points * 0.5f * (1f - Mathf.Cos(t * 2f * Mathf.PI / seconds))));

        public static void Pulse(VisualElement element, float low, float seconds) =>
            Loop(element, t => element.style.opacity =
                Mathf.Lerp(low, 1f, 0.5f * (1f + Mathf.Cos(t * 2f * Mathf.PI / seconds))));
    }

    /// <summary>One arrow sign of the signpost of years: a plate pointing left or right with its rule.</summary>
    internal sealed class PaseoSign : Button
    {
        static readonly Color Cream = new Color32(246, 241, 228, 255);
        static readonly Color Blue = new Color32(21, 68, 124, 255);
        const float Point = 26f;

        readonly bool pointsLeft;
        readonly VisualElement mark;
        readonly Label label;
        bool current;

        public PaseoEpoch Epoch { get; }

        public PaseoSign(PaseoEpoch epoch, bool pointsLeft, Action<PaseoEpoch> chosen)
        {
            Epoch = epoch;
            this.pointsLeft = pointsLeft;
            name = "ano-" + PaseoEpochs.Key(epoch);
            text = "";
            clicked += () => chosen(epoch);
            AddToClassList("btn");
            AddToClassList("sign");
            label = PaseoUiKit.Text(PaseoUiKit.Upper(PaseoEpochs.Label(epoch)), "sign__year " + PaseoUiKit.Title);
            Add(label);
            mark = PaseoUiKit.Anchor("sign__anchor " + (pointsLeft ? "sign__anchor--right" : "sign__anchor--left"));
            Add(mark);
            generateVisualContent += Draw;
            SetCurrent(false);
        }

        public bool Current => current;

        public void SetCurrent(bool value)
        {
            current = value;
            label.EnableInClassList("sign__year--current", value);
            PaseoUiKit.SetHidden(mark, !value);
            MarkDirtyRepaint();
        }

        void Draw(MeshGenerationContext context)
        {
            float w = layout.width, h = layout.height;
            if (!(w > 0f) || !(h > 0f))
                return;
            var painter = context.painter2D;
            // A shadow under it, the rule colour, then the body 4 points inside.
            Shape(painter, w, h, 0f, 5f, new Color(0f, 0f, 0f, 0.28f));
            Shape(painter, w, h, 0f, 0f, current ? Blue : Cream);
            Shape(painter, w, h, 4f, 0f, current ? Cream : Blue);
        }

        void Shape(Painter2D painter, float w, float h, float inset, float drop, Color color)
        {
            // The point is narrower inside, so the rule keeps its width along the slanted edges.
            float tip = inset * 1.55f;
            painter.BeginPath();
            if (pointsLeft)
            {
                painter.MoveTo(new Vector2(Point + inset * 0.4f, inset + drop));
                painter.LineTo(new Vector2(w - inset, inset + drop));
                painter.LineTo(new Vector2(w - inset, h - inset + drop));
                painter.LineTo(new Vector2(Point + inset * 0.4f, h - inset + drop));
                painter.LineTo(new Vector2(tip, h * 0.5f + drop));
            }
            else
            {
                painter.MoveTo(new Vector2(inset, inset + drop));
                painter.LineTo(new Vector2(w - Point - inset * 0.4f, inset + drop));
                painter.LineTo(new Vector2(w - tip, h * 0.5f + drop));
                painter.LineTo(new Vector2(w - Point - inset * 0.4f, h - inset + drop));
                painter.LineTo(new Vector2(inset, h - inset + drop));
            }
            painter.ClosePath();
            painter.fillColor = color;
            painter.Fill();
        }
    }

    /// <summary>The spinning ring around the small anchor while a building is being confirmed.</summary>
    internal sealed class PaseoSpinner : VisualElement
    {
        public PaseoSpinner()
        {
            pickingMode = PickingMode.Ignore;
            AddToClassList("spinner");
            generateVisualContent += Draw;
            schedule.Execute(MarkDirtyRepaint).Every(33);
        }

        void Draw(MeshGenerationContext context)
        {
            float size = Mathf.Min(layout.width, layout.height);
            if (!(size > 0f))
                return;
            var painter = context.painter2D;
            var centre = new Vector2(layout.width * 0.5f, layout.height * 0.5f);
            painter.lineWidth = 3f;
            painter.strokeColor = new Color(0.965f, 0.945f, 0.894f, 0.3f);
            painter.BeginPath();
            painter.Arc(centre, size * 0.5f - 2f, new Angle(0f, AngleUnit.Degree), new Angle(360f, AngleUnit.Degree));
            painter.Stroke();
            float from = Time.realtimeSinceStartup * 360f % 360f;
            painter.strokeColor = new Color(0.965f, 0.945f, 0.894f, 1f);
            painter.BeginPath();
            painter.Arc(centre, size * 0.5f - 2f, new Angle(from, AngleUnit.Degree), new Angle(from + 90f, AngleUnit.Degree));
            painter.Stroke();
        }
    }

    /// <summary>The brass chain the anchor hangs from: short links from the top of the element.</summary>
    internal sealed class PaseoChain : VisualElement
    {
        public PaseoChain()
        {
            pickingMode = PickingMode.Ignore;
            AddToClassList("chain");
            generateVisualContent += Draw;
        }

        void Draw(MeshGenerationContext context)
        {
            float h = layout.height;
            if (!(h > 0f))
                return;
            var painter = context.painter2D;
            painter.lineWidth = 3f;
            float x = layout.width * 0.5f;
            for (float y = 0f; y < h; y += 14f)
            {
                painter.strokeColor = new Color32(216, 181, 106, 255);
                painter.BeginPath();
                painter.MoveTo(new Vector2(x, y));
                painter.LineTo(new Vector2(x, Mathf.Min(h, y + 10f)));
                painter.Stroke();
            }
        }
    }

    /// <summary>
    /// The plan of the walk («Dónde mirar»): each building drawn from its box, seen from above with north up, with its
    /// name beside it.
    /// </summary>
    public sealed class PaseoPlan : VisualElement
    {
        public readonly struct Block
        {
            public readonly string Name;
            public readonly Vector2 Centre; // east, north
            public readonly Vector2 Size;   // width, depth
            public readonly float Yaw;

            public Block(string name, Vector2 centre, Vector2 size, float yaw)
            {
                Name = name;
                Centre = centre;
                Size = size;
                Yaw = yaw;
            }
        }

        readonly List<Block> blocks = new();
        readonly List<Label> names = new();
        readonly Label north;

        public PaseoPlan()
        {
            name = "plano";
            pickingMode = PickingMode.Ignore;
            AddToClassList("plan");
            north = PaseoUiKit.Text("N", "plan__north " + PaseoUiKit.Title);
            Add(north);
            generateVisualContent += Draw;
            RegisterCallback<GeometryChangedEvent>(_ => PlaceNames());
        }

        public int Count => blocks.Count;

        public void Set(IReadOnlyList<Block> buildings)
        {
            blocks.Clear();
            blocks.AddRange(buildings);
            foreach (var label in names)
                label.RemoveFromHierarchy();
            names.Clear();
            foreach (var block in blocks)
            {
                var label = PaseoUiKit.Text(PaseoUiKit.Upper(block.Name), "plan__name " + PaseoUiKit.Title);
                names.Add(label);
                Add(label);
            }
            PlaceNames();
            MarkDirtyRepaint();
        }

        static Vector2[] Corners(Block b)
        {
            float a = b.Yaw * Mathf.Deg2Rad, cos = Mathf.Cos(a), sin = Mathf.Sin(a);
            var corners = new Vector2[4];
            var local = new[] { new Vector2(-1, -1), new Vector2(1, -1), new Vector2(1, 1), new Vector2(-1, 1) };
            for (int i = 0; i < 4; i++)
            {
                float x = local[i].x * b.Size.x * 0.5f, z = local[i].y * b.Size.y * 0.5f;
                corners[i] = new Vector2(b.Centre.x + x * cos + z * sin, b.Centre.y - x * sin + z * cos);
            }
            return corners;
        }

        /// <summary>The room a name takes: the condensed capitals of the plan are under 9 points a letter.</summary>
        public static Vector2 NameSize(string text) => new(text.Length * 8.8f + 8f, 24f);

        /// <summary>The plan fitted to <paramref name="size"/>: each building's outline and, clear of all of them, its name.</summary>
        public static bool Arrange(IReadOnlyList<Block> blocks, Vector2 size, out Vector2[][] shapes, out Rect[] labels)
        {
            shapes = null;
            labels = null;
            if (!(size.x > 60f) || !(size.y > 70f) || blocks.Count == 0)
                return false;
            Vector2 min = new(float.MaxValue, float.MaxValue), max = new(float.MinValue, float.MinValue);
            foreach (var block in blocks)
                foreach (var c in Corners(block))
                {
                    min = Vector2.Min(min, c);
                    max = Vector2.Max(max, c);
                }
            var span = max - min;
            float widest = Mathf.Min((size.x - 56f) / span.x, (size.y - 84f) / span.y);
            // The drawing shrinks until every name finds a free place beside its building.
            for (int attempt = 0; attempt < 10; attempt++)
            {
                float scale = widest * Mathf.Pow(0.92f, attempt);
                var offset = new Vector2((size.x - span.x * scale) * 0.5f - min.x * scale, (size.y - span.y * scale) * 0.5f + max.y * scale);
                shapes = new Vector2[blocks.Count][];
                for (int i = 0; i < blocks.Count; i++)
                {
                    var corners = Corners(blocks[i]);
                    for (int c = 0; c < 4; c++)
                        corners[c] = new Vector2(corners[c].x * scale + offset.x, offset.y - corners[c].y * scale);
                    shapes[i] = corners;
                }
                if (PlaceNames(blocks, shapes, size, out labels))
                    return true;
            }
            return true;
        }

        /// <summary>The north mark, which no name may cover.</summary>
        public static Rect NorthMark(Vector2 size) => new(size.x - 36f, size.y - 60f, 32f, 58f);

        // False when some name had to be left on top of something.
        static bool PlaceNames(IReadOnlyList<Block> blocks, Vector2[][] shapes, Vector2 size, out Rect[] labels)
        {
            labels = new Rect[blocks.Count];
            bool clean = true;
            for (int i = 0; i < blocks.Count; i++)
            {
                var name = NameSize(blocks[i].Name);
                var bounds = Bounds(shapes[i]);
                bool found = false;
                float best = float.MaxValue;
                foreach (var candidate in Around(bounds, name))
                {
                    var rect = new Rect(
                        Mathf.Clamp(candidate.x, 4f, size.x - name.x - 4f), Mathf.Clamp(candidate.y, 4f, size.y - name.y - 4f),
                        name.x, name.y);
                    if (rect.Overlaps(NorthMark(size)))
                        continue;
                    bool free = true;
                    for (int j = 0; j < i && free; j++)
                        free = !rect.Overlaps(labels[j]);
                    float own = Distance(rect, shapes[i]);
                    for (int j = 0; j < shapes.Length && free; j++)
                        // Never on a building, and always nearer to its own than to any other.
                        free = !Overlaps(rect, shapes[j]) && (j == i || Distance(rect, shapes[j]) > own + 3f);
                    if (!free || own >= best)
                        continue;
                    best = own;
                    labels[i] = rect;
                    found = true;
                }
                if (found)
                    continue;
                clean = false;
                labels[i] = new Rect(bounds.center.x - name.x * 0.5f, bounds.yMin - name.y - 2f, name.x, name.y);
            }
            return clean;
        }

        // Places to try, the most natural first: above, below, at either side, then slid towards the ends.
        static IEnumerable<Vector2> Around(Rect shape, Vector2 name)
        {
            var c = shape.center;
            float above = shape.yMin - name.y - 2f, below = shape.yMax + 2f, left = shape.xMin - name.x - 4f, right = shape.xMax + 4f;
            yield return new Vector2(c.x - name.x * 0.5f, above);
            yield return new Vector2(c.x - name.x * 0.5f, below);
            yield return new Vector2(right, c.y - name.y * 0.5f);
            yield return new Vector2(left, c.y - name.y * 0.5f);
            // A little further out each round: the nearest free place wins.
            foreach (float out_ in new[] { 0f, 8f, 18f })
                foreach (float y in new[] { above - out_, below + out_, shape.yMin, shape.yMax - name.y, c.y - name.y * 0.5f })
                    foreach (float x in new[] { c.x, c.x - name.x, c.x - name.x * 0.75f, c.x - name.x * 0.25f, right + out_, left - out_,
                                 right - 16f, left + 16f })
                        yield return new Vector2(x, y);
        }

        static Rect Bounds(Vector2[] shape)
        {
            Vector2 min = shape[0], max = shape[0];
            foreach (var p in shape)
            {
                min = Vector2.Min(min, p);
                max = Vector2.Max(max, p);
            }
            return Rect.MinMaxRect(min.x, min.y, max.x, max.y);
        }

        /// <summary>A label's box against a building's outline (both convex).</summary>
        public static bool Overlaps(Rect rect, Vector2[] shape)
        {
            var box = new[] { new Vector2(rect.xMin, rect.yMin), new Vector2(rect.xMax, rect.yMin),
                new Vector2(rect.xMax, rect.yMax), new Vector2(rect.xMin, rect.yMax) };
            return !Separated(box, shape, box) && !Separated(box, shape, shape);
        }

        static bool Separated(Vector2[] a, Vector2[] b, Vector2[] edges)
        {
            for (int i = 0; i < edges.Length; i++)
            {
                var edge = edges[(i + 1) % edges.Length] - edges[i];
                var axis = new Vector2(-edge.y, edge.x);
                float aMin = float.MaxValue, aMax = float.MinValue, bMin = float.MaxValue, bMax = float.MinValue;
                foreach (var p in a)
                {
                    float d = Vector2.Dot(p, axis);
                    aMin = Mathf.Min(aMin, d);
                    aMax = Mathf.Max(aMax, d);
                }
                foreach (var p in b)
                {
                    float d = Vector2.Dot(p, axis);
                    bMin = Mathf.Min(bMin, d);
                    bMax = Mathf.Max(bMax, d);
                }
                if (aMax < bMin || bMax < aMin)
                    return true;
            }
            return false;
        }

        static float Distance(Rect rect, Vector2[] shape)
        {
            if (Overlaps(rect, shape))
                return 0f;
            var box = new[] { new Vector2(rect.xMin, rect.yMin), new Vector2(rect.xMax, rect.yMin),
                new Vector2(rect.xMax, rect.yMax), new Vector2(rect.xMin, rect.yMax) };
            float best = float.MaxValue;
            for (int i = 0; i < 4; i++)
                for (int j = 0; j < 4; j++)
                {
                    best = Mathf.Min(best, ToSegment(box[i], shape[j], shape[(j + 1) % 4]));
                    best = Mathf.Min(best, ToSegment(shape[i], box[j], box[(j + 1) % 4]));
                }
            return best;
        }

        static float ToSegment(Vector2 p, Vector2 a, Vector2 b)
        {
            var ab = b - a;
            float t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(ab.sqrMagnitude, 0.0001f));
            return Vector2.Distance(p, a + ab * t);
        }

        void PlaceNames()
        {
            if (!Arrange(blocks, layout.size, out _, out var labels))
                return;
            for (int i = 0; i < labels.Length; i++)
            {
                names[i].style.left = labels[i].x;
                names[i].style.top = labels[i].y;
                names[i].style.width = labels[i].width;
                names[i].style.height = labels[i].height;
            }
        }

        void Draw(MeshGenerationContext context)
        {
            if (!Arrange(blocks, layout.size, out var shapes, out _))
                return;
            var painter = context.painter2D;
            painter.lineWidth = 2f;
            foreach (var corners in shapes)
            {
                painter.BeginPath();
                for (int i = 0; i < 4; i++)
                {
                    if (i == 0) painter.MoveTo(corners[i]);
                    else painter.LineTo(corners[i]);
                }
                painter.ClosePath();
                painter.fillColor = new Color32(21, 68, 124, 255);
                painter.Fill();
                painter.strokeColor = new Color32(11, 37, 71, 255);
                painter.Stroke();
            }
            var n = new Vector2(layout.width - 24f, layout.height - 40f);
            painter.BeginPath();
            painter.MoveTo(n + new Vector2(0f, -16f));
            painter.LineTo(n + new Vector2(8f, 8f));
            painter.LineTo(n + new Vector2(0f, 3f));
            painter.LineTo(n + new Vector2(-8f, 8f));
            painter.ClosePath();
            painter.fillColor = new Color32(20, 38, 61, 255);
            painter.Fill();
        }
    }
}
