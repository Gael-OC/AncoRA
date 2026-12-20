namespace AncorRA.AR
{
    /// <summary>What the corner frame over the camera says: nothing yet, searching, confirming or located.</summary>
    public enum PaseoFinderState
    {
        Hidden,
        Searching,
        Confirming,
        Located
    }

    /// <summary>Maps the bottom card to the viewfinder state and its USS class (the colours live in Paseo.uss).</summary>
    public static class PaseoFinder
    {
        public const string SearchingClass = "paseo-finder--searching";
        public const string ConfirmingClass = "paseo-finder--confirming";
        public const string LocatedClass = "paseo-finder--located";

        /// <summary>No card: hidden. A hint: white. A building seen once: amber. A confirmed building: green.</summary>
        public static PaseoFinderState For(PaseoCard card) => card.Kind switch
        {
            PaseoCardKind.Hint => PaseoFinderState.Searching,
            PaseoCardKind.Building => card.Confirmed ? PaseoFinderState.Located : PaseoFinderState.Confirming,
            _ => PaseoFinderState.Hidden
        };

        public static string ClassFor(PaseoFinderState state) => state switch
        {
            PaseoFinderState.Searching => SearchingClass,
            PaseoFinderState.Confirming => ConfirmingClass,
            PaseoFinderState.Located => LocatedClass,
            _ => ""
        };
    }
}
