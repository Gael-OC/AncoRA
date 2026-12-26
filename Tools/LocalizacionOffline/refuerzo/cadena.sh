#!/bin/bash
# Everything that follows the reference poses, unattended (runs on the server, under nohup).
# Finished steps leave a mark in listo/ and are skipped if this is started again.
source "$HOME/ancora-refuerzo-2026-12-25/entorno.sh"
cd "$W"
mkdir -p eval obs mapas logs afinado listo

paso() {
  name=$1
  shift
  [ -f "listo/$name" ] && return 0
  echo "$(date +%T) empieza $name"
  if "$@" > "logs/$name.log" 2>&1; then
    touch "listo/$name"
    echo "$(date +%T) listo $name"
  else
    echo "$(date +%T) FALLO $name"
    return 1
  fi
}

while pgrep -u "$(id -u)" -f "verdad.py [-]-shard" > /dev/null; do sleep 20; done
grep -q "^fin" logs/verdad-0.log && grep -q "^fin" logs/verdad-1.log || { echo "Las referencias no terminaron"; exit 1; }

paso verdad-merge $PY codigo/verdad.py --merge || exit 1
paso actual $PY codigo/evaluar_gpu.py mapa-app eval/actual.pkl || exit 1
paso xfeat bash codigo/comparar.sh xfeat mapa-app/xfeat.onnx

# Two trainings share the card: the same recipe with and without geometric shadows.
paso afinar-base $PY codigo/afinar.py afinado/base &
sleep 240
paso afinar-sombras $PY codigo/afinar.py afinado/sombras --sombras &
wait

for name in base sombras; do
  model="afinado/$name/xfeat-mejor.onnx"
  [ -f "$model" ] || model="afinado/$name/xfeat-ultimo.onnx"
  [ -f "$model" ] && paso "$name" bash codigo/comparar.sh "$name" "$model"
done

for method in xfeat-lighterglue xfeat-nn aliked-lightglue disk-lightglue; do
  for refs in todas nov; do
    paso "alt-$method-$refs" $PY codigo/alternativas.py $method "eval/alt-$method-$refs.pkl" --refs $refs
  done
done
paso alt-xfeat-lighterglue-dino $PY codigo/alternativas.py xfeat-lighterglue eval/alt-xfeat-lighterglue-dino.pkl --retrieval dino

$PY codigo/evaluar_gpu.py --report $(ls eval/*.pkl | grep -v humo) > logs/resumen.log 2>&1
echo "$(date +%T) FIN"
