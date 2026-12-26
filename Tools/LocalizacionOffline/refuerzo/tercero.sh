#!/bin/bash
# A third training and its packs without the 22-Dec photos: the honest test on an unseen afternoon.
# Starts when the first training frees the card, with the recipe that is ahead by then.
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"

until [ -f listo/afinar-base ]; do
  grep -q "FALLO afinar-base" logs/cadena.log && exit 1
  sleep 60
done

step=$(grep -o "^paso [0-9]* validación" logs/afinar-sombras.log | tail -1 | awk '{print $2}')
score() { grep "^paso $step validación" "logs/$1.log" | grep -o "validación [0-9.]*" | awk '{print $2}'; }
base=$(score afinar-base)
shadows=$(score afinar-sombras)
flag=""
awk "BEGIN {exit !(${shadows:-0} > ${base:-0})}" && flag="--sombras"
echo "paso $step: base $base, sombras $shadows -> tercero con '${flag:-sin sombras}'"

$PY codigo/afinar.py afinado/sin22 $flag --sin d22 > logs/afinar-sin22.log 2>&1 || { echo "FALLO afinar"; exit 1; }
model=afinado/sin22/xfeat-mejor.onnx
[ -f "$model" ] || model=afinado/sin22/xfeat-ultimo.onnx

$PY codigo/paquetes.py observar "$model" obs/sin22-afinado.pkl --sin d22 &&
  $PY codigo/paquetes.py armar obs/sin22-afinado.pkl "$model" mapas/sin22-afinado --variant media &&
  $PY codigo/evaluar_gpu.py mapas/sin22-afinado eval/sin22-afinado.pkl > /dev/null &&
  $PY codigo/evaluar_gpu.py mapas/sin22-afinado eval/sin22-afinado-distinto.pkl --distinct 0.15 > /dev/null &&
  $PY codigo/evaluar_gpu.py --report eval/sin22-afinado.pkl eval/sin22-afinado-distinto.pkl &&
  echo "FIN tercero"
