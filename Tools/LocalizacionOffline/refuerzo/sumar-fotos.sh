#!/bin/bash
# Rebuild the app's packs with every photo, including batches that were measured on their own first.
# Usage: sumar-fotos.sh NAME   (writes mapas/NAME; the model is the one already in the app)
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"
name=$1
model=afinado/base/xfeat-mejor.onnx

# The older scores (final-distinto, t22-nueva) come first in the report, to see that nothing got worse.
$PY codigo/paquetes.py observar "$model" "obs/$name.pkl" --final &&
  $PY codigo/paquetes.py armar "obs/$name.pkl" "$model" "mapas/$name" --variant media &&
  $PY codigo/evaluar_gpu.py "mapas/$name" "eval/$name.pkl" --distinct 0.15 > /dev/null &&
  $PY codigo/evaluar_gpu.py "mapas/$name" "eval/t22-$name.pkl" --split nueva --distinct 0.15 > /dev/null &&
  $PY codigo/evaluar_gpu.py --report eval/final-distinto.pkl "eval/$name.pkl" eval/t22-nueva.pkl "eval/t22-$name.pkl" &&
  echo "FIN sumar" || echo "FALLO sumar"
