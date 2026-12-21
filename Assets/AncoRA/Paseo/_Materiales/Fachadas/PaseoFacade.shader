Shader "AncoRA/Paseo/Fachadas"
{
    Properties
    {
        _Meters ("Size and era", Vector) = (1,1,1,0)
        _Reveal ("Reveal", Range(0,1)) = 1
        _RevealRange ("Reveal range", Vector) = (-0.5,0.5,0,0)
        [NoScaleOffset] _Map0 ("worn_plaster_wall Color", 2D) = "white" {}
        [NoScaleOffset] _Map1 ("worn_plaster_wall Normal", 2D) = "white" {}
        [NoScaleOffset] _Map2 ("worn_plaster_wall ARM", 2D) = "white" {}
        [NoScaleOffset] _Map3 ("concrete_wall_005 Color", 2D) = "white" {}
        [NoScaleOffset] _Map4 ("concrete_wall_005 Normal", 2D) = "white" {}
        [NoScaleOffset] _Map5 ("concrete_wall_005 ARM", 2D) = "white" {}
        [NoScaleOffset] _Map6 ("red_brick Color", 2D) = "white" {}
        [NoScaleOffset] _Map7 ("red_brick Normal", 2D) = "white" {}
        [NoScaleOffset] _Map8 ("red_brick ARM", 2D) = "white" {}
        [NoScaleOffset] _Map9 ("wood_table_001 Color", 2D) = "white" {}
        [NoScaleOffset] _Map10 ("wood_table_001 Normal", 2D) = "white" {}
        [NoScaleOffset] _Map11 ("wood_table_001 ARM", 2D) = "white" {}
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Transparent+10" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            ZWrite On
            Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"
            #include "../PaseoOcclusion.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Meters, _RevealRange;
                float _Reveal;
            CBUFFER_END
            float4 _FacadeSun, _FacadeTint;
            TEXTURE2D(_Map0);
            TEXTURE2D(_Map1);
            TEXTURE2D(_Map2);
            TEXTURE2D(_Map3);
            TEXTURE2D(_Map4);
            TEXTURE2D(_Map5);
            TEXTURE2D(_Map6);
            TEXTURE2D(_Map7);
            TEXTURE2D(_Map8);
            TEXTURE2D(_Map9);
            TEXTURE2D(_Map10);
            TEXTURE2D(_Map11);
            SAMPLER(sampler_Map0);
            #define SAMPLE_MAP(T, uv) SAMPLE_TEXTURE2D_GRAD(T, sampler_Map0, uv, gradX, gradY).rgb
            #ifdef UNITY_COLORSPACE_GAMMA
                #define BASE(T, uv) SAMPLE_MAP(T, uv)
            #else
                #define BASE(T, uv) LinearToSRGB(SAMPLE_MAP(T, uv))
            #endif
            struct Input
            {
                float3 position : POSITION;
                float3 normal : NORMAL;
                float4 room : TEXCOORD0;
                half4 paint : COLOR;
            };
            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 p : TEXCOORD0;
                half3 n : TEXCOORD1;
                float3 eye : TEXCOORD2;
                float4 room : TEXCOORD3;
                float4 screen : TEXCOORD4;
                half4 paint : COLOR;
            };

            Varyings Vert(Input v)
            {
                Varyings o;
                o.position = TransformObjectToHClip(v.position);
                o.screen = ComputeScreenPos(o.position);
                o.p = v.position * _Meters.xyz;
                o.n = normalize(v.normal / _Meters.xyz);
                o.eye = TransformWorldToObject(GetCameraPositionWS()) * _Meters.xyz;
                o.room = v.room;
                o.paint = v.paint;
                return o;
            }

            float Hash(float2 p)
            {
                float3 q = frac(p.xyx * float3(0.1031,0.1030,0.0973));
                q += dot(q, q.yzx + 33.33);
                return frac((q.x + q.y) * q.z);
            }

            // Intersect the refracted sight line with a room extending behind the whole opening.
            // Divided panes and transoms share the same centre, including as the camera moves.
            float3 Interior(float4 room, float3 view, float seed, float era)
            {
                float2 slope = -view.xy / max(0.23, view.z);
                float2 halfSize = room.zw * 0.5 + float2(0.36, 0.48);
                float2 start = room.xy - float2(0, room.w * 0.5);
                float2 reach = (halfSize - sign(slope) * start) / max(abs(slope), float2(0.001,0.001));
                float depth = 2.4 + 1.7 * seed;
                float travel = min(depth, min(reach.x, reach.y));
                float2 hit = start + slope * travel;
                float2 at = hit / halfSize;
                float3 wall = lerp(float3(0.52,0.44,0.32), float3(0.33,0.43,0.46), seed);
                if (reach.x < depth && reach.x < reach.y) wall *= 0.59;
                else if (reach.y < depth) wall *= at.y > 0 ? 0.49 : 0.32;
                else
                {
                    // Bookcase with alternating shelves, a framed picture and a strip of daylight.
                    // Alternate furniture placement and leave some rooms unfurnished.
                    at.x *= seed < 0.5 ? -1 : 1;
                    float2 shelf = (at + float2(0.94,0.91)) * float2(1.52,0.82 + seed * 0.21);
                    if (seed > 0.25 && all(shelf > 0) && all(shelf < 1))
                    {
                        float row = frac(shelf.y * 4);
                        float spine = Hash(floor(shelf * float2(15,4)) + seed);
                        wall = float3(0.25,0.16,0.105) * (0.45 + spine);
                        if (row > 0.58 + 0.35 * spine) wall *= 0.35;
                        if (row < 0.075) wall = float3(0.37,0.25,0.15);
                    }
                    float2 frame = abs(at - float2(0.32 + seed * 0.16,0.08 + seed * 0.24));
                    if (seed < 0.61 && frame.x < 0.31 && frame.y < 0.26)
                        wall *= frame.x < 0.276 && frame.y < 0.217 ? 1.4 : 0.22;
                    wall *= 0.64 + 0.38 * smoothstep(-0.45,0.71,at.x + 0.35 * at.y);
                }
                // A nearer desk gives a second parallax plane.
                float2 desk = (start + slope * 1.1) / halfSize;
                if (seed > 0.15 && travel > 1.1 && abs(desk.x + 0.25 - 0.5 * seed) < 0.62 && desk.y < -0.42)
                    wall = float3(0.21,0.14,0.09) * (desk.y > -0.49 ? 1.55 : 0.52);
                float curtain = abs(room.x) / max(room.z,0.1);
                if (seed > 0.66 && curtain > 0.29 + 0.12 * seed)
                {
                    float folds = 0.46 + 0.17 * sin(52 * room.x) + 0.08 * sin(83 * room.x);
                    wall = float3(1,0.885,0.72) * folds;
                }
                return wall * (0.54 + 0.58 * seed + 0.035 * era);
            }

            float3 Pane(float2 panelOrigin, float4 room, float3 view, float3 tint, float era, float3 sun, float detail)
            {
                float seed = Hash(floor(panelOrigin * 2 + 0.13));
                float3 inside = tint * 0.45;
                if (room.z > 0.1 && detail > 0)
                    inside = lerp(inside, Interior(room, view, seed, era), detail);
                float3 r = float3(-view.xy, view.z);
                float az = r.x / max(0.18, r.z);
                float horizon = 0.068 + 0.043 * sin(az * 6) + 0.024 * sin(az * 14);
                float sky = smoothstep(horizon - 0.042, horizon + 0.05, r.y);
                float3 outside = lerp(float3(0.39,0.34,0.265), float3(0.81,0.88,0.93), sky);
                outside *= 1 - 0.25 * saturate(r.y);
                outside += float3(1,0.86,0.66) * pow(saturate(dot(r,sun)), 96.0);
                float fresnel = pow(1 - saturate(view.z), 5.0);
                float reflectivity = saturate(0.22 + 0.092 * era + 0.18 * sky + 0.50 * fresnel);
                // The broken line of opposite eaves drifts across the glass as the observer moves.
                float2 reflected = r.xy / max(0.31, r.z);
                float roof = 0.17 + 0.05 * floor(1.7 * reflected.x + 0.45);
                float facade = smoothstep(-0.12,0.04,reflected.y) *
                    (1 - smoothstep(roof - 0.01, roof + 0.021, reflected.y));
                float2 grid = frac(reflected * float2(7.5,6) + 0.07);
                float frame = smoothstep(0.29, 0.38, max(abs(grid.x - 0.5),abs(grid.y - 0.5)));
                float3 opposite = lerp(float3(0.31,0.37,0.40), float3(0.81,0.72,0.60), frame);
                outside = lerp(outside, opposite, 0.64 * facade);
                float3 glass = lerp(inside * 0.86 + tint * 0.22, outside, saturate(reflectivity + 0.1));
                return glass * float3(0.80,0.91,0.97);
            }

            float3 Facade(float3 p, float3 n, float3 view, float4 room, float4 paint, float4 dims, float3 sun, float distanceToEye)
            {
                float era = dims.w;
                float h = p.y + dims.y * 0.5;
                float code = floor(paint.a * 255 + 0.5);
                float3 up = abs(n.y) > 0.95 ? float3(0,0,1) : float3(0,1,0);
                float3 right = normalize(cross(up, n));
                up = cross(n, right);
                float2 coord = float2(dot(p, right), dot(p, up));
                float2 offset = abs(p.xz) - dims.xz * 0.5;
                float recess = max(offset.x,offset.y);
                float contact = lerp(0.68,1.0,smoothstep(-0.21,0.07,recess));
                float top = dims.y - h;
                float storey = dims.y > 6 ? 2 : 1;
                float lip = era < 0.5 ? (dims.y < 6.0 ? 0.82 : 0.69) : 0.38;
                float level = (dims.y - lip) / storey;
                float beneath = level - h;
                float lintel = 1 - smoothstep(0.0,0.38,abs(top - lip - 0.1));
                float floorShadow = smoothstep(-0.12,0.03,beneath) * (1 - smoothstep(0.04,0.54,beneath));
                float front = smoothstep(-0.34,-0.14,offset.y);
                float gallery = era == 1 ? front * smoothstep(0.25,2.8,h) * (1 - smoothstep(2.92,3.08,h)) : 0;
                float shelter = saturate(1 - smoothstep(0.12,0.69,recess));
                float shade = 1 - shelter * saturate(0.4 * lintel + 0.43 * floorShadow + 0.56 * gallery);
                float3 tint = paint.rgb;
                if (era < 0.5 && code == 0 && recess > 0.014)
                    tint *= 1.04;

                // Derivatives must be evaluated before diverging into glass and opaque paths.
                float2 metres = code == 2 ? float2(1.71,1.72) : code == 4 ? float2(1.08,2.36)
                    : code >= 8 ? float2(2.7,2.7) : float2(3.93,3.93);
                float2 uv = coord / metres;
                float2 gradX = ddx(uv), gradY = ddy(uv);
                float3 result = tint;
                if (code == 1)
                {
                    float3 eye = float3(dot(view,right), dot(view,up), dot(view,n));
                    float3 lightDir = float3(dot(sun,right), dot(sun,up), dot(sun,n));
                    float detail = 1 - smoothstep(17,38,distanceToEye);
                    float3 glass = Pane(coord - room.xy, room, eye, tint, era, lightDir, detail);
                    float2 edge = float2(0.5 * room.z - abs(room.x), min(room.y,room.w - room.y));
                    // Project the upper and side reveals onto the recessed pane.
                    float2 projected = room.xy + lightDir.xy * (0.18 / max(0.18,lightDir.z));
                    float2 gap = float2(0.5 * room.z - abs(projected.x),room.w - projected.y);
                    float shadow = smoothstep(-0.06,0.04,min(gap.x,gap.y));
                    float border = room.z > 0 ? smoothstep(0,0.14,min(edge.x,edge.y)) : 1;
                    if (room.z > 0 && lightDir.z > 0) glass *= 0.71 + 0.29 * shadow;
                    result = glass * (0.70 + 0.30 * border) * (0.6 + 0.4 * shade);
                }
                else
                {
                    float3 baseColor = tint, data = float3(1,0.8,0), bump = float3(0.5,0.5,1);

                    float metal = 0;
                    float relief = 0.62;
                    float wear = 1 - smoothstep(0.02,0.89,h);
                    if (code == 2)
                    {
                        baseColor = BASE(_Map6, uv) * float3(1.09,1.01,0.96);
                        bump = SAMPLE_MAP(_Map7, uv);
                        data = SAMPLE_MAP(_Map8, uv);
                        relief = 0.96;
                    }
                    else if (code == 4)
                    {
                        float3 wood = BASE(_Map9, uv);
                        baseColor = tint * (0.62 + 1.96 * wood.r);
                        bump = SAMPLE_MAP(_Map10, uv);
                        data = SAMPLE_MAP(_Map11, uv);
                        data.g = clamp(data.g + 0.21,0.34,0.78);
                    }
                    else if (code == 8 || code == 16 || code == 32)
                    {
                        float3 cement = BASE(_Map3, uv);
                        bump = SAMPLE_MAP(_Map4, uv);
                        data = SAMPLE_MAP(_Map5, uv);
                        baseColor = tint * (0.48 + 1.21 * cement.g);
                        if (code == 16)
                        {
                            metal = era == 2 ? 0.74 : 0.46;
                            data.g = 0.27 + 0.18 * cement.g;
                            relief = 0.07;
                        }
                        else if (code == 32)
                        {
                            float fold = sin(coord.x * 34 + 0.25 * sin(coord.y * 4));
                            baseColor *= 0.93 + 0.085 * fold;
                            bump.x += 0.19 * fold;
                            data.g = 0.96;
                        }
                    }
                    else
                    {
                        float3 stucco = BASE(_Map0, uv);
                        bump = SAMPLE_MAP(_Map1, uv);
                        data = SAMPLE_MAP(_Map2, uv);
                        gradX = gradX.yx * 0.69;
                        gradY = gradY.yx * 0.69;
                        uv = uv.yx * 0.69;
                        float3 wash = BASE(_Map3, uv);
                        float wearMask = smoothstep(0.32,0.49,wash.g);
                        float age = era < 0.5 ? 0.39 : era == 1 ? 0.26 : 0.065;
                        float chip = saturate((0.46 - stucco.g) * 5.2) * age * (1 + 0.98 * wear);
                        float stain = lerp(wash.g - 0.39, stucco.g - 0.54, 0.44 + wearMask * 0.26);
                        baseColor = lerp(tint * (1 + (0.14 + 0.75 * age) * stain), stucco * 1.32, chip * (0.33 + 0.23 * wearMask));
                        relief = age * 0.67;
                    }

                    // Distance fades normal detail while keeping the scanned colour at lower mip levels.
                    float2 xy = (bump.xy * 2 - 1) * relief * (1 - smoothstep(16,45,distanceToEye));
                    float3 normal = normalize(n + xy.x * right + xy.y * up);
                    float rough = clamp(data.g,0.24,0.98);
                    float3 halfDir = normalize(sun + view);
                    float nl = saturate(dot(normal,sun));
                    float nv = max(0.05, saturate(dot(normal,view)));
                    float nh = saturate(dot(normal,halfDir));
                    float vh = saturate(dot(view,halfDir));
                    float a2 = rough * rough * rough * rough;
                    float denom = nh * nh * (a2 - 1) + 1;
                    float distribution = a2 / (3.14159 * denom * denom);
                    float k = (rough + 1) * (rough + 1) / 8;
                    float geometry = 0.25 / ((nl * (1-k) + k) * (nv * (1-k) + k));
                    float3 albedo = baseColor * baseColor;
                    float3 f0 = lerp(float3(0.04,0.04,0.04), albedo, metal);
                    float3 fresnel = f0 + (1 - f0) * pow(1 - vh, 5.0);
                    float3 spec = min(float3(1,1,1), fresnel * distribution * geometry);
                    float hemi = 0.48 + 0.19 * normal.y;
                    float3 indirect = albedo * hemi * float3(0.94,0.98,1.05);
                    float3 direct = ((1 - 0.54 * metal) * albedo + spec) * nl * float3(1.03,0.95,0.86);
                    float3 color = sqrt(max(float3(0,0,0),(indirect + direct * shade) * saturate(data.r)));
                    color *= contact * (0.68 + 0.32 * shade) * (1 - (0.31 - 0.074 * era) * wear);
                    result = color;
                }
                return result;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                if (_Meters.w > 0.5) PaseoClipForeground(i.screen, i.screen.w);
                float edge = 0;
                if (_Reveal < 0.999)
                {
                    float cut = lerp(_RevealRange.x, _RevealRange.y, _Reveal)
                        + (Hash(floor(i.p.xz * 2)) - 0.5) * 0.05;
                    float remaining = cut - i.p.y / _Meters.y;
                    clip(remaining);
                    edge = 1 - saturate(remaining / 0.04);
                }
                float3 sun = _FacadeSun.w > 0 ? _FacadeSun.xyz : float3(-0.46,0.84,0.37);
                sun = normalize(TransformWorldToObjectDir(sun, false) * _Meters.xyz);
                float3 color = Facade(i.p, normalize(i.n), normalize(i.eye - i.p), i.room, i.paint, _Meters, sun, length(i.eye - i.p));
                color *= _FacadeTint.w > 0 ? _FacadeTint.rgb : float3(1,1,1);
                color = lerp(color, float3(1,0.91,0.69), edge);
                #ifndef UNITY_COLORSPACE_GAMMA
                    color = SRGBToLinear(color);
                #endif
                return half4(color,1);
            }
            ENDHLSL
        }
    }
}
