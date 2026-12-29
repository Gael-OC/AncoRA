using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>The team's tools and diagnostics exist only in development builds (profile DEV).</summary>
    public static class PaseoDebug
    {
        public static bool Enabled => Debug.isDebugBuild;
    }
}
