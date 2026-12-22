#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using UnityEngine;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    // One subscription per AR camera. Global uniforms only affect the facade shader.
    [DisallowMultipleComponent, RequireComponent(typeof(ARCameraManager))]
    public sealed class PaseoFacadeLight : MonoBehaviour
    {
        static readonly int Sun = Shader.PropertyToID("_FacadeSun");
        static readonly int Tint = Shader.PropertyToID("_FacadeTint");
        static readonly Vector3 DefaultSun = new Vector3(-0.46f, 0.84f, 0.37f).normalized;
        static readonly int Sky = Shader.PropertyToID("_FacadeSky");
        static readonly int Ground = Shader.PropertyToID("_FacadeGround");
        static readonly Color SkyDefault = new Color(0.86f, 0.94f, 1.07f);
        static readonly Color GroundDefault = new Color(1.01f, 0.91f, 0.79f);
        static readonly Vector3[] Hemispheres = { Vector3.up, Vector3.down };
        readonly Color[] samples = new Color[2];
        Color sky, ground, targetSky, targetGround;
        float contrast, targetContrast;
        internal static Vector3 SunDirection { get; private set; } = DefaultSun;
        ARCameraManager manager;
        LightEstimation previous, requested;
        Vector3 direction, targetDirection;
        Color tint, targetTint;
        float lastSample;

        void OnEnable()
        {
            if (!PaseoDebug.Enabled) return;
            manager = GetComponent<ARCameraManager>();
            previous = manager.requestedLightEstimation;
            requested = previous | LightEstimation.AmbientColor | LightEstimation.AmbientIntensity |
                LightEstimation.MainLightDirection | LightEstimation.MainLightIntensity |
                LightEstimation.AmbientSphericalHarmonics;
            manager.requestedLightEstimation = requested;
            direction = targetDirection = DefaultSun;
            tint = targetTint = Color.white;
            sky = targetSky = SkyDefault;
            ground = targetGround = GroundDefault;
            contrast = targetContrast = 0.5f;
            manager.frameReceived += OnFrame;
        }

        void OnFrame(ARCameraFrameEventArgs args)
        {
            var sample = args.lightEstimation;
            if (!sample.mainLightDirection.HasValue && !sample.mainLightColor.HasValue &&
                !sample.averageBrightness.HasValue && !sample.colorCorrection.HasValue &&
                !sample.mainLightIntensityLumens.HasValue && !sample.ambientSphericalHarmonics.HasValue) return;
            lastSample = Time.unscaledTime;
            targetSky = SkyDefault;
            targetGround = GroundDefault;
            if (sample.ambientSphericalHarmonics.HasValue)
            {
                sample.ambientSphericalHarmonics.Value.Evaluate(Hemispheres, samples);
                float average = (samples[0].grayscale + samples[1].grayscale) * 0.5f;
                if (average > 0.001f)
                {
                    targetSky = Ambient(samples[0], average, SkyDefault);
                    targetGround = Ambient(samples[1], average, GroundDefault);
                }
            }
            var incoming = sample.mainLightDirection;
            targetDirection = incoming.HasValue && incoming.Value.sqrMagnitude > 0.001f
                ? -incoming.Value.normalized : DefaultSun;
            var color = sample.mainLightColor ?? sample.colorCorrection ?? Color.white;
            float peak = color.maxColorComponent;
            color = peak > 0.001f ? color / peak : Color.white;
            float brightness = sample.averageBrightness ?? 1f;
            if (sample.mainLightIntensityLumens.HasValue)
                brightness = Mathf.Sqrt(Mathf.Max(0, sample.mainLightIntensityLumens.Value) / 1000f);
            targetContrast = incoming.HasValue ? Mathf.SmoothStep(0.26f, 1f, Mathf.Clamp01(brightness - 0.14f)) : 0.5f;
            targetTint = Color.Lerp(Color.white, color, 0.58f) * Mathf.Clamp(brightness, 0.62f, 1.32f);
        }

        static Color Ambient(Color value, float average, Color fallback)
        {
            value /= average;
            return Color.Lerp(fallback, new Color(Mathf.Clamp(value.r, 0.36f, 1.58f),
                Mathf.Clamp(value.g, 0.36f, 1.58f), Mathf.Clamp(value.b, 0.36f, 1.58f)), 0.72f);
        }

        void Update()
        {
            if (!manager) return;
            float t = 1 - Mathf.Exp(-Time.unscaledDeltaTime * 3);
            bool fresh = Time.unscaledTime - lastSample < 1.5f;
            direction = Vector3.Slerp(direction, fresh ? targetDirection : DefaultSun, t);
            tint = Color.Lerp(tint, fresh ? targetTint : Color.white, t);
            sky = Color.Lerp(sky, fresh ? targetSky : SkyDefault, t);
            ground = Color.Lerp(ground, fresh ? targetGround : GroundDefault, t);
            contrast = Mathf.Lerp(contrast, fresh ? targetContrast : 0.5f, t);
            SunDirection = direction;
            Shader.SetGlobalVector(Sky, new Vector4(sky.r, sky.g, sky.b, 1));
            Shader.SetGlobalVector(Ground, new Vector4(ground.r, ground.g, ground.b, 1));
            Shader.SetGlobalVector(Sun, new Vector4(direction.x, direction.y, direction.z, contrast));
            Shader.SetGlobalVector(Tint, new Vector4(tint.r, tint.g, tint.b, 1));
        }

        void OnDisable()
        {
            if (manager)
            {
                manager.frameReceived -= OnFrame;
                if (manager.requestedLightEstimation == requested) manager.requestedLightEstimation = previous;
            }
            SunDirection = DefaultSun;
            Shader.SetGlobalVector(Sky, Vector4.zero);
            Shader.SetGlobalVector(Ground, Vector4.zero);
            Shader.SetGlobalVector(Sun, Vector4.zero);
            Shader.SetGlobalVector(Tint, Vector4.zero);
        }
    }
}
#endif
