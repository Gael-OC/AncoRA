#!/usr/bin/env bash
# Prueba del servidor AncoRA: COLMAP 4.2.1 (global_mapper + mapper incremental) en GPU, sin contenedores ni root.
# COLMAP y sus librerias se instalan con micromamba (un solo binario) DENTRO de la carpeta del paquete (entorno/),
# a partir de entorno-linux-64.lock (lista exacta de archivos conda-forge con sha256).
# Todo va por GPU, sin respaldo en CPU: si la GPU no esta libre (poca memoria) o falla, el script se detiene
# con un mensaje claro y deja el motivo en ERRORES.txt (dentro del zip de resultados).
# Uso: bash correr.sh                                   (fotos en ./fotos y salida en ./resultados, junto al script)
#      bash correr.sh <carpeta_fotos> [carpeta_salida]
# Env: ANCORA_VRAM_MIN_MB (memoria libre minima de la GPU para empezar, defecto 40000 = 40 GB),
#      ANCORA_SIN_GPU=1 (modo CPU, SOLO pruebas locales en un equipo sin GPU; nunca en el servidor),
#      ANCORA_COLMAP=/ruta/a/colmap (usa ese binario; no descarga micromamba ni crea el entorno; solo pruebas/desarrollo),
#      ANCORA_OMITIR_DISCO=1 (omite la revision de espacio, solo pruebas locales),
#      ANCORA_MAX_IMAGEN (lado maximo en px para extraer rasgos, defecto 3200)
set -Eeuo pipefail

REV=2          # script revision: when it changes, the markers of an older run are discarded (see "rev" below)
MAX_IMG="${ANCORA_MAX_IMAGEN:-3200}"
VRAM_MIN_MB="${ANCORA_VRAM_MIN_MB:-40000}"
SIN_GPU="${ANCORA_SIN_GPU:-0}"
if [ "$SIN_GPU" = 1 ]; then GPU=0; else GPU=1; fi
AQUI="$(cd "$(dirname "$0")" && pwd)"
ENTORNO="$AQUI/entorno"; ENV_COLMAP="$ENTORNO/colmap"; MM="$ENTORNO/bin/micromamba"; LOCK="$AQUI/entorno-linux-64.lock"
MM_VERSION=2.10.0
MM_URL="https://github.com/mamba-org/micromamba-releases/releases/download/2.10.0-0/micromamba-linux-64"
MM_SHA256=701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd
if [ -n "${ANCORA_COLMAP:-}" ]; then
  COLMAP_BIN="$(cd "$(dirname "$ANCORA_COLMAP")" 2>/dev/null && pwd)/$(basename "$ANCORA_COLMAP")"
else
  COLMAP_BIN="$ENV_COLMAP/bin/colmap"
fi
export QT_QPA_PLATFORM=offscreen   # COLMAP CLI must never need a display
PAQUETE="$(printf %s "$(basename "$AQUI")" | tr -c 'A-Za-z0-9._-' '-')"   # package name, goes into the results file name

ENT="${1:-$AQUI/fotos}"; SAL="${2:-$AQUI/resultados}"
[ -d "$ENT" ] || { echo "ERROR: no existe la carpeta de fotos: $ENT  (uso: bash correr.sh [carpeta_fotos] [carpeta_salida])" >&2; exit 2; }
FOTOS="$(cd "$ENT" && pwd)"
mkdir -p "$SAL"
OUT="$(cd "$SAL" && pwd)"
TRAB="$OUT/trabajo"; MOD="$OUT/modelos"; LOG="$OUT/registro.log"; TIEMPOS="$OUT/tiempos.tsv"
mkdir -p "$TRAB" "$MOD"
rm -f "$TRAB/.motivo" "$OUT/ERRORES.txt"
# Markers/database of a run made by an older script revision cannot be trusted (an old run marked as done a
# step that had actually failed on every photo): start those steps again. The environment is kept.
if [ "$(cat "$TRAB/.rev" 2>/dev/null || echo 0)" != "$REV" ]; then
  rm -f "$TRAB/.listo-extraccion" "$TRAB/.listo-emparejado" "$TRAB/.listo-global-mapper" "$TRAB/.listo-incremental-mapper" \
    "$TRAB"/.listo-exportar-* "$TRAB"/.listo-alineacion-* "$OUT/gpu.txt"
  rm -f "${TRAB:?}"/database.db*
  echo "$REV" > "$TRAB/.rev"
fi
[ -f "$TIEMPOS" ] || printf 'paso\tinicio\tfin\tsegundos\testado\n' > "$TIEMPOS"

FALLOS=""      # steps that failed but let the job go on
ABORTADO=""    # fatal reason, if any
EN_PASO=0      # 1 inside a step: its stdout is already stamped and appended to the log

log() {
  if [ "$EN_PASO" = 1 ]; then echo "$*"; else printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$LOG"; fi
}
stamp() { while IFS= read -r l; do printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$l"; done; }
# colapsar: collapses runs of identical lines (a CUDA error can repeat 30 000 times) so the log stays readable.
colapsar() {
  awk '{ if ($0 == prev) { n++; next }
         if (n > 0) { print "   (la linea anterior se repitio " n " veces mas)"; fflush() }
         print; fflush(); prev = $0; n = 0 }
       END { if (n > 0) print "   (la linea anterior se repitio " n " veces mas)" }'
}
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
fatal() { log "ERROR: $*"; echo "$*" > "$TRAB/.motivo"; echo "ERROR: $*" >> "$OUT/ERRORES.txt"; exit 1; }
imagenes() { # NUL-separated list of photos under the given folder
  find -L "$1" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.tif' -o -iname '*.tiff' \) "${@:2}" -print0 | sort -z
}

# Run COLMAP (conda binaries find their libraries through rpath; no PATH/LD_LIBRARY_PATH changes).
colmap() { "$COLMAP_BIN" "$@"; }
colmap_ok() { "$COLMAP_BIN" help >/dev/null 2>&1 || "$COLMAP_BIN" -h >/dev/null 2>&1; }

# ---- GPU and error helpers ----
# Who is using the GPU right now (pid, user, memory, command), to tell the administrator what to stop.
gpu_procesos() {
  command -v nvidia-smi >/dev/null 2>&1 || return 0
  nvidia-smi --query-compute-apps=pid,used_memory,process_name --format=csv,noheader,nounits 2>/dev/null \
    | while IFS=, read -r pid mem name; do
        pid="$(echo "$pid" | tr -d ' ')"; [ -n "$pid" ] || continue
        printf '  pid %s  usuario %s  %s MiB  %s\n' "$pid" "$(ps -o user= -p "$pid" 2>/dev/null | tr -d ' ' || echo '?')" \
          "$(echo "$mem" | tr -d ' ')" "$(echo "$name" | sed 's/^ *//')"
      done
}
GPU_ERR_RE='out of memory|CUDA error|cudaError|CUDA_ERROR|no CUDA-capable|CUDA driver version is insufficient|CuTexImage|cudaMalloc'
# gpu_error_en <archivo>: true if that log shows a GPU/CUDA failure.
gpu_error_en() { grep -Eqi "$GPU_ERR_RE" "$1" 2>/dev/null; }
mensaje_gpu() { # mensaje_gpu <paso>: stops the run saying the GPU is not free
  local libre
  libre="$(nvidia-smi --query-gpu=memory.free,memory.total --format=csv,noheader 2>/dev/null | head -1)"
  { echo "La GPU fallo en '$1' (memoria insuficiente u otro error de CUDA). Memoria libre ahora: ${libre:-?}."
    echo "Procesos que usan la GPU en este momento:"; gpu_procesos
    echo "Libere la GPU (necesitamos al menos $((VRAM_MIN_MB / 1000)) GB libres y de uso exclusivo durante la corrida) y lance el mismo comando otra vez: retoma donde quedo."
  } | tee -a "$OUT/ERRORES.txt"
}
# resumen_errores <archivo> <paso>: the most repeated error lines of that step, to the screen, the log and ERRORES.txt
resumen_errores() {
  [ -s "$1" ] || return 0
  { echo "--- Errores de '$2' (lineas mas repetidas; el detalle completo esta en trabajo/$(basename "$1")):"
    grep -E '^[EF][0-9]{8} |ERROR|Error|error:|FAILURE|Failed|failed|out of memory|invalid argument|CUDA' "$1" \
      | grep -v '^ERROR:' | sed -E 's/^([EFW])[0-9]{8} [0-9:.]+ +[0-9]+ /\1 /; s/[^ ]+ FAILURE/<foto> FAILURE/; s/\[[0-9]+\/[0-9]+\]/[n\/N]/; s/[0-9]{8,}/N/g' \
      | sort | uniq -c | sort -rn | head -8 | cut -c1-300
  } | tee -a "$OUT/ERRORES.txt"
}
# db_cuenta <consulta SQL>: number returned by the query on database.db, or -1 if python3 is not available.
db_cuenta() {
  command -v python3 >/dev/null 2>&1 || { echo -1; return 0; }
  python3 -I -c 'import sqlite3,sys; print(sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchone()[0])' \
    "$TRAB/database.db" "$1" 2>/dev/null || echo -1
}

# micromamba with everything confined to the package folder (nothing in HOME).
mm() {
  mkdir -p "$ENTORNO/xdg/cache" "$ENTORNO/xdg/config" "$ENTORNO/xdg/data" "$ENTORNO/pkgs"
  MAMBA_ROOT_PREFIX="$ENTORNO" CONDA_PKGS_DIRS="$ENTORNO/pkgs" \
    XDG_CACHE_HOME="$ENTORNO/xdg/cache" XDG_CONFIG_HOME="$ENTORNO/xdg/config" XDG_DATA_HOME="$ENTORNO/xdg/data" \
    "$MM" "$1" --no-rc "${@:2}"   # config flags go after the subcommand
}
descargar() { # descargar <url> <destino>
  if command -v curl >/dev/null 2>&1; then curl -fsSL --retry 3 --retry-delay 5 -o "$2" "$1"
  elif command -v wget >/dev/null 2>&1; then wget -q -O "$2" "$1"
  else return 127; fi
}

# paso <nombre> <fatal|seguir> <funcion...>: skip if marker exists, time it, record status.
paso() {
  local nombre="$1" modo="$2"; shift 2
  local marca="$TRAB/.listo-$nombre" raw="$TRAB/log-$nombre.txt" i0 i1 t0 t1 rc=0 est
  if [ -f "$marca" ]; then
    log "== $nombre: ya estaba hecho, se omite"
    printf '%s\t-\t-\t0\tomitido\n' "$nombre" >> "$TIEMPOS"; return 0
  fi
  log "== $nombre: inicio"
  i0=$(date '+%F %T'); t0=$(date +%s)
  # raw output of the step is kept whole in trabajo/log-<paso>.txt; registro.log gets it without consecutive repeats
  ( EN_PASO=1; "$@" ) 2>&1 | tee "$raw" | colapsar | stamp | tee -a "$LOG" || rc=$?
  i1=$(date '+%F %T'); t1=$(date +%s)
  est="ok"; [ "$rc" = 0 ] || est="fallo($rc)"
  printf '%s\t%s\t%s\t%s\t%s\n' "$nombre" "$i0" "$i1" "$((t1 - t0))" "$est" >> "$TIEMPOS"
  if [ "$rc" = 0 ]; then touch "$marca"; log "== $nombre: listo en $((t1 - t0)) s"; return 0; fi
  log "== $nombre: FALLO (codigo $rc)"
  resumen_errores "$raw" "$nombre" | stamp | tee -a "$LOG" || true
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
    zip="$OUT/resultados-$PAQUETE-$ts-$host.zip"
    (cd "$OUT" && zip -rq "$zip" . -x 'trabajo/database.db*' -x 'resultados-*' \
      -x 'modelos/*/images.txt' -x 'modelos/*/points3D.txt') || zip=""
  fi
  if [ -z "$zip" ]; then
    zip="$OUT/resultados-$PAQUETE-$ts-$host.tar.gz"
    tar -czf "$zip" --exclude='trabajo/database.db*' --exclude='resultados-*' \
      --exclude='images.txt' --exclude='points3D.txt' -C "$OUT" . || zip=""
  fi
  echo "Archivo para enviar: ${zip:-(no se pudo crear)}"
  if [ "$rc" = 0 ] && [ -z "$FALLOS" ]; then echo "RESULTADO FINAL: TODO BIEN."; exit 0; fi
  echo
  echo "=================== ERRORES ==================="
  [ -s "$OUT/ERRORES.txt" ] && cat "$OUT/ERRORES.txt" || echo "(sin detalle; vea registro.log)"
  echo "================================================"
  echo "RESULTADO FINAL: CON PROBLEMAS.${ABORTADO:+ Motivo: $ABORTADO}${FALLOS:+ Pasos con fallo:$FALLOS.} Envie igual el archivo de arriba."
  if [ "$rc" != 0 ]; then exit "$rc"; fi
  exit 3
}
trap al_salir EXIT

# ---- Step 0: preflight ----
escribir_versiones() { # versiones.txt / revision.txt; rewritten after the environment exists
  {
    echo "fecha: $(date '+%F %T %z')"; echo "host: $(hostname)"; echo "uname: $(uname -a)"
    echo "micromamba: $([ -x "$MM" ] && "$MM" --version 2>&1 | head -1 || echo '(no usado / aun no instalado)')"
    echo "sha256 entorno-linux-64.lock: $(sha "$LOCK" 2>/dev/null | cut -d' ' -f1)"
    echo "colmap bin: $COLMAP_BIN"
    if [ -x "$COLMAP_BIN" ]; then
      echo "colmap: $({ "$COLMAP_BIN" version 2>&1 || "$COLMAP_BIN" help 2>&1; } | grep -i -m1 colmap || echo '(sin linea de version)')"
    else echo "colmap: (aun no instalado)"; fi
    echo "sha256 correr.sh: $(sha "$AQUI/correr.sh" | cut -d' ' -f1)"
    echo "sha256 informe.py: $(sha "$AQUI/informe.py" 2>/dev/null | cut -d' ' -f1)"
    echo "modo: $([ "$SIN_GPU" = 1 ] && echo CPU || echo GPU); max_imagen=$MAX_IMG"
    echo "--- nvidia-smi"; { command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi 2>&1; } || echo "(no disponible)"
  } > "$OUT/versiones.txt"
  cp "$OUT/versiones.txt" "$OUT/revision.txt"
}

preflight() {
  local n vacias libre_kb libre_ent_kb bytes necesario_kb f usa_ent=0 dev_ent dev_sal
  if [ -z "${ANCORA_COLMAP:-}" ]; then
    [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || fatal "Esta prueba solo corre en Linux x86-64 (este equipo es $(uname -s) $(uname -m))."
    [ -f "$LOCK" ] || fatal "Falta entorno-linux-64.lock junto a correr.sh."
    command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1 || fatal "Se necesita curl o wget para la descarga inicial."
    colmap_ok || usa_ent=1
  else
    [ -x "$COLMAP_BIN" ] || fatal "ANCORA_COLMAP no apunta a un ejecutable: $ANCORA_COLMAP"
    log "ANCORA_COLMAP: se usa $COLMAP_BIN (sin micromamba ni entorno)."
  fi
  n=$(imagenes "$FOTOS" | tr -cd '\0' | wc -c | tr -d ' ')
  [ "$n" -ge 3 ] || fatal "Se encontraron $n fotos en $FOTOS (se necesitan al menos 3; formatos: jpg, jpeg, png, tif, tiff)."
  vacias=$(imagenes "$FOTOS" -size 0 | tr '\0' '\n')
  if [ -n "$vacias" ]; then log "Fotos de 0 bytes:"; log "$vacias"; fatal "Hay fotos vacias (0 bytes); copie de nuevo esos archivos."; fi
  bytes=$(imagenes "$FOTOS" | xargs -0 wc -c | awk '$2!="total"{s+=$1} END{print s+0}')
  necesario_kb=$((bytes * 30 / 1024)); [ "$necesario_kb" -ge 20971520 ] || necesario_kb=20971520
  libre_kb=$(df -Pk "$OUT" | awk 'NR==2{print $4}')
  if [ "$usa_ent" = 1 ]; then   # 8 GB for the environment, on the package folder's filesystem
    mkdir -p "$ENTORNO"
    dev_ent=$(df -Pk "$ENTORNO" | awk 'NR==2{print $1}'); dev_sal=$(df -Pk "$OUT" | awk 'NR==2{print $1}')
    libre_ent_kb=$(df -Pk "$ENTORNO" | awk 'NR==2{print $4}')
    if [ "$dev_ent" = "$dev_sal" ]; then necesario_kb=$((necesario_kb + 8388608))
    elif [ "${ANCORA_OMITIR_DISCO:-0}" != 1 ] && [ "$libre_ent_kb" -lt 8388608 ]; then
      fatal "Poco espacio en disco en $ENTORNO: libres $((libre_ent_kb / 1048576)) GB, se necesitan 8 GB para el entorno."
    fi
  fi
  [ "${ANCORA_OMITIR_DISCO:-0}" = 1 ] || [ "$libre_kb" -ge "$necesario_kb" ] || fatal "Poco espacio en disco en $OUT: libres $((libre_kb / 1048576)) GB, se necesitan $((necesario_kb / 1048576)) GB."
  log "Fotos: $n ($((bytes / 1048576)) MB). Disco libre: $((libre_kb / 1048576)) GB."
  if [ "$SIN_GPU" != 1 ]; then
    command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi > "$OUT/nvidia-smi.txt" 2>&1 \
      || { tail -5 "$OUT/nvidia-smi.txt" 2>/dev/null; fatal "No se encontro la GPU NVIDIA (nvidia-smi no funciona). Instale/active el driver NVIDIA, o pruebe en otro equipo."; }
    # The GPU must be FREE: a run on a shared card that already holds most of its memory fails on every photo.
    local fila idx nombre_gpu total usada libre util
    fila="$(nvidia-smi --query-gpu=index,name,memory.total,memory.used,memory.free,utilization.gpu --format=csv,noheader,nounits 2>&1 \
      | sort -t, -k5,5 -n -r | head -1)"
    IFS=, read -r idx nombre_gpu total usada libre util <<< "$fila"
    idx="$(echo "$idx" | tr -d ' ')"; libre="$(echo "$libre" | tr -d ' ')"; total="$(echo "$total" | tr -d ' ')"
    usada="$(echo "$usada" | tr -d ' ')"; util="$(echo "$util" | tr -d ' ')"; nombre_gpu="$(echo "$nombre_gpu" | sed 's/^ *//')"
    case "$libre" in ''|*[!0-9]*) fatal "No se pudo leer la memoria libre de la GPU (nvidia-smi dijo: $fila).";; esac
    log "GPU $idx: $nombre_gpu. Memoria: $libre MiB libres de $total MiB ($usada MiB en uso). Uso de calculo: ${util}%. Se piden al menos $VRAM_MIN_MB MiB libres."
    if [ "$libre" -lt "$VRAM_MIN_MB" ]; then
      log "La GPU NO esta libre. Procesos que la estan usando:"; log "$(gpu_procesos)"
      fatal "La GPU no esta libre: solo hay $libre MiB libres de $total MiB (se necesitan al menos $VRAM_MIN_MB MiB). Libere la GPU (detenga lo que la usa, ver la lista de procesos en registro.log y nvidia-smi.txt) y lance el mismo comando otra vez."
    fi
    echo "$idx" > "$TRAB/.gpu-index"
  else
    log "MODO CPU (ANCORA_SIN_GPU=1): solo para pruebas."
  fi
  escribir_versiones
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

# ---- Step 0b: environment (micromamba + COLMAP from the lock file, all inside entorno/) ----
entorno() {
  local rc=0 hb real
  if colmap_ok; then echo "COLMAP ya funciona en $ENV_COLMAP"; return 0; fi
  mkdir -p "$ENTORNO/bin"
  if [ -x "$MM" ] && [ "$(sha "$MM" | cut -d' ' -f1)" = "$MM_SHA256" ]; then
    echo "micromamba $MM_VERSION ya descargado"
  else
    echo "Descargando micromamba $MM_VERSION (un solo ejecutable) desde github.com ..."
    rm -f "$MM" "$MM.parte"
    descargar "$MM_URL" "$MM.parte" || { rm -f "$MM.parte"; fatal "No se pudo descargar micromamba desde github.com (revise el acceso a internet; se respetan https_proxy/HTTPS_PROXY)."; }
    real="$(sha "$MM.parte" | cut -d' ' -f1)"
    [ "$real" = "$MM_SHA256" ] || { rm -f "$MM.parte"; fatal "La huella SHA-256 de micromamba no coincide (esperada $MM_SHA256, obtenida $real). No se ejecuta."; }
    chmod +x "$MM.parte"; mv "$MM.parte" "$MM"
    echo "micromamba verificado (SHA-256 correcta)"
  fi
  echo "Creando el entorno con COLMAP y sus librerias (~2,6 GB desde conda.anaconda.org; puede tardar 10-30 min) ..."
  rm -rf "$ENV_COLMAP"
  ( n=0; while sleep 5; do n=$((n + 1)); [ $((n % 12)) = 0 ] && echo "  ... sigue descargando ($(du -sm "$ENTORNO/pkgs" 2>/dev/null | cut -f1) MB en cache)"; done ) & hb=$!
  mm create -y -q -p "$ENV_COLMAP" -f "$LOCK" || rc=$?
  kill "$hb" 2>/dev/null || true; wait "$hb" 2>/dev/null || true
  if [ "$rc" != 0 ] || ! colmap_ok; then
    rm -rf "$ENV_COLMAP"
    fatal "No se pudo crear el entorno de COLMAP (codigo $rc). Revise el acceso a internet a github.com y conda.anaconda.org (se respetan https_proxy/HTTPS_PROXY) y el espacio en disco; vuelva a lanzar el mismo comando."
  fi
  echo "Entorno listo."
}

# ---- Steps 1-5 (all on the GPU; no CPU fallback) ----
# A COLMAP step can exit 0 even when it failed on every photo (it did on 11-nov with a full GPU), so each step
# below checks its own log and the database, and stops with a clear message.
extraer_con() { # extraer_con <0|1>
  colmap feature_extractor --database_path "$TRAB/database.db" --image_path "$FOTOS" \
    --ImageReader.camera_model OPENCV --ImageReader.single_camera_per_folder 1 \
    --FeatureExtraction.use_gpu "$1" --FeatureExtraction.max_image_size "$MAX_IMG" 2>&1 | tee "$TRAB/extraccion.log"
}
extraer() {
  local rc=0 total fallidas con_rasgos
  rm -f "${TRAB:?}"/database.db*
  extraer_con "$GPU" || rc=$?
  if [ "$GPU" = 1 ] && gpu_error_en "$TRAB/extraccion.log"; then
    mensaje_gpu "extraccion de rasgos"
    fatal "La GPU no tuvo memoria libre o fallo (CUDA) al extraer rasgos. Libere la GPU y vuelva a lanzar el mismo comando."
  fi
  [ "$rc" = 0 ] || fatal "COLMAP termino con error (codigo $rc) al extraer rasgos."
  total=$(wc -l < "$OUT/entrada-sha256.txt" | tr -d ' ')
  fallidas=$(grep -c 'FAILURE' "$TRAB/extraccion.log" || true)
  con_rasgos=$(db_cuenta "select count(*) from keypoints where rows > 0")
  if [ "$con_rasgos" -lt 0 ]; then con_rasgos=$((total - fallidas)); fi   # no python3: trust the log
  echo "Extraccion: $con_rasgos de $total fotos con rasgos ($fallidas con error)."
  [ "$con_rasgos" -gt 0 ] || fatal "No se extrajo ningun rasgo de las $total fotos (ver los errores arriba y trabajo/extraccion.log)."
  if [ "$fallidas" -gt 0 ]; then
    echo "AVISO: $fallidas fotos fallaron:"; grep 'FAILURE' "$TRAB/extraccion.log" | head -5
    [ $((fallidas * 20)) -lt "$total" ] || fatal "Fallaron $fallidas de $total fotos (5% o mas); no se sigue."
  fi
}
emparejar() {
  local rc=0 pares
  colmap exhaustive_matcher --database_path "$TRAB/database.db" --FeatureMatching.use_gpu "$GPU" 2>&1 \
    | tee "$TRAB/emparejado.log" || rc=$?
  if [ "$GPU" = 1 ] && gpu_error_en "$TRAB/emparejado.log"; then
    mensaje_gpu "emparejado"
    fatal "La GPU no tuvo memoria libre o fallo (CUDA) al emparejar. Libere la GPU y vuelva a lanzar el mismo comando."
  fi
  [ "$rc" = 0 ] || fatal "COLMAP termino con error (codigo $rc) al emparejar."
  pares=$(db_cuenta "select count(*) from two_view_geometries where rows > 0")
  echo "Emparejado: $pares pares de fotos con geometria verificada."
  [ "$pares" != 0 ] || fatal "Ningun par de fotos coincidio (0 pares verificados): no hay con que reconstruir."
}
mapa() { # mapa <nombre> <carpeta de salida> <comando y argumentos...>: runs one mapper and checks it produced a model
  local nombre="$1" dir="$2" rc=0; shift 2
  rm -rf "${dir:?}"; mkdir -p "$dir"
  "$@" 2>&1 | tee "$TRAB/$nombre.log" || rc=$?
  if [ "$GPU" = 1 ] && gpu_error_en "$TRAB/$nombre.log"; then mensaje_gpu "$nombre"; return 1; fi
  [ "$rc" = 0 ] || return "$rc"
  ls -d "$dir"/*/ >/dev/null 2>&1 || { echo "ERROR: $nombre termino sin producir ningun modelo (ver trabajo/$nombre.log)."; return 1; }
}
global() {
  local extra=()
  [ "$GPU" = 1 ] || extra=(--GlobalMapper.gp_use_gpu 0 --GlobalMapper.ba_ceres_use_gpu 0)   # only in the local CPU test mode
  mapa global "$TRAB/global" colmap global_mapper --database_path "$TRAB/database.db" --image_path "$FOTOS" \
    --output_path "$TRAB/global" ${extra[@]+"${extra[@]}"}
}
incremental() {
  mapa incremental "$TRAB/incremental" colmap mapper --database_path "$TRAB/database.db" --image_path "$FOTOS" --output_path "$TRAB/incremental"
}
exportar() { # exportar <corrida> <n>: analysis text + TXT + PLY for one sub-model
  local c="$1" n="$2" d="modelos/$1/$2"
  rm -rf "${OUT:?}/$d"; mkdir -p "$OUT/$d"
  colmap model_analyzer --path "$TRAB/$c/$n" > "$OUT/$d/analisis.txt" 2>&1 || true
  colmap model_converter --input_path "$TRAB/$c/$n" --output_path "$OUT/$d" --output_type TXT || return 1
  colmap model_converter --input_path "$TRAB/$c/$n" --output_path "$OUT/$d/puntos.ply" --output_type PLY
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
  colmap model_aligner --input_path "$TRAB/$c/$mejor" --output_path "$TRAB/$c-alineado" \
    --database_path "$TRAB/database.db" --alignment_type enu --alignment_max_error 5 2>&1 | tee "$MOD/$c/alineado.log"
  colmap model_converter --input_path "$TRAB/$c-alineado" --output_path "$MOD/$c/alineado" --output_type TXT || return 1
  colmap model_converter --input_path "$TRAB/$c-alineado" --output_path "$MOD/$c/alineado/puntos.ply" --output_type PLY
}

log "Prueba del servidor AncoRA. Fotos: $FOTOS  Salida: $OUT  COLMAP: $COLMAP_BIN"
rm -f "$TRAB/.listo-preflight"   # checks (GPU, disk, same photos) always run, also when resuming
paso preflight fatal preflight
if [ -z "${ANCORA_COLMAP:-}" ]; then
  colmap_ok || rm -f "$TRAB/.listo-entorno"   # marker without a working COLMAP: redo
  paso entorno fatal entorno
fi
escribir_versiones   # now with the real COLMAP version
if [ "$GPU" = 1 ] && [ -s "$TRAB/.gpu-index" ]; then   # use the card the preflight checked (the one with most free memory)
  export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES="$(cat "$TRAB/.gpu-index")"
  log "GPU elegida: indice $CUDA_VISIBLE_DEVICES"
fi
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

# GPS priors: feature_extractor stores the EXIF GPS of each photo in the database (table pose_priors),
# which is what model_aligner --database_path reads. Counted there (the log line is only a fallback).
con_gps=$(db_cuenta "select count(*) from pose_priors")
[ "$con_gps" -ge 0 ] || con_gps=$(grep -c 'GPS: *LAT=' "$TRAB/extraccion.log" 2>/dev/null || true)
log "Fotos con GPS en el EXIF: ${con_gps:-0}"
for c in global incremental; do
  [ -d "$MOD/$c" ] || continue
  if [ "${con_gps:-0}" -ge 3 ]; then paso "alineacion-$c" seguir alinear "$c"
  else log "$c: sin GPS: no se alinea"; fi
done
exit 0
