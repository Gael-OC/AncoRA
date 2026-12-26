Shader "AncoRA/Paseo/Ferrocarril"
{
    Properties
    {
        _Meters ("Scale and finish", Vector) = (1,1,1,0)
        _Entrance ("Track entry plane", Vector) = (0,0,0,1)
        _Departure ("Track exit plane", Vector) = (0,0,0,1)
        _StreetFade ("Street visibility", Range(0,1)) = 1
        _Presence ("Whole scene visibility", Range(0,1)) = 1
        _Reveal ("Reveal", Range(0,1)) = 1
        _RevealRange ("Reveal range", Vector) = (-0.5,0.5,0,0)
    }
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

            CBUFFER_START(UnityPerMaterial)
                float4 _Cars[3];
                float4 _Meters;
                float4 _Entrance;
                float4 _Departure;
                float _StreetFade;
                float _Presence;
                float4 _RevealRange;
                float _Reveal;
            CBUFFER_END

            struct Input { float3 position : POSITION; float3 normal : NORMAL; half4 color : COLOR; };
            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 localPos : TEXCOORD0;
                half3 normal : TEXCOORD1;
                float3 view : TEXCOORD2;
                half4 paint : COLOR;
                float wallU : TEXCOORD4;
                float4 screen : TEXCOORD3;
                float2 trackEnds : TEXCOORD5;
            };
            Varyings Vert(Input v)
            {
                Varyings o;
                float3 world = TransformObjectToWorld(v.position);
                o.position = TransformWorldToHClip(world);
                o.screen = ComputeScreenPos(o.position);
                o.trackEnds = float2(dot(_Entrance, float4(world, 1)), dot(_Departure, float4(world, 1)));
                o.localPos = v.position;
                o.normal = TransformObjectToWorldNormal(v.normal);
                o.view = GetWorldSpaceViewDir(world);
                o.paint = v.color;
                o.wallU = abs(v.normal.x) > abs(v.normal.z) ? v.position.z : v.position.x;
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
            // Project the three moving footprints onto the road in campus space, without a shadow map.
            float Contact(float2 p, float4 car, float halfLength)
            {
                float2 d = p - car.xy;
                float2 q = abs(float2(dot(d, car.zw), dot(d, float2(car.w, -car.z))));
                return 1 - smoothstep(0, 0.58, length(max(q - float2(halfLength, 0.79), 0)));
            }

            half4 Frag(Varyings i) : SV_Target
            {
                // Campus (1980/2000) retains the configured depth mode. 1950 stays unobstructed.
                if (_Meters.w > 2.5) PaseoClipForeground(i.screen, i.screen.w);
                // Stable screen-door coverage keeps depth writes and prevents seeing through
                // successive layers of the boiler. The track fades in ahead of the wheels.
                float coverage = smoothstep(0, 1, min(i.trackEnds.x, i.trackEnds.y));
                float opacity = (_Meters.w < 0.5 ? coverage : _StreetFade) * _Presence;
                if (opacity < 1)
                {
                    float threshold = frac(52.982 * frac(dot(floor(i.position.xy), float2(0.06711, 0.005837))));
                    clip(opacity - max(0.0001, threshold));
                }
                half3 n = normalize(i.normal), v = normalize(i.view);
                half3 light = normalize(half3(-0.46, 0.84, 0.37));
                float3 p = i.localPos * _Meters.xyz;
                if (_Meters.w > 0.5)
                {
                    float edge = 0;
                    if (_Reveal < 0.999)
                    {
                        float cut = lerp(_RevealRange.x, _RevealRange.y, _Reveal)
                            + (Grain(floor(p * 2)) - 0.5) * 0.05;
                        clip(cut - i.localPos.y);
                        edge = 1 - saturate((cut - i.localPos.y) / 0.04);
                    }
                    // Matte limewash and dusty paving. Filter fine detail at viewing distance.
                    float footprint = max(length(ddx(p)), length(ddy(p)));
                    float stains = Mottle(p * float3(2.4, 0.73, 2.4));
                    float grit = 0;
                    if (footprint < 1.0 / 17)
                        grit = (Mottle(p * 24) - 0.5) * (1 - footprint * 17);
                    half3 color = i.paint.rgb * (0.79 + 0.33 * dot(n, light)) * (0.91 + 0.18 * stains + 0.21 * grit);
                    if (_Meters.w < 1.5 || _Meters.w > 2.5)
                    {
                        float damp = 1 - smoothstep(0.04, 0.79, p.y + 0.5 * _Meters.y);
                        color *= 1 - damp * (0.35 - 0.3 * stains);
                        // Running bond in local metres. Fade mortar at oblique and distant views.
                        if (i.paint.a > 0.25 && i.paint.a < 0.5 && abs(n.y) < 0.1)
                        {
                            float2 brick = float2(i.wallU, p.y + 0.5 * _Meters.y) / float2(0.286, 0.086);
                            brick.x += 0.5 * floor(brick.y);
                            float2 seam = abs(frac(brick) - 0.5);
                            float mortar = max(smoothstep(0.463, 0.492, seam.x), smoothstep(0.399, 0.48, seam.y));
                            half3 clay = color * (0.86 + 0.28 * Grain(float3(floor(brick), 2)));
                            color = lerp(color, lerp(clay, color * 0.58 + 0.27, mortar), saturate(1 - footprint * 10));
                        }
                        // Blue-grey window panes reflect the sky above the observer.
                        if (i.paint.a > 0.5)
                        {
                            float sky = smoothstep(-0.12, 0.32, reflect(-v, n).y);
                            float grazing = pow(1 - saturate(dot(n, v)), 4);
                            color = lerp(color * 0.69, half3(0.59,0.71,0.76), sky * 0.58 + 0.26 * grazing);
                        }
                        // Recessed openings and the covered walk on the two long elevations.
                        float2 offset = abs(p.xz) - 0.5 * _Meters.xz;
                        color *= 0.83 + 0.17 * smoothstep(-0.19, 0.04, max(offset.x, offset.y));
                        if (_Meters.w > 3.5)
                        {
                            float aboveGround = p.y + 0.5 * _Meters.y;
                            float shade = smoothstep(0.25, 2.55, aboveGround)
                                * (1 - smoothstep(2.92, 3.02, aboveGround));
                            shade *= smoothstep(-0.32, -0.18, offset.y) * (1 - smoothstep(0.16, 1.26, offset.y));
                            color *= 1 - 0.41 * shade;
                        }
                    }
                    else if (n.y > 0.95)
                    {
                        if (i.paint.b > 0.75)
                            color += half3(0.18,0.19,0.2) * pow(1 - saturate(dot(v,n)), 3.0);
                        float shadow = max(Contact(p.xz, _Cars[2], 2.81),
                            max(Contact(p.xz, _Cars[0], 2.09), Contact(p.xz, _Cars[1], 2.09)));
                        color *= 1 - shadow * coverage * 0.61;
                    }
                    else if (abs(n.y) < 0.1)
                    {
                        // Offset ashlar courses in the retaining wall on the lower approach.
                        float2 stone = float2(i.wallU / 0.59, p.y / 0.245);
                        stone.x += 0.5 * floor(stone.y);
                        float2 seam = abs(frac(stone) - 0.5);
                        color *= (0.88 + 0.2 * Grain(float3(floor(stone), 0)))
                            * (1 - 0.24 * smoothstep(0.46, 0.49, max(seam.x, seam.y)));
                    }
                    color = lerp(color, half3(1,0.91,0.69), edge);
                    #ifndef UNITY_COLORSPACE_GAMMA
                        color = SRGBToLinear(max(color, 0.0));
                    #endif
                    return half4(color, 1);
                }
                float coarse = Mottle(i.localPos * float3(14, 5, 13));
                // Skip subpixel mottling on distant cars and avoid sparkling on thin rods.
                float pixel = length(fwidth(p));
                float dust = 0.5, grain = 0.5;
                if (pixel < 0.03)
                {
                    dust = lerp(0.5, Mottle(i.localPos * 79), 1 - smoothstep(0.012, 0.03, pixel));
                    grain = lerp(0.5, Grain(floor(p * 265)), saturate(1 - 110 * pixel));
                }
                float oxide = smoothstep(0.56, 0.91, coarse * 0.62 + dust * 0.25 + grain * 0.13);
                half3 c = i.paint.rgb * (0.72 + 0.43 * dot(n, light));
                c *= 0.63 + 0.42 * coarse + 0.31 * dust + 0.23 * (grain - 0.5);
                c += half3(0.126, 0.06, 0.017) * oxide;
                half sky = pow(saturate(reflect(-v,n).y), 4.0);
                half spec = pow(saturate(dot(n, normalize(v + light))), 26.0);
                c += half3(0.85,0.91,1.0) * (sky * 0.127 + spec * 0.36) * (0.35 + 0.65 * dust);
                // Fresnel reflection on the cab and carriage glazing, with softer patina on glass.
                if (i.paint.a > 0.5)
                {
                    float horizon = smoothstep(-0.11, 0.26, reflect(-v, n).y);
                    float fresnel = pow(1 - saturate(dot(n, v)), 4);
                    c = lerp(i.paint.rgb * 0.47, half3(0.64,0.75,0.81), 0.1 + 0.35 * horizon + 0.42 * fresnel);
                }
                else if (i.paint.r > 0.99)
                    c = lerp(half3(0.88, 0.69, 0.42), half3(1.38, 1.2, 0.85), saturate(dot(n, v)));
                else if (i.paint.r > i.paint.b * 1.95 && i.localPos.y > 0.7)
                    c *= 0.86 + 0.28 * Mottle(p * float3(24, 1.5, 84));
                #ifndef UNITY_COLORSPACE_GAMMA
                    c = SRGBToLinear(max(c, 0.0));
                #endif
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}
