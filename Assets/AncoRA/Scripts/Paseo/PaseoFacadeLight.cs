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
                LightEstimation.MainLightDirection | LightEstimation.MainLightIntensity;
            manager.requestedLightEstimation = requested;
            direction = targetDirection = DefaultSun;
            tint = targetTint = Color.white;
            manager.frameReceived += OnFrame;
        }

        void OnFrame(ARCameraFrameEventArgs args)
        {
            var sample = args.lightEstimation;
            if (!sample.mainLightDirection.HasValue && !sample.mainLightColor.HasValue &&
                !sample.averageBrightness.HasValue && !sample.colorCorrection.HasValue &&
                !sample.mainLightIntensityLumens.HasValue) return;
            lastSample = Time.unscaledTime;
            var incoming = sample.mainLightDirection;
            targetDirection = incoming.HasValue && incoming.Value.sqrMagnitude > 0.001f
                ? -incoming.Value.normalized : DefaultSun;
            var color = sample.mainLightColor ?? sample.colorCorrection ?? Color.white;
            float peak = color.maxColorComponent;
            color = peak > 0.001f ? color / peak : Color.white;
            float brightness = sample.averageBrightness ?? 1f;
            if (sample.mainLightIntensityLumens.HasValue)
                brightness = Mathf.Sqrt(Mathf.Max(0, sample.mainLightIntensityLumens.Value) / 1000f);
            targetTint = Color.Lerp(Color.white, color, 0.58f) * Mathf.Clamp(brightness, 0.62f, 1.32f);
        }

        void Update()
        {
            if (!manager) return;
            float t = 1 - Mathf.Exp(-Time.unscaledDeltaTime * 3);
            bool fresh = Time.unscaledTime - lastSample < 1.5f;
            direction = Vector3.Slerp(direction, fresh ? targetDirection : DefaultSun, t);
            tint = Color.Lerp(tint, fresh ? targetTint : Color.white, t);
            Shader.SetGlobalVector(Sun, new Vector4(direction.x, direction.y, direction.z, 1));
            Shader.SetGlobalVector(Tint, new Vector4(tint.r, tint.g, tint.b, 1));
        }

        void OnDisable()
        {
            if (manager)
            {
                manager.frameReceived -= OnFrame;
                if (manager.requestedLightEstimation == requested) manager.requestedLightEstimation = previous;
            }
            Shader.SetGlobalVector(Sun, Vector4.zero);
            Shader.SetGlobalVector(Tint, Vector4.zero);
        }
    }
}
#endif
