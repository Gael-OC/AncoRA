// Lightweight image-free PBR shader for original Blender-authored historic buildings (e.g. Barrio Ingles 1950).
// Works without scene lights or reflection probes (PaseoIngenieria has none), preserves _Reveal build/tear-down
// animation and PaseoClipForeground ARCore depth occlusion, and uses a SINGLE unified variant (zero keyword switches)
// with all UnityPerMaterial fields declared as float/float4 for strict SRP Batcher safety across Metal and Android GPUs.
Shader "AncoRA/Paseo/EdificioPBR"
{
    Properties
    {
        _BaseColor ("Color", Color) = (1, 1, 1, 1)
        _BaseMap ("Texture", 2D) = "white" {}
        [NoScaleOffset] _BumpMap ("Normal Map", 2D) = "bump" {}
        _BumpScale ("Normal Scale", Float) = 1.0
        _Metallic ("Metallic", Range(0, 1)) = 0.0
        _Smoothness ("Smoothness", Range(0, 1)) = 0.3
        _UseVertexAO ("Use Vertex AO", Range(0, 1)) = 1.0
        _IsGlass ("Is Glass", Range(0, 1)) = 0.0
        _EmissionColor ("Emission", Color) = (0, 0, 0, 1)
        _Reveal ("Reveal", Range(0, 1)) = 1
        // Front faces only; PaseoMapContent draws both while the building rises, to show its inside.
        [HideInInspector] _Cull ("Cull", Float) = 2
        _RevealRange ("Reveal bottom and top (object y)", Vector) = (-0.6, 0.85, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Transparent+10" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Name "EdificioPBR"
            ZWrite On
            ZTest LEqual
            Cull [_Cull]

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "PaseoOcclusion.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseColor;
                float4 _BaseMap_ST;
                float4 _EmissionColor;
                float4 _RevealRange;
                float _BumpScale;
                float _Metallic;
                float _Smoothness;
                float _UseVertexAO;
                float _IsGlass;
                float _Reveal;
            CBUFFER_END

            TEXTURE2D(_BaseMap);
            SAMPLER(sampler_BaseMap);
            TEXTURE2D(_BumpMap);
            SAMPLER(sampler_BumpMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
                float4 color : COLOR;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 normalWS : TEXCOORD0;
                float eyeDepth : TEXCOORD1;
                float4 screenPosition : TEXCOORD2;
                float objectY : TEXCOORD3;
                float3 positionWS : TEXCOORD4;
                float2 uv : TEXCOORD5;
                float3 vertexAO : TEXCOORD6;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.screenPosition = ComputeScreenPos(output.positionCS);
                output.normalWS = TransformObjectToWorldNormal(input.normalOS);
                output.positionWS = TransformObjectToWorld(input.positionOS.xyz);
                output.eyeDepth = -TransformWorldToView(output.positionWS).z;
                output.objectY = input.positionOS.y;
                output.uv = TRANSFORM_TEX(input.uv, _BaseMap);
                output.vertexAO = input.color.rgb;
                return output;
            }

            // Screen-space cotangent frame (no mesh tangents needed; accurate under non-uniform building scale).
            float3 PerturbNormal(float3 N, float3 worldPos, float2 uv, float3 tangentNormal)
            {
                float3 dp1 = ddx(worldPos);
                float3 dp2 = ddy(worldPos);
                float2 duv1 = ddx(uv);
                float2 duv2 = ddy(uv);
                float3 dp2perp = cross(dp2, N);
                float3 dp1perp = cross(N, dp1);
                float3 T = dp2perp * duv1.x + dp1perp * duv2.x;
                float3 B = dp2perp * duv1.y + dp1perp * duv2.y;
                float maxLen = max(dot(T, T), dot(B, B));
                if (maxLen < 1e-8)
                    return N;
                float invMax = rsqrt(maxLen);
                return normalize(T * (tangentNormal.x * invMax) + B * (tangentNormal.y * invMax) + N * tangentNormal.z);
            }

            // Procedural Coquimbo coastal afternoon sky for reflections without requiring reflection probes.
            float3 CoastalSky(float3 dir)
            {
                float ady = abs(dir.y);
                float horizon = pow(max(1.0 - ady, 0.0001), 4.0);
                float3 zenith = float3(0.14, 0.34, 0.62);
                float3 haze = float3(0.66, 0.71, 0.75);
                float3 ground = float3(0.13, 0.12, 0.10);
                float upT = saturate(pow(max(dir.y, 0.0001), 0.55));
                float dnT = saturate(ady * 2.5);
                float3 sky = dir.y >= 0.0 ? lerp(haze, zenith, upT) : lerp(haze * 0.65, ground, dnT);
                return lerp(sky, haze * 1.12, horizon * 0.35);
            }

            half4 Frag(Varyings input, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                PaseoClipForeground(input.screenPosition, input.eyeDepth);
                float edge = 0.0;
                if (_Reveal < 0.999)
                {
                    float3 cell = floor(input.positionWS * 2.0);
                    float jitter = frac(sin(dot(cell, float3(12.9898, 78.233, 37.719))) * 43758.5453) - 0.5;
                    float cut = lerp(_RevealRange.x, _RevealRange.y, _Reveal) + jitter * 0.05;
                    float below = cut - input.objectY;
                    clip(below);
                    edge = 1.0 - saturate(below / 0.04);
                }

                float3 albedo = _BaseColor.rgb * SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).rgb;
                if (!IS_FRONT_VFACE(face, true, false))
                {
                    float3 insideCol = albedo * 0.28;
                    return half4(lerp(insideCol, float3(1.0, 0.82, 0.45), edge), 1.0);
                }

                float3 N = normalize(input.normalWS);
                float3 tsN = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, input.uv), _BumpScale);
                N = PerturbNormal(N, input.positionWS, input.uv, tsN);

                float3 V = normalize(_WorldSpaceCameraPos - input.positionWS);
                float3 L = normalize(float3(0.46, 0.62, 0.63));
                float3 Lfill = normalize(float3(-0.62, 0.35, -0.70));
                float3 H = normalize(L + V);

                float NdotL = saturate(dot(N, L));
                float NdotV = max(saturate(dot(N, V)), 0.001);
                float NdotH = saturate(dot(N, H));
                float VdotH = saturate(dot(V, H));
                float fillN = saturate(dot(N, Lfill) * 0.5 + 0.5);
                float3 ao = lerp(float3(1.0, 1.0, 1.0), saturate(input.vertexAO), _UseVertexAO);
                float3 R = reflect(-V, N);

                // Standard opaque PBR term
                float metallic = saturate(_Metallic);
                float roughness = max(0.08, 1.0 - saturate(_Smoothness));
                float a = roughness * roughness;
                float a2 = a * a;
                float denom = (NdotH * NdotH * (a2 - 1.0) + 1.0);
                float D = a2 / max(3.14159 * denom * denom, 0.0001);
                float k = (roughness + 1.0);
                k = (k * k) * 0.125;
                float G = (NdotV / (NdotV * (1.0 - k) + k)) * (NdotL / (NdotL * (1.0 - k) + k));
                float3 F0 = lerp(float3(0.04, 0.04, 0.04), albedo, metallic);
                float3 F = F0 + (1.0 - F0) * pow(max(1.0 - VdotH, 0.0001), 5.0);
                float3 specBRDF = (D * G * F) / max(4.0 * NdotV * NdotL, 0.001);
                float3 kD = (1.0 - F) * (1.0 - metallic);
                float3 sunColor = float3(1.95, 1.72, 1.40);
                float3 direct = (kD * albedo / 3.14159 + specBRDF) * sunColor * NdotL;
                float skyW = N.y * 0.5 + 0.5;
                float3 hemi = lerp(float3(0.28, 0.24, 0.20), float3(0.50, 0.58, 0.70), skyW);
                float3 ambient = albedo * kD * (hemi * 0.90 + fillN * float3(0.20, 0.22, 0.26)) * ao;
                float3 env = CoastalSky(R) * (1.0 - roughness * 0.72);
                float3 Fenv = F0 + (max(float3(1.0 - roughness, 1.0 - roughness, 1.0 - roughness), F0) - F0) * pow(max(1.0 - NdotV, 0.0001), 5.0);
                float3 envTerm = env * Fenv * lerp(0.55, 1.0, metallic) * ao;
                float3 opaqueCol = direct * lerp(0.55, 1.0, ao) + ambient + envTerm + _EmissionColor.rgb;

                // Reflective historic glass term (branch-free blend by _IsGlass)
                float curtain = 0.72 + 0.28 * sin(input.uv.x * 22.0);
                float3 interior = float3(0.015, 0.028, 0.036) * curtain;
                float3 skyRefl = CoastalSky(normalize(float3(R.x, abs(R.y) * 0.65 + 0.22, R.z)));
                float fresnel = 0.20 + 0.72 * pow(max(1.0 - NdotV, 0.0001), 3.0);
                float gSpec = pow(max(NdotH, 0.0001), 140.0) * 2.4 * NdotL;
                float3 glassCol = lerp(interior, skyRefl * 0.92, fresnel) + float3(1.0, 0.95, 0.86) * gSpec;

                float3 color = lerp(opaqueCol, glassCol, saturate(_IsGlass));
                return half4(lerp(color, float3(1.0, 0.82, 0.45), edge), 1.0);
            }
            ENDHLSL
        }
    }
}
