#!/bin/bash
# Score the shipped app and the reinforced one on a batch of photos that neither has seen.
# Usage: medir-nuevas.sh GROUP PHOTO_DIR   (GROUP must be listed in comun.NEW)
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"
group=$1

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

step medir
score() { $PY codigo/evaluar_gpu.py "$2" "eval/$group-$1.pkl" --split nueva "${@:3}" > /dev/null || echo "FALLO medir $1"; }
score antes mapa-app
score nueva mapas/final --distinct 0.15
score nueva-sin-ajuste mapas/final
score sin-fotos-del-22 mapas/sin22-afinado --distinct 0.15
$PY codigo/evaluar_gpu.py --report "eval/$group-antes.pkl" "eval/$group-nueva.pkl" "eval/$group-nueva-sin-ajuste.pkl" "eval/$group-sin-fotos-del-22.pkl"
step "FIN nuevas"
