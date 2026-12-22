namespace AncorRA.AR
{
    /// <summary>
    /// How often the screen is drawn. The camera gives 30 pictures a second, so while the visitor only looks, drawing more
    /// often would heat the phone for nothing; a touch or something moving on screen gets 60.
    /// </summary>
    public sealed class PaseoFrameRate
    {
        public const int Looking = 30, Moving = 60;
        /// <summary>How long it stays fast after the last movement: fades and a scroll still coasting.</summary>
        public const float SettleSeconds = 1.2f;

        public static int For(float now, float lastMotion) => now - lastMotion < SettleSeconds ? Moving : Looking;

        float limitedUntil, sampleStart;
        int frames;

        // A short burst is worthwhile for a nearby moving subject. If the phone cannot
        // sustain it, prefer evenly spaced 30 FPS and don't keep probing on every frame.
        public int Choose(float now, float lastMotion, bool closeMotion, bool powerLimited)
        {
            if (powerLimited) limitedUntil = now + 15f;
            if (now < limitedUntil || (!closeMotion && For(now, lastMotion) == Looking))
            {
                frames = 0;
                return Looking;
            }
            if (frames == 0) sampleStart = now;
            float elapsed = now - sampleStart;
            if (elapsed >= 1.5f)
            {
                bool struggling = frames < 40f * elapsed;
                frames = 0;
                if (struggling)
                {
                    limitedUntil = now + 30f;
                    return Looking;
                }
                sampleStart = now;
            }
            frames++;
            return Moving;
        }
    }
}
