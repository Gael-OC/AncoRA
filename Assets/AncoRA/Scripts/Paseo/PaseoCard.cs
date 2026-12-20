using System;

namespace AncorRA.AR
{
    public enum PaseoCardKind
    {
        None,
        Hint,
        Building
    }

    /// <summary>
    /// What the bottom card shows: the recognised building, or while searching a hint of what to do. The guide of the
    /// next phase replaces the single hint with step-by-step directions.
    /// </summary>
    public readonly struct PaseoCard : IEquatable<PaseoCard>
    {
        public const string HintTitle = "Apunta a un edificio";
        public const string HintSubtitle = "Mueve el teléfono despacio.";
        // A building seen on its first localization only: asks for a moment of stillness until a second one agrees.
        public const string ConfirmingSubtitle = "Reconociendo el edificio. Mantén quieto el teléfono un momento.";
        public const string LookUpTitle = "Levanta el teléfono";
        public const string LookUpSubtitle = "Apunta a la fachada del edificio, a la altura del pecho.";

        public readonly PaseoCardKind Kind;
        public readonly string Title;
        public readonly string Subtitle;
        // A building shown on its first localization only, until a second one agrees (PaseoPoseFilter).
        public readonly bool Confirmed;
        // The building has a description: the card offers the button that opens its info sheet.
        public readonly bool HasInfo;

        PaseoCard(PaseoCardKind kind, string title, string subtitle, bool confirmed, bool hasInfo = false)
        {
            HasInfo = hasInfo;
            Kind = kind;
            Title = title;
            Subtitle = subtitle;
            Confirmed = confirmed;
        }

        public static PaseoCard None => default;

        /// <summary>A building recognised and confirmed: the years and the info button are offered.</summary>
        public bool Located => Kind == PaseoCardKind.Building && Confirmed;

        public static PaseoCard Hint(string title, string subtitle) => new(PaseoCardKind.Hint, title, subtitle, false);

        /// <summary>
        /// The recognised building. Unconfirmed it asks to hold still; confirmed it has no text (the years sit below the
        /// card and the description lives in the info sheet).
        /// </summary>
        public static PaseoCard Building(string name, bool hasInfo = false, bool confirmed = true) =>
            new(PaseoCardKind.Building, name, confirmed ? "" : ConfirmingSubtitle, confirmed, hasInfo);

        /// <summary>The Campus Offline card shows its description inline.</summary>
        public static PaseoCard Building(string name, string description) =>
            new(PaseoCardKind.Building, name, description ?? "", true);

        public static PaseoCard Choose(bool sdkReady, bool tracking, string shownBuilding, bool hasInfo = false, bool confirmed = true,
            bool lookingAtGround = false)
        {
            if (!string.IsNullOrEmpty(shownBuilding))
                return Building(shownBuilding, hasInfo, confirmed);
            if (!sdkReady || !tracking)
                return None;
            return lookingAtGround ? Hint(LookUpTitle, LookUpSubtitle) : Hint(HintTitle, HintSubtitle);
        }

        public bool Equals(PaseoCard other) =>
            Kind == other.Kind && Title == other.Title && Subtitle == other.Subtitle && Confirmed == other.Confirmed &&
            HasInfo == other.HasInfo;

        public override bool Equals(object obj) => obj is PaseoCard other && Equals(other);

        public override int GetHashCode() => HashCode.Combine(Kind, Title, Subtitle, Confirmed, HasInfo);
    }
}
