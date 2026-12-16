Shader "AncoRA/Paseo/Humo"
{
    SubShader
    {
        Tags { "Queue"="Transparent+20" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "../Paseo/_Materiales/PaseoOcclusion.hlsl"

            struct Input { float3 position : POSITION; half4 color : COLOR; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 position : SV_POSITION;
                half4 color : COLOR;
                float2 uv : TEXCOORD0;
                float4 screen : TEXCOORD1;
            };
            Varyings Vert(Input v)
            {
                Varyings o;
                o.position = TransformObjectToHClip(v.position);
                o.screen = ComputeScreenPos(o.position);
                o.color = v.color;
                o.uv = 2 * v.uv - 1;
                return o;
            }
            half4 Frag(Varyings v) : SV_Target
            {
                PaseoClipForeground(v.screen, v.screen.w);
                float2 p = v.uv;
                p += 0.09 * sin(6 * p.yx + 2 * sin(4 * p));
                half density = 1 - smoothstep(0.02, 0.95, dot(p, p));
                return half4(v.color.rgb * (1 + 0.18 * p.y), v.color.a * density);
            }
            ENDHLSL
        }
    }
}
