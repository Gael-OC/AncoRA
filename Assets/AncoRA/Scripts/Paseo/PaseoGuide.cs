namespace AncorRA.AR
{
    /// <summary>What the camera screen tells the visitor. One message at a time.</summary>
    public enum PaseoGuideState
    {
        Searching,
        TakingLong,
        LookUp,
        Recognizing,
        Lost,
        Found,
        Located,
        StepBack,
        OffScreen
    }

    public struct PaseoGuideInput
    {
        /// <summary>The campus is placed.</summary>
        public bool Aligned;
        /// <summary>It was placed before and tracking or the pose was lost since.</summary>
        public bool Lost;
        /// <summary>A first observation waits for a second one to agree.</summary>
        public bool Recognizing;
        public bool LookingDown;
        /// <summary>Some building box reaches into the picture.</summary>
        public bool BuildingInView;
        /// <summary>So near that the facade does not fit.</summary>
        public bool TooClose;
        public float SearchingSeconds;
        /// <summary>Seconds since the campus was placed.</summary>
        public float FoundSeconds;
    }

    /// <summary>Picks the camera screen's state (design «Enlozado»).</summary>
    public static class PaseoGuide
    {
        public const float TakingLongSeconds = 30f;
        public const float FoundBannerSeconds = 2.5f;

        public static PaseoGuideState Decide(in PaseoGuideInput input)
        {
            if (!input.Aligned)
            {
                if (input.Recognizing)
                    return PaseoGuideState.Recognizing;
                if (input.LookingDown)
                    return PaseoGuideState.LookUp;
                if (input.Lost)
                    return PaseoGuideState.Lost;
                return input.SearchingSeconds >= TakingLongSeconds ? PaseoGuideState.TakingLong : PaseoGuideState.Searching;
            }
            if (!input.BuildingInView)
                return input.LookingDown ? PaseoGuideState.LookUp : PaseoGuideState.OffScreen;
            if (input.TooClose)
                return PaseoGuideState.StepBack;
            return input.FoundSeconds < FoundBannerSeconds ? PaseoGuideState.Found : PaseoGuideState.Located;
        }
    }
}
