#!/bin/bash
# Two checks left after the trainings: does a larger point budget help on the unseen day,
# and the packs for the app, built with the held-out photos too.
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"

model=afinado/sin22/xfeat-mejor.onnx
for n in 20000 25000; do
  $PY codigo/paquetes.py armar obs/sin22-afinado.pkl "$model" "mapas/sin22-afinado-$n" --variant media --points "$n" &&
    $PY codigo/evaluar_gpu.py "mapas/sin22-afinado-$n" "eval/sin22-afinado-$n-distinto.pkl" --distinct 0.15 > /dev/null ||
    echo "FALLO puntos $n"
done
$PY codigo/evaluar_gpu.py --report eval/sin22-afinado-distinto.pkl eval/sin22-afinado-20000-distinto.pkl eval/sin22-afinado-25000-distinto.pkl

# Scores of the final packs are only a sanity check: the photos they are measured on are inside them.
model=afinado/base/xfeat-mejor.onnx
$PY codigo/paquetes.py observar "$model" obs/final.pkl --final &&
  $PY codigo/paquetes.py armar obs/final.pkl "$model" mapas/final --variant media &&
  $PY codigo/evaluar_gpu.py mapas/final eval/final.pkl > /dev/null &&
  $PY codigo/evaluar_gpu.py mapas/final eval/final-distinto.pkl --distinct 0.15 > /dev/null &&
  $PY codigo/evaluar_gpu.py --report eval/final.pkl eval/final-distinto.pkl &&
  echo "FIN extra" || echo "FALLO final"
