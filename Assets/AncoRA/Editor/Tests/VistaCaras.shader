// Test only: paints each visible point with its position in model space, to tell two renders apart.
Shader "Hidden/AncoRA/VistaCaras"
{
    Properties { _Cull ("Cull", Float) = 2 }
    SubShader
    {
        Pass
        {
            Cull [_Cull]
            ZWrite On
            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"
            struct Varyings { float4 position : SV_POSITION; float3 model : TEXCOORD0; };
            Varyings Vert(float3 position : POSITION)
            {
                Varyings o;
                o.position = UnityObjectToClipPos(float4(position, 1));
                o.model = position;
                return o;
            }
            float4 Frag(Varyings i) : SV_Target { return float4(i.model, 1); }
            ENDCG
        }
    }
}
