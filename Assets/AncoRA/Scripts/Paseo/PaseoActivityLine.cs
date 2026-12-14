namespace AncorRA.AR
{
    public enum PaseoActivityTone { None, Searching, Match, Discarded }

    public readonly struct PaseoActivityLine
    {
        public readonly string Text;
        public readonly PaseoActivityTone Tone;

        public PaseoActivityLine(string text, PaseoActivityTone tone)
        {
            Text = text;
            Tone = tone;
        }

        public static PaseoActivityLine None => default;
    }
}
