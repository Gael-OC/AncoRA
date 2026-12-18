using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// Short touches of the vibration that go with the anchor (Docs/DISENO-INTERFAZ.md, «Fondeo»): a light tick at each
    /// era mark, a firm one when it settles, a refusal when the building is lost. Uses the system haptics of the view
    /// (no VIBRATE permission; respects the phone's «Vibración al tocar» setting). Does nothing outside Android.
    /// </summary>
    public static class PaseoHaptics
    {
        // android.view.HapticFeedbackConstants
        const int ClockTick = 4;
        const int Confirm = 16;
        const int Reject = 17;
        const int VirtualKey = 1;
        const int LongPress = 0;

        public static void Tick() => Perform(ClockTick, VirtualKey);

        public static void Settle() => Perform(Confirm, VirtualKey);

        public static void Lost() => Perform(Reject, LongPress);

        static void Perform(int constant, int fallback)
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                // CONFIRM and REJECT exist from Android 11 (API 30).
                int code = constant >= Confirm && AndroidSdk() < 30 ? fallback : constant;
                using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
                var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
                activity.Call("runOnUiThread", new AndroidJavaRunnable(() =>
                {
                    try
                    {
                        using var window = activity.Call<AndroidJavaObject>("getWindow");
                        using var view = window.Call<AndroidJavaObject>("getDecorView");
                        view.Call<bool>("performHapticFeedback", code);
                    }
                    catch (System.Exception e)
                    {
                        Debug.LogWarning($"[AncoRA Paseo] Vibración no disponible: {e.Message}");
                    }
                }));
            }
            catch (System.Exception e)
            {
                Debug.LogWarning($"[AncoRA Paseo] Vibración no disponible: {e.Message}");
            }
#endif
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        static int sdk = -1;

        static int AndroidSdk()
        {
            if (sdk >= 0)
                return sdk;
            using var version = new AndroidJavaClass("android.os.Build$VERSION");
            sdk = version.GetStatic<int>("SDK_INT");
            return sdk;
        }
#endif
    }
}
