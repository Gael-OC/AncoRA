namespace AncorRA.AR
{
    /// <summary>
    /// How often the screen is drawn. The camera gives 30 pictures a second, so while the visitor only looks, drawing more
    /// often would heat the phone for nothing; a touch or something moving on screen gets 60.
    /// </summary>
    public static class PaseoFrameRate
    {
        public const int Looking = 30, Moving = 60;
        /// <summary>How long it stays fast after the last movement: fades and a scroll still coasting.</summary>
        public const float SettleSeconds = 1.2f;

        public static int For(float now, float lastMotion) => now - lastMotion < SettleSeconds ? Moving : Looking;
    }
}
