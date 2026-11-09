#!/usr/bin/env bash
# Prueba del servidor AncoRA: COLMAP (global_mapper + mapper incremental) en Docker.
# Uso: ./correr.sh <carpeta_fotos> [carpeta_salida]      (salida por defecto: ./resultados)
# Env: ANCORA_SIN_GPU=1 (modo CPU, solo pruebas), ANCORA_IMAGEN (otra imagen Docker),
#      ANCORA_OMITIR_DISCO=1 (omite la revision de espacio, solo pruebas locales),
#      ANCORA_MAX_IMAGEN (lado maximo en px para extraer rasgos, defecto 3200)
set -Eeuo pipefail

# COLMAP 4.2.1 (CUDA 12.9.1), image pinned by digest (tag colmap/colmap:20260929.8468).
IMAGEN="${ANCORA_IMAGEN:-colmap/colmap@sha256:72621d9c4d7b205f9ba1a1549ba7417b221ee35911666b7e9c0625e1bee0d402}"
MAX_IMG="${ANCORA_MAX_IMAGEN:-3200}"
SIN_GPU="${ANCORA_SIN_GPU:-0}"
if [ "$SIN_GPU" = 1 ]; then GPU=0; else GPU=1; fi
AQUI="$(cd "$(dirname "$0")" && pwd)"

[ $# -ge 1 ] || { echo "Uso: $0 <carpeta_fotos> [carpeta_salida]" >&2; exit 2; }
[ -d "$1" ] || { echo "ERROR: no existe la carpeta de fotos: $1" >&2; exit 2; }
FOTOS="$(cd "$1" && pwd)"
mkdir -p "${2:-./resultados}"
OUT="$(cd "${2:-./resultados}" && pwd)"
TRAB="$OUT/trabajo"; MOD="$OUT/modelos"; LOG="$OUT/registro.log"; TIEMPOS="$OUT/tiempos.tsv"
mkdir -p "$TRAB" "$MOD"
rm -f "$TRAB/.motivo"
[ -f "$TIEMPOS" ] || printf 'paso\tinicio\tfin\tsegundos\testado\n' > "$TIEMPOS"

FALLOS=""      # steps that failed but let the job go on
ABORTADO=""    # fatal reason, if any
EN_PASO=0      # 1 inside a step: its stdout is already stamped and appended to the log

log() {
  if [ "$EN_PASO" = 1 ]; then echo "$*"; else printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$LOG"; fi
}
stamp() { while IFS= read -r l; do printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$l"; done; }
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
fatal() { log "ERROR: $*"; echo "$*" > "$TRAB/.motivo"; exit 1; }
imagenes() { # NUL-separated list of photos under the given folder
  find -L "$1" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.tif' -o -iname '*.tiff' \) "${@:2}" -print0 | sort -z
}

# Run a COLMAP command inside the container (photos read-only, output read-write).
colmap() {
  local gpu=(); [ "$SIN_GPU" = 1 ] || gpu=(--gpus all)
  docker run --rm --platform linux/amd64 ${gpu[@]+"${gpu[@]}"} --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$FOTOS:/fotos:ro" -v "$OUT:/salida" "$IMAGEN" colmap "$@"
}

# paso <nombre> <fatal|seguir> <funcion...>: skip if marker exists, time it, record status.
paso() {
  local nombre="$1" modo="$2"; shift 2
  local marca="$TRAB/.listo-$nombre" i0 i1 t0 t1 rc=0 est
  if [ -f "$marca" ]; then
    log "== $nombre: ya estaba hecho, se omite"
    printf '%s\t-\t-\t0\tomitido\n' "$nombre" >> "$TIEMPOS"; return 0
  fi
  log "== $nombre: inicio"
  i0=$(date '+%F %T'); t0=$(date +%s)
  ( EN_PASO=1; "$@" ) 2>&1 | stamp | tee -a "$LOG" || rc=$?
  i1=$(date '+%F %T'); t1=$(date +%s)
  est="ok"; [ "$rc" = 0 ] || est="fallo($rc)"
  printf '%s\t%s\t%s\t%s\t%s\n' "$nombre" "$i0" "$i1" "$((t1 - t0))" "$est" >> "$TIEMPOS"
  if [ "$rc" = 0 ]; then touch "$marca"; log "== $nombre: listo en $((t1 - t0)) s"; return 0; fi
  log "== $nombre: FALLO (codigo $rc)"
  FALLOS="$FALLOS $nombre"
  if [ "$modo" = fatal ]; then
    ABORTADO="$(cat "$TRAB/.motivo" 2>/dev/null || echo "fallo el paso '$nombre'; ver registro.log")"
    exit 1
  fi
  return 0
}

# On exit (success or not): report + zip, always.
al_salir() {
  local rc=$? zip="" ts host
  trap - EXIT
  set +e
  log "Generando informe y zip (codigo de salida del trabajo: $rc)"
  if command -v python3 >/dev/null 2>&1; then
    python3 -I "$AQUI/informe.py" "$OUT" 2>&1 | stamp | tee -a "$LOG"
  else
    log "AVISO: no hay python3 en el servidor; no se genera informe.md (el resto va en el zip)"
  fi
  ts="$(date +%Y%m%d-%H%M%S)"; host="$(hostname | tr -c 'A-Za-z0-9.\n-' '_')"
  # Everything but the database (huge), previous zips and the TXT copies of images/points
  # (already summarized by informe.py; the .bin models in trabajo/ hold the same data, smaller).
  # Photos are never inside OUT.
  if command -v zip >/dev/null 2>&1; then
    zip="$OUT/resultados-$ts-$host.zip"
    (cd "$OUT" && zip -rq "$zip" . -x 'trabajo/database.db*' -x 'resultados-*' \
      -x 'modelos/*/images.txt' -x 'modelos/*/points3D.txt') || zip=""
  fi
  if [ -z "$zip" ]; then
    zip="$OUT/resultados-$ts-$host.tar.gz"
    tar -czf "$zip" --exclude='trabajo/database.db*' --exclude='resultados-*' \
      --exclude='images.txt' --exclude='points3D.txt' -C "$OUT" . || zip=""
  fi
  echo "Archivo para enviar: ${zip:-(no se pudo crear)}"
  if [ "$rc" = 0 ] && [ -z "$FALLOS" ]; then echo "RESULTADO FINAL: TODO BIEN."; exit 0; fi
  echo "RESULTADO FINAL: CON PROBLEMAS.${ABORTADO:+ Motivo: $ABORTADO}${FALLOS:+ Pasos con fallo:$FALLOS.} Envie igual el archivo de arriba."
  if [ "$rc" != 0 ]; then exit "$rc"; fi
  exit 3
}
trap al_salir EXIT

# ---- Step 0: preflight ----
preflight() {
  local n vacias libre_kb bytes necesario_kb f
  command -v docker >/dev/null 2>&1 || fatal "Docker no esta instalado (o no esta en el PATH)."
  docker info >/dev/null 2>&1 || fatal "Docker esta instalado pero no responde. Revise que el servicio este activo y que su usuario pueda usarlo (grupo docker)."
  n=$(imagenes "$FOTOS" | tr -cd '\0' | wc -c | tr -d ' ')
  [ "$n" -ge 3 ] || fatal "Se encontraron $n fotos en $FOTOS (se necesitan al menos 3; formatos: jpg, jpeg, png, tif, tiff)."
  vacias=$(imagenes "$FOTOS" -size 0 | tr '\0' '\n')
  if [ -n "$vacias" ]; then log "Fotos de 0 bytes:"; log "$vacias"; fatal "Hay fotos vacias (0 bytes); copie de nuevo esos archivos."; fi
  bytes=$(imagenes "$FOTOS" | xargs -0 wc -c | awk '$2!="total"{s+=$1} END{print s+0}')
  necesario_kb=$((bytes * 30 / 1024)); [ "$necesario_kb" -ge 20971520 ] || necesario_kb=20971520
  libre_kb=$(df -Pk "$OUT" | awk 'NR==2{print $4}')
  [ "${ANCORA_OMITIR_DISCO:-0}" = 1 ] || [ "$libre_kb" -ge "$necesario_kb" ] || fatal "Poco espacio en disco en $OUT: libres $((libre_kb / 1048576)) GB, se necesitan $((necesario_kb / 1048576)) GB."
  log "Fotos: $n ($((bytes / 1048576)) MB). Disco libre: $((libre_kb / 1048576)) GB."
  if ! docker image inspect "$IMAGEN" >/dev/null 2>&1; then
    log "Descargando la imagen Docker (varios GB, solo la primera vez)..."
    docker pull --platform linux/amd64 "$IMAGEN" 2>&1 || fatal "No se pudo descargar la imagen Docker (revise internet): $IMAGEN"
  fi
  if [ "$SIN_GPU" != 1 ]; then
    docker run --rm --platform linux/amd64 --gpus all "$IMAGEN" nvidia-smi > "$OUT/nvidia-smi-docker.txt" 2>&1 \
      || { tail -5 "$OUT/nvidia-smi-docker.txt"; fatal "Docker no ve la GPU (falla 'docker run --gpus all ... nvidia-smi'). Instale/active NVIDIA Container Toolkit."; }
    log "GPU visible dentro de Docker."
  else
    log "MODO CPU (ANCORA_SIN_GPU=1): solo para pruebas."
  fi
  {
    echo "fecha: $(date '+%F %T %z')"; echo "host: $(hostname)"; echo "uname: $(uname -a)"
    echo "imagen: $IMAGEN"; echo "digest: $(docker image inspect "$IMAGEN" --format '{{json .RepoDigests}}' 2>&1)"
    echo "colmap: $(colmap version 2>&1 | grep '^COLMAP' | tail -1)"
    echo "sha256 correr.sh: $(sha "$AQUI/correr.sh" | cut -d' ' -f1)"
    echo "sha256 informe.py: $(sha "$AQUI/informe.py" 2>/dev/null | cut -d' ' -f1)"
    echo "modo: $([ "$SIN_GPU" = 1 ] && echo CPU || echo GPU); max_imagen=$MAX_IMG"
    echo "--- nvidia-smi (host)"; nvidia-smi 2>&1 || echo "(no disponible en el host)"
    echo "--- docker version"; docker version 2>&1
  } > "$OUT/versiones.txt"
  cp "$OUT/versiones.txt" "$OUT/revision.txt"
  cd "$FOTOS"
  local nuevo="$TRAB/.entrada-sha256.nuevo"
  : > "$nuevo"
  imagenes . | while IFS= read -r -d '' f; do sha "$f" >> "$nuevo"; done
  # Resuming over different photos would mix results: refuse.
  if [ -f "$TRAB/.listo-extraccion" ] && [ -f "$OUT/entrada-sha256.txt" ] && ! cmp -s "$nuevo" "$OUT/entrada-sha256.txt"; then
    rm -f "$nuevo"
    fatal "Las fotos no son las mismas de la corrida anterior en esta carpeta de salida. Use otra carpeta de salida (o borre esta) para empezar de cero."
  fi
  mv "$nuevo" "$OUT/entrada-sha256.txt"
  log "Hashes de entrada escritos ($(wc -l < "$OUT/entrada-sha256.txt" | tr -d ' ') fotos)."
}

# ---- Steps 1-5 ----
extraer() {
  rm -f "${TRAB:?}"/database.db*
  colmap feature_extractor --database_path /salida/trabajo/database.db --image_path /fotos \
    --ImageReader.camera_model OPENCV --ImageReader.single_camera_per_folder 1 \
    --FeatureExtraction.use_gpu "$GPU" --FeatureExtraction.max_image_size "$MAX_IMG" 2>&1 | tee "$TRAB/extraccion.log"
}
emparejar() { colmap exhaustive_matcher --database_path /salida/trabajo/database.db --FeatureMatching.use_gpu "$GPU"; }
global() {
  local extra=(--GlobalMapper.gp_use_gpu 0 --GlobalMapper.ba_ceres_use_gpu 0)
  rm -rf "${TRAB:?}/global"; mkdir -p "$TRAB/global"
  if [ "$GPU" = 1 ]; then
    colmap global_mapper --database_path /salida/trabajo/database.db --image_path /fotos \
      --output_path /salida/trabajo/global && return 0
    log "global_mapper con GPU fallo; se reintenta sin GPU en las etapas de posiciones y ajuste"
    rm -rf "${TRAB:?}/global"; mkdir -p "$TRAB/global"
  fi
  colmap global_mapper --database_path /salida/trabajo/database.db --image_path /fotos \
    --output_path /salida/trabajo/global "${extra[@]}"
}
incremental() {
  rm -rf "${TRAB:?}/incremental"; mkdir -p "$TRAB/incremental"
  colmap mapper --database_path /salida/trabajo/database.db --image_path /fotos --output_path /salida/trabajo/incremental
}
exportar() { # exportar <corrida> <n>: analysis text + TXT + PLY for one sub-model
  local c="$1" n="$2" d="modelos/$1/$2"
  rm -rf "${OUT:?}/$d"; mkdir -p "$OUT/$d"
  colmap model_analyzer --path "/salida/trabajo/$c/$n" > "$OUT/$d/analisis.txt" 2>&1 || true
  colmap model_converter --input_path "/salida/trabajo/$c/$n" --output_path "/salida/$d" --output_type TXT || return 1
  colmap model_converter --input_path "/salida/trabajo/$c/$n" --output_path "/salida/$d/puntos.ply" --output_type PLY
}
registradas() { local x; x=$(grep -vc '^#' "$1/images.txt" 2>/dev/null || true); echo $(( ${x:-0} / 2 )); }
alinear() { # alinear <corrida>: align the largest sub-model using the GPS priors stored in the database
  local c="$1" mejor="" mx=-1 r d n
  for d in "$MOD/$c"/*/; do
    n="$(basename "$d")"; case "$n" in *[!0-9]*|"") continue;; esac
    r=$(registradas "$d"); if [ "$r" -gt "$mx" ]; then mx="$r"; mejor="$n"; fi
  done
  [ -n "$mejor" ] || { echo "sin modelo que alinear"; return 1; }
  echo "Se alinea el sub-modelo $mejor ($mx imagenes)"
  rm -rf "${TRAB:?}/$c-alineado" "${MOD:?}/$c/alineado"; mkdir -p "$TRAB/$c-alineado" "$MOD/$c/alineado"
  colmap model_aligner --input_path "/salida/trabajo/$c/$mejor" --output_path "/salida/trabajo/$c-alineado" \
    --database_path /salida/trabajo/database.db --alignment_type enu --alignment_max_error 5 2>&1 | tee "$MOD/$c/alineado.log"
  colmap model_converter --input_path "/salida/trabajo/$c-alineado" --output_path "/salida/modelos/$c/alineado" --output_type TXT || return 1
  colmap model_converter --input_path "/salida/trabajo/$c-alineado" --output_path "/salida/modelos/$c/alineado/puntos.ply" --output_type PLY
}

log "Prueba del servidor AncoRA. Fotos: $FOTOS  Salida: $OUT  Imagen: $IMAGEN"
rm -f "$TRAB/.listo-preflight"   # checks (GPU, disk, same photos) always run, also when resuming
paso preflight fatal preflight
paso extraccion fatal extraer
paso emparejado fatal emparejar
paso global-mapper seguir global
paso incremental-mapper seguir incremental

for c in global incremental; do
  for d in "$TRAB/$c"/*/; do
    [ -d "$d" ] || continue
    n="$(basename "$d")"; case "$n" in *[!0-9]*|"") continue;; esac
    paso "exportar-$c-$n" seguir exportar "$c" "$n"
  done
done

# GPS priors: feature_extractor logs one "GPS: LAT=..." line per photo with EXIF GPS and stores
# them in the database (table pose_priors), which is what model_aligner --database_path reads.
con_gps=$(grep -c 'GPS: *LAT=' "$TRAB/extraccion.log" 2>/dev/null || true)
log "Fotos con GPS en el EXIF: ${con_gps:-0}"
for c in global incremental; do
  [ -d "$MOD/$c" ] || continue
  if [ "${con_gps:-0}" -ge 3 ]; then paso "alineacion-$c" seguir alinear "$c"
  else log "$c: sin GPS: no se alinea"; fi
done
exit 0
