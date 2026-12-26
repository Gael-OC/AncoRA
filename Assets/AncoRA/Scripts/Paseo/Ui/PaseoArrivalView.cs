using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace AncorRA.AR
{
    /// <summary>The screens before the camera, and the failures that leave none.</summary>
    public enum PaseoArrivalPage
    {
        None,
        Home,
        Permissions,
        Denied,
        Preparing,
        Install,
        Unsupported,
        Failed
    }

    /// <summary>
    /// Arrival (design «Enlozado»): the drawn bay with the hill and its cross, the enamel sign and «Comenzar»; why the
    /// camera is asked for; what to do if it is refused; the anchor swinging while the camera starts; what is left to install, and the two dead ends.
    /// Built in code so EditMode tests can read it without a panel.
    /// </summary>
    public sealed class PaseoArrivalView
    {
        public const string Town = "Coquimbo";
        public const string Tagline = "como era antes";
        public const string StartText = "Comenzar";
        public const string UniversityName = "Universidad Católica del Norte";

        public event Action Started;
        public event Action Continued;
        public event Action SettingsRequested;
        public event Action RetryRequested;
        public event Action CloseRequested;

        public VisualElement Root { get; }
        public PaseoArrivalPage Page { get; private set; }
        public bool Visible => Page != PaseoArrivalPage.None;

        readonly VisualElement art, shade, foot, content;
        PaseoScreen screen;

        public PaseoArrivalView()
        {
            Root = PaseoUiKit.Box("arrival", "llegada", blocks: true);
            art = PaseoUiKit.Box("arrival__art", "llegada-dibujo");
            shade = PaseoUiKit.Box("arrival__shade");
            foot = PaseoUiKit.Box("arrival__foot");
            content = PaseoUiKit.Box("fill", "llegada-contenido");
            Root.Add(art);
            Root.Add(shade);
            Root.Add(foot);
            Root.Add(content);
            PaseoUiKit.Fades(Root, content);
            Root.AddToClassList("fx-fade");
            Show(PaseoArrivalPage.Home);
        }

        public void Show(PaseoArrivalPage page)
        {
            bool turning = Page != page;
            Page = page;
            PaseoUiKit.SetHidden(Root, page == PaseoArrivalPage.None);
            // Leaving for the camera, the last page stays drawn while it fades out.
            if (page == PaseoArrivalPage.None && PaseoUiKit.Animate)
                return;
            Build();
            if (turning)
                PaseoUiKit.Enter(content);
        }

        public void Arrange(PaseoScreen next)
        {
            screen = next;
            Build();
        }

        public void PressStart() => Started?.Invoke();

        void Build()
        {
            content.Clear();
            if (Page == PaseoArrivalPage.None)
                return;
            var s = screen.Valid ? screen : new PaseoScreen(390, 844, 0, 30, 0, 14);
            bool dark = Page == PaseoArrivalPage.Preparing;
            Root.EnableInClassList("arrival--dark", dark);
            PaseoUiKit.SetHidden(art, dark);
            float dim = Page == PaseoArrivalPage.Home ? 0f : Page == PaseoArrivalPage.Denied ? 0.25f : 0.47f;
            shade.style.backgroundColor = new Color(0.016f, 0.055f, 0.1f, dim);
            PaseoUiKit.SetHidden(shade, dark || dim <= 0f);
            bool fade = Page == PaseoArrivalPage.Home || Page == PaseoArrivalPage.Denied;
            PaseoUiKit.SetHidden(foot, !fade);
            foot.style.height = Page == PaseoArrivalPage.Home && s.Land ? 108f : 210f;
            PlaceArt(s, 0f);

            switch (Page)
            {
                case PaseoArrivalPage.Home: Home(s); break;
                case PaseoArrivalPage.Permissions: Permissions(s); break;
                case PaseoArrivalPage.Denied: Denied(s); break;
                case PaseoArrivalPage.Preparing: Preparing(s); break;
                case PaseoArrivalPage.Install:
                    Failure(s, "Falta un paso", "Instala «Servicios de Google\nPlay para RA». Es gratis\ny se hace una sola vez.",
                        "Instalar", () => RetryRequested?.Invoke());
                    break;
                case PaseoArrivalPage.Unsupported:
                    Failure(s, "Teléfono\nno compatible",
                        "La realidad aumentada necesita\nun teléfono con ARCore, de Google.",
                        "Cerrar", () => CloseRequested?.Invoke());
                    break;
                case PaseoArrivalPage.Failed:
                    Failure(s, "No pudimos empezar", "Cierra otras apps que usen la cámara\ne inténtalo otra vez.",
                        "Intentar de nuevo", () => RetryRequested?.Invoke());
                    break;
            }
        }

        // The drawing covers the screen; on portrait it may move down so the sign never hides the cross.
        void PlaceArt(PaseoScreen s, float signBottom)
        {
            float sw = s.Land ? 844f : 390f, sh = s.Land ? 390f : 844f;
            float scale = Mathf.Max(s.Width / sw, s.Height / sh);
            float ox = (s.Width - sw * scale) * 0.5f, oy = (s.Height - sh * scale) * 0.5f;
            if (!s.Land && signBottom > 0f)
                oy += Mathf.Max(0f, Mathf.Min(signBottom + 6f - (356f * scale + oy), -oy));
            art.EnableInClassList("arrival__art--land", s.Land);
            PaseoUiKit.Place(art, left: ox, top: oy, width: sw * scale, height: sh * scale);
        }

        static VisualElement Plaque(float anchorWidth, float big, float small, float padTop, float padBottom)
        {
            var plaque = PaseoUiKit.Box("plaque", "cartel");
            plaque.Add(PaseoUiKit.Shadow());
            var rule = PaseoUiKit.Box("plaque__inner");
            rule.style.paddingTop = padTop;
            rule.style.paddingBottom = padBottom;
            var anchor = PaseoUiKit.Anchor("plaque__anchor");
            anchor.style.width = anchorWidth;
            anchor.style.height = anchorWidth * 1.26f;
            rule.Add(anchor);
            var town = PaseoUiKit.Text(PaseoUiKit.Upper(Town), "plaque__big " + PaseoUiKit.Title);
            town.style.fontSize = big;
            rule.Add(town);
            rule.Add(PaseoUiKit.Box("plaque__line"));
            var tag = PaseoUiKit.Text(PaseoUiKit.Upper(Tagline), "plaque__small " + PaseoUiKit.Cond);
            tag.style.fontSize = small;
            rule.Add(tag);
            plaque.Add(rule);
            PaseoUiKit.Screws(plaque, four: true);
            return plaque;
        }

        static VisualElement University()
        {
            var row = PaseoUiKit.Box("ucn", "ucn");
            row.Add(PaseoUiKit.Box("ucn__logo"));
            row.Add(PaseoUiKit.Text(UniversityName, "ucn__name " + PaseoUiKit.Cond));
            return row;
        }

        void Home(PaseoScreen s)
        {
            if (s.Land)
            {
                float width = Mathf.Min(326f, Mathf.Round(s.Width * 0.46f));
                float left = s.EdgeLeft + 6f;
                bool low = s.Height < 480f;
                var sign = low ? Plaque(30f, 58f, 26f, 8f, 10f) : Plaque(44f, 72f, 30f, 16f, 18f);
                PaseoUiKit.Place(sign, left: left, top: Mathf.Max(s.Top + (low ? 8f : 24f), s.EdgeTop), width: width);
                content.Add(sign);
                var go = PaseoUiKit.CreamButton(StartText, PressStart, "comenzar");
                PaseoUiKit.Place(go, left: left, bottom: s.EdgeBottom + 36f, width: width, height: 64f);
                content.Add(go);
                var ucn = University();
                PaseoUiKit.Place(ucn, left: left, bottom: s.EdgeBottom - 4f, width: width);
                content.Add(ucn);
                return;
            }
            bool small = s.ShortPortrait;
            float w = Mathf.Min(s.Width - 44f, 400f);
            var plaque = small ? Plaque(32f, 60f, 28f, 12f, 14f) : Plaque(46f, 74f, 34f, 18f, 20f);
            float top = s.EdgeTop + 6f;
            PaseoUiKit.Place(plaque, left: (s.Width - w) * 0.5f, top: top, width: w);
            content.Add(plaque);
            // The sign's height is only known once laid out: then the drawing moves out from under it.
            plaque.RegisterCallback<GeometryChangedEvent>(e => PlaceArt(s, top + e.newRect.height));
            var bottom = PaseoUiKit.Box("arrival__bottom");
            float bw = Mathf.Min(s.Width - 44f, 440f);
            PaseoUiKit.Place(bottom, left: (s.Width - bw) * 0.5f, bottom: s.EdgeBottom, width: bw);
            var start = PaseoUiKit.CreamButton(StartText, PressStart, "comenzar");
            start.style.height = 70f;
            start.style.fontSize = 32f;
            bottom.Add(start);
            bottom.Add(University());
            content.Add(bottom);
        }

        VisualElement CardHolder(PaseoScreen s)
        {
            var holder = PaseoUiKit.Box("card-holder");
            PaseoUiKit.Place(holder, left: s.Left, top: s.Top, right: s.Right, bottom: s.Bottom);
            content.Add(holder);
            return holder;
        }

        static VisualElement PermissionRow(string icon, string head, string text)
        {
            var row = PaseoUiKit.Box("perm");
            var square = PaseoUiKit.Box("perm__square");
            square.Add(PaseoUiKit.Icon(icon, "perm__icon"));
            row.Add(square);
            var words = PaseoUiKit.Box("perm__words");
            words.Add(PaseoUiKit.Text(head, "perm__head " + PaseoUiKit.Title));
            words.Add(PaseoUiKit.Text(text, "perm__text " + PaseoUiKit.Body));
            row.Add(words);
            return row;
        }

        void Permissions(PaseoScreen s)
        {
            bool low = s.ShortLand;
            var card = PaseoUiKit.Box("card", "permisos", blocks: true);
            card.style.width = Mathf.Min(low ? 600f : 420f, s.Width - 2f * PaseoScreen.Margin - s.Left - s.Right);
            card.EnableInClassList("card--low", low);
            card.Add(PaseoUiKit.Text(PaseoUiKit.Upper("Antes de empezar"), "card__title " + PaseoUiKit.Title));
            var rows = PaseoUiKit.Box(low ? "perm-rows perm-rows--two" : "perm-rows");
            rows.Add(PermissionRow("camara", "La cámara", "Para ver el edificio\nque tienes enfrente."));
            rows.Add(PermissionRow("ubicacion", "Tu ubicación", "Opcional: ayuda a\nencontrarlo más rápido."));
            card.Add(rows);
            string promise = low ? "Funciona sin internet. Las imágenes no salen de tu teléfono."
                : "Funciona sin internet.\nLas imágenes no salen de tu teléfono.";
            card.Add(PaseoUiKit.Text(promise, "card__note " + PaseoUiKit.Strong));
            var go = PaseoUiKit.BlueButton("Continuar", () => Continued?.Invoke(), "continuar");
            go.style.height = low ? 56f : 60f;
            card.Add(go);
            CardHolder(s).Add(card);
        }

        void Denied(PaseoScreen s)
        {
            bool low = s.Height < 480f;
            float width = s.Land ? Mathf.Min(400f, s.Width * 0.5f) : Mathf.Min(s.Width - 44f, 420f);
            float left = s.Land ? s.EdgeLeft + 6f : (s.Width - width) * 0.5f;
            var plaque = PaseoUiKit.Box("plaque", "sin-camara");
            plaque.Add(PaseoUiKit.Shadow());
            var inner = PaseoUiKit.Box("plaque__inner");
            inner.style.paddingTop = low ? 8f : 22f;
            inner.style.paddingBottom = low ? 10f : 24f;
            var icon = PaseoUiKit.Icon("camara", "plaque__camera");
            icon.style.width = icon.style.height = low ? 38f : 64f;
            inner.Add(icon);
            var head = PaseoUiKit.Text(PaseoUiKit.Upper("Necesitamos\nla cámara"), "plaque__head " + PaseoUiKit.Title);
            head.style.fontSize = low ? 32f : 42f;
            inner.Add(head);
            var para = PaseoUiKit.Text("Sin ella no podemos mostrarte\ncómo era lo que tienes enfrente.", "plaque__para " + PaseoUiKit.Cond);
            para.style.fontSize = low ? 19f : 23f;
            inner.Add(para);
            plaque.Add(inner);
            float top = s.EdgeTop + (low ? 0f : 6f);
            PaseoUiKit.Place(plaque, left: left, top: top, width: width);
            content.Add(plaque);
            if (!s.Land)
                plaque.RegisterCallback<GeometryChangedEvent>(e => PlaceArt(s, top + e.newRect.height));

            float bw = s.Land ? width : Mathf.Min(s.Width - 44f, 440f);
            var bottom = PaseoUiKit.Box("arrival__bottom");
            PaseoUiKit.Place(bottom, left: s.Land ? left : (s.Width - bw) * 0.5f, bottom: s.EdgeBottom - 8f, width: bw);
            var settings = PaseoUiKit.CreamButton("Abrir ajustes", () => SettingsRequested?.Invoke(), "abrir-ajustes");
            settings.style.height = low ? 56f : 70f;
            bottom.Add(settings);
            bottom.Add(PaseoUiKit.TextButton("Intentar de nuevo", () => RetryRequested?.Invoke(), "link-btn link-btn--light " + PaseoUiKit.Cond, "reintentar"));
            content.Add(bottom);
        }

        void Preparing(PaseoScreen s)
        {
            var hang = PaseoUiKit.Box("hang");
            var swing = PaseoUiKit.Box("hang__swing");
            var chain = new PaseoChain();
            chain.style.height = Mathf.Round(s.Height * 0.28f);
            swing.Add(chain);
            swing.Add(PaseoUiKit.Anchor("anchor--brass hang__anchor"));
            hang.Add(swing);
            content.Add(hang);
            PaseoMotion.Swing(swing);

            var holder = PaseoUiKit.Box("msg", "preparando");
            var plate = PaseoUiKit.Box("plate plate--message");
            plate.Add(PaseoUiKit.Shadow());
            plate.Add(PaseoUiKit.Anchor("plate__anchor"));
            var words = PaseoUiKit.Box("plate__words");
            words.Add(PaseoUiKit.Text(PaseoUiKit.Upper("Un momento"), "plate__head " + PaseoUiKit.Title));
            words.Add(PaseoUiKit.Text("Estamos preparando la cámara.", "plate__line " + PaseoUiKit.Cond));
            plate.Add(words);
            PaseoUiKit.Screws(plate);
            holder.Add(plate);
            PaseoUiKit.Place(holder, left: (s.Width - s.PlateWidth) * 0.5f, bottom: s.PlateBottom, width: s.PlateWidth);
            content.Add(holder);
        }

        void Failure(PaseoScreen s, string title, string text, string button, Action action)
        {
            bool low = s.ShortLand;
            var card = PaseoUiKit.Box("card", "fallo", blocks: true);
            card.style.width = Mathf.Min(400f, s.Width - 2f * PaseoScreen.Margin - s.Left - s.Right);
            card.EnableInClassList("card--low", low);
            var anchor = PaseoUiKit.Anchor("anchor--blue card__anchor");
            anchor.style.width = low ? 34f : 52f;
            anchor.style.height = (low ? 34f : 52f) * 1.26f;
            card.Add(anchor);
            card.Add(PaseoUiKit.Text(PaseoUiKit.Upper(title), "card__title " + PaseoUiKit.Title));
            card.Add(PaseoUiKit.Text(text, "card__text " + PaseoUiKit.Body));
            var go = PaseoUiKit.BlueButton(button, action);
            go.style.height = low ? 52f : 60f;
            card.Add(go);
            CardHolder(s).Add(card);
        }
    }
}
