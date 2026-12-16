// Building boxes use overlay rendering by default. The campus offline build opts into depth testing.
Shader "AncoRA/Paseo/Caja"
{
    Properties
    {
        _BaseColor ("Color", Color) = (1, 0.9, 0.1, 1)
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Culling", Float) = 0
        [Enum(UnityEngine.Rendering.BlendMode)] _SrcBlend ("Src blend", Float) = 1
        [Enum(UnityEngine.Rendering.BlendMode)] _DstBlend ("Dst blend", Float) = 0
        [Enum(Off, 0, On, 1)] _ZWrite ("ZWrite", Float) = 1
        [Enum(UnityEngine.Rendering.CompareFunction)] _ZTest ("ZTest", Float) = 8
        [Toggle] _UseRealDepth ("Oclusión cercana", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "Caja"
            Blend [_SrcBlend] [_DstBlend]
            ZWrite [_ZWrite]
            ZTest [_ZTest]
            Cull [_Cull]

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "PaseoOcclusion.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _BaseColor;
                float _UseRealDepth;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float4 screenPosition : TEXCOORD0;
                float eyeDepth : TEXCOORD1;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.screenPosition = ComputeScreenPos(output.positionCS);
                output.eyeDepth = -TransformWorldToView(TransformObjectToWorld(input.positionOS.xyz)).z;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                if (_UseRealDepth > 0.5)
                    PaseoClipForeground(input.screenPosition, input.eyeDepth);
                return _BaseColor;
            }
            ENDHLSL
        }
    }
}
