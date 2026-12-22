using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// One screen in panel points: its size, the safe area and the size class every view lays itself out from. The panel is
    /// scaled so a point is an Android dp (<see cref="Scale"/>), a bit more on tablets, instead of stretching the phone
    /// layout to whatever the screen measures.
    /// </summary>
    public readonly struct PaseoScreen
    {
        /// <summary>Least air at the sides of the screen.</summary>
        public const float Margin = 18f;

        public readonly float Width, Height, Top, Bottom, Left, Right;
        /// <summary>Radius of the glass's rounded corners; 0 where they are square or unknown.</summary>
        public readonly float Corner;

        public PaseoScreen(float width, float height, float left, float top, float right, float bottom, float corner = 0f)
        {
            Corner = corner;
            Width = width;
            Height = height;
            Left = left;
            Top = top;
            Right = right;
            Bottom = bottom;
        }

        public bool Valid => Width > 0f && Height > 0f;
        public bool Land => Width > Height;
        /// <summary>A phone lying down: little height for anything.</summary>
        public bool ShortLand => Land && Height < 480f;
        /// <summary>A low portrait screen (small or old phones).</summary>
        public bool ShortPortrait => !Land && Height < 700f;
        public bool Tablet => Mathf.Min(Width, Height) >= 500f;

        // Full screen, Android often reports no inset at all on an edge. The rounded corners of the glass and the gesture bar
        // are there all the same, so every edge keeps a minimum of air of its own. Nothing is placed closer than this.
        public float EdgeLeft => Mathf.Max(Left + 8f, Margin);
        public float EdgeRight => Mathf.Max(Right + 8f, Margin);
        public float EdgeTop => Mathf.Max(Top + 10f, Margin);
        public float EdgeBottom => Mathf.Max(Bottom + 12f, 24f);

        public float PlateHeight => ShortLand ? 90f : 100f;
        public float PlateBottom => EdgeBottom;

        /// <summary>Where the bottom sign lives: centred upright, bottom left lying down.</summary>
        public float PlateWidth => Land
            ? Mathf.Max(300f, Mathf.Min(366f, Width - PlateLeft - 300f))
            : Mathf.Min(Width - 2f * Margin, 440f);

        public float PlateLeft => Land ? EdgeLeft : Mathf.Floor((Width - Mathf.Min(Width - 2f * Margin, 440f)) * 0.5f);

        /// <summary>The panel scale (screen pixels per point) for a screen whose short side and dp density are known.</summary>
        public static float Scale(float shortSidePixels, float density)
        {
            // No density (Editor, previews): the phone layout of 390 points on the short side.
            if (!(density > 0f))
                return shortSidePixels / 390f;
            float dp = shortSidePixels / density;
            float factor = dp < 380f ? 0.9f : dp < 600f ? 1f : dp < 720f ? 1.15f : 1.3f;
            return density * factor;
        }

        /// <summary>Radius in pixels of the screen's rounded corners (Android 12 and later); 0 elsewhere.</summary>
        public static float DeviceCornerPixels()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                using var version = new AndroidJavaClass("android.os.Build$VERSION");
                if (version.GetStatic<int>("SDK_INT") < 31)
                    return 0f;
                using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
                using var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
                using var manager = activity.Call<AndroidJavaObject>("getWindowManager");
                using var display = manager.Call<AndroidJavaObject>("getDefaultDisplay");
                // 3 is RoundedCorner.POSITION_BOTTOM_LEFT.
                using var corner = display.Call<AndroidJavaObject>("getRoundedCorner", 3);
                return corner == null || corner.GetRawObject() == System.IntPtr.Zero ? 0f : corner.Call<int>("getRadius");
            }
            catch (AndroidJavaException)
            {
                return 0f;
            }
#else
            return 0f;
#endif
        }

        /// <summary>Android's dp density; 0 elsewhere.</summary>
        public static float DeviceDensity()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            using var player = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
            using var activity = player.GetStatic<AndroidJavaObject>("currentActivity");
            using var resources = activity.Call<AndroidJavaObject>("getResources");
            using var metrics = resources.Call<AndroidJavaObject>("getDisplayMetrics");
            return metrics.Get<float>("density");
#else
            return 0f;
#endif
        }
    }
}
