#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using UnityEngine;
using UnityEngine.Rendering;

namespace AncorRA.AR
{
    // Project just this facade in local metres. Changes of camera position do not require a redraw.
    [DisallowMultipleComponent]
    public sealed class PaseoFacadeShadow : MonoBehaviour
    {
        const int Resolution = 1024;
        static readonly int Map = Shader.PropertyToID("_FacadeDepth");
        static readonly int Projection = Shader.PropertyToID("_SunProjection");
        static readonly int Scale = Shader.PropertyToID("_ShadowScale");
        Mesh mesh;
        Material finish, contact;
        Vector3 metres, lastSun;
        RenderTexture depth;
        int caster;
        float nextCheck;

        internal void Configure(Mesh source, Material surface, Material ground, Vector3 size)
        {
            mesh = source;
            finish = surface;
            contact = ground;
            metres = size;
            caster = surface.FindPass("FacadeDepth");
        }

        void LateUpdate()
        {
            if (!finish || !mesh || caster < 0 || Time.unscaledTime < nextCheck) return;
            nextCheck = Time.unscaledTime + 0.2f;
            var sun = transform.InverseTransformDirection(PaseoFacadeLight.SunDirection).normalized;
            if (depth && depth.IsCreated() && Vector3.Dot(lastSun, sun) > 0.99965f) return;
            if (!depth)
            {
                if (!SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.RHalf) ||
                    !SystemInfo.SupportsBlendingOnRenderTextureFormat(RenderTextureFormat.RHalf))
                {
                    enabled = false;
                    return;
                }
                depth = new RenderTexture(Resolution, Resolution, 0, RenderTextureFormat.RHalf, RenderTextureReadWrite.Linear)
                {
                    name = "Paseo facade depth", filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp
                };
            }
            if (!depth.IsCreated() && !depth.Create())
            {
                enabled = false;
                return;
            }

            float span = metres.magnitude + 4f;
            // Align rows with the longer roof edge to keep fine horizontal shadows stable.
            var edge = Mathf.Abs(sun.x) < 0.88f ? Vector3.right : Vector3.forward;
            var rotation = Quaternion.LookRotation(sun, Vector3.Cross(sun, edge));
            var matrix = Matrix4x4.Rotate(Quaternion.Inverse(rotation));
            var scale = new Vector4(1f / span, 1f / Resolution, span / Resolution, 1);
            finish.SetMatrix(Projection, matrix);
            finish.SetVector(Scale, scale);
            // The caster never samples the texture it is writing.
            finish.SetTexture(Map, null);
            using (var cmd = new CommandBuffer { name = "Paseo facade depth" })
            {
                cmd.SetRenderTarget(depth);
                cmd.ClearRenderTarget(false, true, Color.clear);
                cmd.DrawMesh(mesh, Matrix4x4.identity, finish, 0, caster);
                Graphics.ExecuteCommandBuffer(cmd);
            }
            finish.SetTexture(Map, depth);
            contact.SetMatrix(Projection, matrix);
            contact.SetVector(Scale, scale);
            contact.SetTexture(Map, depth);
            lastSun = sun;
        }

        static void ClearShadow(Material material)
        {
            if (!material) return;
            material.SetVector(Scale, Vector4.zero);
            material.SetTexture(Map, null);
        }

        void OnDisable()
        {
            ClearShadow(finish);
            ClearShadow(contact);
            if (depth)
            {
                depth.Release();
                Destroy(depth);
                depth = null;
            }
            nextCheck = 0;
        }
    }
}
#endif
