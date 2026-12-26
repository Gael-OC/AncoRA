#!/bin/bash
# Build every pack variant with one XFeat model and measure it on the held-out photos (runs on the server).
# Usage: comparar.sh NAME MODEL.onnx
set -e
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"
name=$1
model=$2
mkdir -p obs mapas eval logs
$PY codigo/paquetes.py observar "$model" "obs/$name.pkl"
variants="nov media multi"
# The packs the app ships can only be extended with the app's own XFeat.
cmp -s "$model" mapa-app/xfeat.onnx && variants="$variants actual"
for v in $variants; do
  $PY codigo/paquetes.py armar "obs/$name.pkl" "$model" "mapas/$name-$v" --variant $v
done
for v in $variants; do
  $PY codigo/evaluar_gpu.py "mapas/$name-$v" "eval/$name-$v.pkl" >/dev/null
  $PY codigo/evaluar_gpu.py "mapas/$name-$v" "eval/$name-$v-distinto.pkl" --distinct 0.15 >/dev/null
done
$PY codigo/evaluar_gpu.py --report eval/actual.pkl eval/$name-*.pkl
