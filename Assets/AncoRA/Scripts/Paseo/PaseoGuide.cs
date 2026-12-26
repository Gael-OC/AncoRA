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
        /// <summary>How long «búscalo otra vez» stays before it becomes an ordinary search, which ends up offering the plan.</summary>
        public const float LostSeconds = 8f;

        public static PaseoGuideState Decide(in PaseoGuideInput input)
        {
            if (!input.Aligned)
            {
                if (input.Recognizing)
                    return PaseoGuideState.Recognizing;
                if (input.LookingDown)
                    return PaseoGuideState.LookUp;
                if (input.Lost && input.SearchingSeconds < LostSeconds)
                    return PaseoGuideState.Lost;
                return input.SearchingSeconds >= TakingLongSeconds ? PaseoGuideState.TakingLong : PaseoGuideState.Searching;
            }
            // Already placed there is nothing to correct: resting the phone only leaves a small way back.
            if (!input.BuildingInView)
                return PaseoGuideState.OffScreen;
            if (input.TooClose)
                return PaseoGuideState.StepBack;
            return input.FoundSeconds < FoundBannerSeconds ? PaseoGuideState.Found : PaseoGuideState.Located;
        }
    }

    /// <summary>
    /// Keeps the camera screen calm: a passing condition (a glance aside, a step closer, tracking that blinks) changes
    /// nothing until it has lasted. Good news shows at once.
    /// </summary>
    public sealed class PaseoGuideSteady
    {
        public PaseoGuideState State { get; private set; } = PaseoGuideState.Searching;
        PaseoGuideState waiting = PaseoGuideState.Searching;
        float since;

        public static float HoldSeconds(PaseoGuideState state) => state switch
        {
            PaseoGuideState.Found or PaseoGuideState.Located => 0f,
            PaseoGuideState.Recognizing => 0.3f,
            PaseoGuideState.OffScreen => 1.2f,
            PaseoGuideState.StepBack => 1.5f,
            PaseoGuideState.LookUp => 1f,
            PaseoGuideState.Lost => 1f,
            _ => 0.6f
        };

        public PaseoGuideState Settle(PaseoGuideState wanted, float now)
        {
            if (wanted != waiting)
            {
                waiting = wanted;
                since = now;
            }
            if (wanted != State && now - since >= HoldSeconds(wanted))
                State = wanted;
            return State;
        }
    }
}
