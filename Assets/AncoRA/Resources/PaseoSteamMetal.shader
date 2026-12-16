Shader "AncoRA/Paseo/Ferrocarril"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Transparent+10" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            ZWrite On
            ZTest LEqual
            Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"
            #include "../Paseo/_Materiales/PaseoOcclusion.hlsl"

            struct Input { float3 position : POSITION; float3 normal : NORMAL; half4 color : COLOR; };
            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 localPos : TEXCOORD0;
                half3 normal : TEXCOORD1;
                float3 view : TEXCOORD2;
                float4 screen : TEXCOORD3;
                half3 paint : COLOR;
            };
            Varyings Vert(Input v)
            {
                Varyings o;
                float3 world = TransformObjectToWorld(v.position);
                o.position = TransformWorldToHClip(world);
                o.localPos = v.position;
                o.normal = TransformObjectToWorldNormal(v.normal);
                o.view = GetWorldSpaceViewDir(world);
                o.screen = ComputeScreenPos(o.position);
                o.paint = v.color.rgb;
                return o;
            }
            // Object-space patina follows each car and wheel, even if the AR origin changes.
            float Grain(float3 p)
            {
                p = frac(p * 0.1031);
                p += dot(p, p.zyx + 31.32);
                return frac((p.x + p.y) * p.z);
            }
            float Mottle(float3 p)
            {
                float3 q = floor(p), f = smoothstep(0.0, 1.0, frac(p));
                float3 x = float3(1,0,0), y = x.zxy, z = x.yzx;
                return lerp(
                    lerp(lerp(Grain(q), Grain(q+x), f.x), lerp(Grain(q+y), Grain(q+x+y), f.x), f.y),
                    lerp(lerp(Grain(q+z), Grain(q+x+z), f.x), lerp(Grain(q+y+z), Grain(q+x+y+z), f.x), f.y), f.z);
            }
            half4 Frag(Varyings i) : SV_Target
            {
                PaseoClipForeground(i.screen, i.screen.w);
                half3 n = normalize(i.normal), v = normalize(i.view);
                half3 light = normalize(half3(-0.46, 0.84, 0.37));
                float coarse = Mottle(i.localPos * float3(14, 5, 13));
                float dust = Mottle(i.localPos * 79);
                float grain = Grain(floor(i.localPos * 510));
                float oxide = smoothstep(0.56, 0.91, coarse * 0.62 + dust * 0.25 + grain * 0.13);
                half3 c = i.paint * (0.72 + 0.43 * dot(n, light));
                c *= 0.63 + 0.42 * coarse + 0.31 * dust + 0.23 * (grain - 0.5);
                c += half3(0.126, 0.06, 0.017) * oxide;
                half sky = pow(saturate(reflect(-v,n).y), 4.0);
                half spec = pow(saturate(dot(n, normalize(v + light))), 26.0);
                c += half3(0.85,0.91,1.0) * (sky * 0.127 + spec * 0.36) * (0.35 + 0.65 * dust);
                if (i.paint.r > 0.99) c = half3(1.38, 1.2, 0.85);
                #ifndef UNITY_COLORSPACE_GAMMA
                    c = SRGBToLinear(max(c, 0.0));
                #endif
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}
