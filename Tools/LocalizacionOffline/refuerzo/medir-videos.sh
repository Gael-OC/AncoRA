#!/bin/bash
# Score the old app, the current packs and packs built without any video frame on frames of new videos.
# Usage: medir-videos.sh GROUP FRAME_DIR   (GROUP must be listed in comun.NEW)
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"
group=$1
model=afinado/base/xfeat-mejor.onnx

step() { echo "$(date +%T) $1"; }

step registrar
$PY codigo/registrar_gpu.py --group "$group" --photos "$2" > "logs/registrar-$group.log" 2>&1 || { echo "FALLO registrar"; exit 1; }
grep -E "imágenes nuevas|registradas" "logs/registrar-$group.log"

step posiciones
$PY codigo/verdad.py --shard 0/2 --tag "$group" > "logs/verdad-$group-0.log" 2>&1 &
first=$!
$PY codigo/verdad.py --shard 1/2 --tag "$group" > "logs/verdad-$group-1.log" 2>&1 &
second=$!
wait $first && wait $second || { echo "FALLO posiciones"; exit 1; }
$PY codigo/verdad.py --merge > "logs/verdad-$group-merge.log" 2>&1 || { echo "FALLO unir"; exit 1; }
grep -E "grupo|$group" "logs/verdad-$group-merge.log"

step "mapas sin videos"
$PY codigo/paquetes.py observar "$model" obs/sin-videos.pkl --final --sin vid "$group" > "logs/sin-videos.log" 2>&1 &&
  $PY codigo/paquetes.py armar obs/sin-videos.pkl "$model" mapas/sin-videos --variant media >> "logs/sin-videos.log" 2>&1 ||
  { echo "FALLO mapas sin videos"; exit 1; }
grep -E "puntos candidatos|listo" logs/sin-videos.log

step medir
score() { $PY codigo/evaluar_gpu.py "$2" "eval/$group-$1.pkl" --split nueva --group "$group" "${@:3}" > /dev/null || echo "FALLO medir $1"; }
score antes mapa-app
score app mapas/final-t22 --distinct 0.15
score sin-videos mapas/sin-videos --distinct 0.15
$PY codigo/evaluar_gpu.py --report "eval/$group-antes.pkl" "eval/$group-app.pkl" "eval/$group-sin-videos.pkl"
step "FIN videos"
