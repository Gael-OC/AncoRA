#!/usr/bin/env bash
# Mapa del campus AncoRA: reconstruccion 3D (COLMAP 4.2.1 + ALIKED/DISK/LightGlue/RoMa en GPU) y su evaluacion con las marcas medidas.
# Un solo comando, sin contenedores ni root: micromamba + el lock conda se instalan DENTRO de la carpeta del paquete (entorno/).
# Retoma exacto si se corta (marcas por paso), y SIEMPRE deja un zip en resultados/ (parciales A, B, C y el final), aunque algo falle.
# Todo el calculo importante va por GPU, sin respaldo en CPU: si la GPU falla o no esta libre, se detiene con un mensaje claro.
# Uso: bash correr.sh                                   (fotos en ./fotos, salida en ./resultados, junto al script)
#      bash correr.sh <carpeta_fotos> [carpeta_salida]
# Env: ANCORA_VRAM_MIN_MB   memoria libre minima de la GPU para empezar (defecto: gpu.vram_min_mb de config/campus.json = 30000)
#      ANCORA_HORAS_MAX     presupuesto de horas: pasado ese tiempo se omiten las etapas opcionales (incremental, roma, densa); 0 = sin limite
#      ANCORA_DISCO_MIN_GB  espacio libre minimo en disco (defecto 150)
#      --- solo desarrollo / pruebas locales, nunca en el servidor ---
#      ANCORA_COLMAP=<binario>  usa ese COLMAP (no baja micromamba ni crea el entorno)     ANCORA_PY=<python>  usa ese python
#      ANCORA_PESOS=<carpeta>  carpeta de pesos ya descargados (defecto entorno/pesos)
#      ANCORA_SIN_GPU=1  modo CPU      ANCORA_OMITIR_DISCO=1  omite la revision de disco
#      ANCORA_ENSAYO=1   modo ensayo: prueba TODO el flujo con CPU y pocas fotos (subconjunto de la seccion "ensayo" de la config);
#                        no pide GPU ni VRAM, no baja el entorno; salida por defecto en ./resultados-ensayo
set -Eeuo pipefail

REV=3          # script revision: when it changes, the step markers of an older run are discarded (the environment is kept)
AQUI="$(cd "$(dirname "$0")" && pwd)"
ENSAYO="${ANCORA_ENSAYO:-0}"
SIN_GPU="${ANCORA_SIN_GPU:-0}"
[ "$ENSAYO" = 1 ] && SIN_GPU=1
if [ "$SIN_GPU" = 1 ]; then GPU=0; else GPU=1; fi
USA_ENTORNO=1; if [ -n "${ANCORA_COLMAP:-}" ] || [ "$ENSAYO" = 1 ]; then USA_ENTORNO=0; fi

ENTORNO="$AQUI/entorno"; ENV_MAPA="$ENTORNO/mapa"; MM="$ENTORNO/bin/micromamba"
LOCK="$AQUI/entorno-linux-64.lock"; PIPREQ="$AQUI/requisitos-pip.txt"; PESOSLOCK="$AQUI/pesos.lock"
MM_VERSION=2.10.0
MM_URL="https://github.com/mamba-org/micromamba-releases/releases/download/2.10.0-0/micromamba-linux-64"
MM_SHA256=701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd

# Python and COLMAP: the environment's own, or the ones given for local development.
if [ -n "${ANCORA_COLMAP:-}" ]; then
  COLMAP_BIN="$(cd "$(dirname "$ANCORA_COLMAP")" 2>/dev/null && pwd)/$(basename "$ANCORA_COLMAP")"
elif [ "$USA_ENTORNO" = 1 ]; then COLMAP_BIN="$ENV_MAPA/bin/colmap"
else COLMAP_BIN="$(command -v colmap 2>/dev/null || echo colmap-no-encontrado)"; fi
if [ -n "${ANCORA_PY:-}" ]; then PY="$ANCORA_PY"
elif [ "$USA_ENTORNO" = 1 ]; then PY="$ENV_MAPA/bin/python"
else PY="$(command -v python3 2>/dev/null || echo python3-no-encontrado)"; fi
# PYB: python for small helper jobs (reading the config, counting): the real one if it exists, else the system python3.
PYB=""
pyb() { if [ -x "$PY" ]; then PYB="$PY"; else PYB="$(command -v python3 2>/dev/null || true)"; fi; }
pyb
export QT_QPA_PLATFORM=offscreen PYTHONUNBUFFERED=1
export ANCORA_SIN_GPU="$SIN_GPU" ANCORA_ENSAYO="$ENSAYO" ANCORA_COLMAP="$COLMAP_BIN" ANCORA_PESOS="${ANCORA_PESOS:-$ENTORNO/pesos}"
if [ "$USA_ENTORNO" = 1 ]; then export PATH="$PATH:$ENV_MAPA/bin"; fi
PAQUETE="$(printf %s "$(basename "$AQUI")" | tr -c 'A-Za-z0-9._-' '-')"   # package name, goes into the results file names

ENT="${1:-$AQUI/fotos}"
if [ -n "${2:-}" ]; then SAL="$2"; elif [ "$ENSAYO" = 1 ]; then SAL="$AQUI/resultados-ensayo"; else SAL="$AQUI/resultados"; fi
[ -d "$ENT" ] || { echo "ERROR: no existe la carpeta de fotos: $ENT  (uso: bash correr.sh [carpeta_fotos] [carpeta_salida])" >&2; exit 2; }
FOTOS="$(cd "$ENT" && pwd)"
mkdir -p "$SAL"
OUT="$(cd "$SAL" && pwd)"
TRAB="$OUT/trabajo"; LOG="$OUT/registro.log"; TIEMPOS="$OUT/tiempos.tsv"; CORR="$OUT/corridas"
mkdir -p "$TRAB" "$CORR" "$OUT/marcas"
rm -f "$TRAB/.motivo" "$OUT/ERRORES.txt"
CFG_ORIG="$AQUI/config/campus.json"; CFG="$TRAB/campus.efectivo.json"
CAT="${ANCORA_CATALOGO:-$AQUI/catalogo.csv}"; CONTROL="$AQUI/control/marcas.json"; DET="$OUT/marcas/detecciones.json"

# Markers of a run made by an older script revision cannot be trusted: start those steps again. The environment is kept.
if [ "$(cat "$TRAB/.rev" 2>/dev/null || echo 0)" != "$REV" ]; then
  find "$TRAB" -maxdepth 1 -name '.listo-*' -exec rm -f {} + 2>/dev/null || true
  rm -f "$OUT/nvidia-smi-etapas.txt"
  echo "$REV" > "$TRAB/.rev"
fi
[ -f "$TIEMPOS" ] || printf 'paso\tinicio\tfin\tsegundos\testado\n' > "$TIEMPOS"

FALLOS=""      # steps that failed but let the job go on
OMITIDOS=""    # steps that could not run because an earlier one failed
AVISOS=""      # steps skipped on purpose (time budget)
ABORTADO=""    # fatal reason, if any
EN_PASO=0      # 1 inside a step: its stdout is already stamped and appended to the log
PASO_ACTUAL=""
ZIP_RES=""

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
# fatal: stops the whole run (exit 99 inside a step: paso turns it into an abort; exit 1 in the main shell).
fatal() {
  log "ERROR: $*"; echo "$*" > "$TRAB/.motivo"; echo "ERROR: $*" >> "$OUT/ERRORES.txt"
  if [ "$EN_PASO" = 1 ]; then exit 99; else exit 1; fi
}
# falla: records a step failure message in ERRORES.txt. Use as:  { falla "texto"; return 1; }
falla() { echo "ERROR: $*"; echo "[$PASO_ACTUAL] $*" >> "$OUT/ERRORES.txt"; return 0; }
# sin_datos: a step that cannot run because a previous step failed (paso records it as "omitido por falta de datos").
sin_datos() { echo "AVISO: no se puede correr '$PASO_ACTUAL': $*"; return 77; }
necesita() { # necesita <archivo...>: returns 77 if any is missing or empty
  local f
  for f in "$@"; do if [ ! -s "$f" ]; then sin_datos "falta ${f#$OUT/} (un paso anterior fallo)"; return 77; fi; done
  return 0
}

# ---- config, tools ----
cfg() { # cfg <ruta.punteada> <defecto>: value from the effective config (or the default)
  local v
  if [ -n "$PYB" ] && [ -f "$CFG" ]; then
    if v="$("$PYB" -I -c 'import json,sys
d=json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."):
    d=d.get(k) if isinstance(d,dict) else None
if d is None: sys.exit(3)
if isinstance(d,bool): print("true" if d else "false")
elif isinstance(d,(dict,list)): print(json.dumps(d))
else: print(d)' "$CFG" "$1" 2>/dev/null)"; then printf '%s\n' "$v"; return 0; fi
  fi
  printf '%s\n' "$2"
}
habilitada() { # habilitada <etapa>: is it in config "orden"?
  local o; o="$(cfg orden '')"
  [ -z "$o" ] && return 0
  case "$o" in *"\"$1\""*) return 0;; esac
  return 1
}
colmap() { "$COLMAP_BIN" "$@"; }
colmap_ok() { [ -x "$COLMAP_BIN" ] && { "$COLMAP_BIN" help >/dev/null 2>&1 || "$COLMAP_BIN" -h >/dev/null 2>&1; }; }
py_mapa() { "$PY" -I -u "$AQUI/codigo/mapa.py" "$@"; }   # entry point of the Python modules
imagenes() { find -L "$1" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.tif' -o -iname '*.tiff' \) "${@:2}" -print0 | sort -z; }
db_cuenta() { # db_cuenta <database.db> <consulta SQL>: number returned by the query, or -1 if python is not available
  [ -n "$PYB" ] || { echo -1; return 0; }
  "$PYB" -I -c 'import sqlite3,sys; print(sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchone()[0])' "$1" "$2" 2>/dev/null || echo -1
}
n_catalogo() {
  [ -n "$PYB" ] || { echo -1; return 0; }
  "$PYB" -I -c 'import csv,sys; print(sum(1 for _ in csv.DictReader(open(sys.argv[1], encoding="utf-8", newline=""))))' "$CAT" 2>/dev/null || echo -1
}

armar_config() { # trabajo/campus.efectivo.json = config + (modo ensayo) + variables de entorno
  [ -n "$PYB" ] || return 1
  "$PYB" -I - "$CFG_ORIG" "$CFG" "$ENSAYO" "${ANCORA_HORAS_MAX:-}" "${ANCORA_VRAM_MIN_MB:-}" <<'PY'
import json, sys
src, dst, ensayo, horas, vram = sys.argv[1:6]
cfg = json.load(open(src, encoding="utf-8"))
def mezclar(a, b):
    for k, v in b.items():
        if k.startswith("_") or k in ("camaras", "max_fotos"):
            continue
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            mezclar(a[k], v)
        else:
            a[k] = v
if ensayo == "1":
    mezclar(cfg, cfg.get("ensayo", {}))
    cfg["modo_ensayo"] = True
if horas:
    cfg["presupuesto_horas"] = float(horas)
if vram:
    cfg.setdefault("gpu", {})["vram_min_mb"] = int(vram)
json.dump(cfg, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
PY
}
armar_ensayo() { # modo ensayo: subset of the catalogue (first photos of one session of the chosen cameras) + symlinks
  "$PYB" -I - "$CFG_ORIG" "$AQUI/catalogo.csv" "$ENT_ORIG" "$TRAB/catalogo.csv" "$TRAB/fotos" <<'PY'
import csv, json, os, shutil, sys
cfg_path, cat_in, fotos_in, cat_out, fotos_out = sys.argv[1:6]
ens = json.load(open(cfg_path, encoding="utf-8")).get("ensayo", {})
camaras, maxf = ens.get("camaras", ["15t"]), int(ens.get("max_fotos", 12))
with open(cat_in, encoding="utf-8", newline="") as f:
    r = csv.DictReader(f); campos = r.fieldnames; filas = list(r)
def clave(x):
    try: o = float(x.get("orden") or 0)
    except ValueError: o = 0.0
    return (x.get("sesion", ""), o, x.get("imagen", ""))
elegidas = []
for cam in camaras:
    de_cam = sorted((x for x in filas if x.get("camara") == cam and os.path.exists(os.path.join(fotos_in, x["imagen"]))), key=clave)
    elegidas += de_cam[:maxf]
if not elegidas:
    sys.exit("el ensayo no encontro fotos de las camaras %s en el catalogo" % camaras)
shutil.rmtree(fotos_out, ignore_errors=True)
for x in elegidas:
    dst = os.path.join(fotos_out, x["imagen"]); os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.symlink(os.path.realpath(os.path.join(fotos_in, x["imagen"])), dst)
with open(cat_out, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=campos); w.writeheader(); w.writerows(elegidas)
print("ensayo: %d fotos de %s" % (len(elegidas), ",".join(camaras)))
PY
}
ENT_ORIG="$FOTOS"

# ---- GPU and error helpers ----
gpu_procesos() { # who is using the GPU right now (pid, user, memory, command), to tell the administrator what to stop
  command -v nvidia-smi >/dev/null 2>&1 || return 0
  nvidia-smi --query-compute-apps=pid,used_memory,process_name --format=csv,noheader,nounits 2>/dev/null \
    | while IFS=, read -r pid mem name; do
        pid="$(echo "$pid" | tr -d ' ')"; [ -n "$pid" ] || continue
        printf '  pid %s  usuario %s  %s MiB  %s\n' "$pid" "$(ps -o user= -p "$pid" 2>/dev/null | tr -d ' ' || echo '?')" \
          "$(echo "$mem" | tr -d ' ')" "$(echo "$name" | sed 's/^ *//')"
      done
}
GPU_ERR_RE='out of memory|CUDA error|cudaError|CUDA_ERROR|no CUDA-capable|CUDA driver version is insufficient|CuTexImage|cudaMalloc|CUBLAS_STATUS|cuDNN error'
gpu_error_en() { grep -Eqi "$GPU_ERR_RE" "$1" 2>/dev/null; }   # gpu_error_en <archivo>: true if that log shows a GPU/CUDA failure
gpu_libre_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>/dev/null | sort -n -r | head -1 | tr -d ' '; }
gpu_libre_ok() { local l; l="$(gpu_libre_mb)"; case "$l" in ''|*[!0-9]*) return 1;; esac; [ "$l" -ge "$VRAM_MIN_MB" ]; }
gpu_estado() { # gpu_estado <etapa>: one line with the memory in use, to the log and to nvidia-smi-etapas.txt
  [ "$GPU" = 1 ] || return 0
  local l
  l="$(nvidia-smi --query-gpu=memory.used,memory.free,utilization.gpu,temperature.gpu --format=csv,noheader 2>&1 | head -1)"
  printf '[%s] %s: GPU memoria usada/libre, uso, temperatura: %s\n' "$(date '+%F %T')" "$1" "$l" >> "$OUT/nvidia-smi-etapas.txt"
  log "GPU antes de $1: $l"
}
mensaje_gpu() { # mensaje_gpu <paso>: explains that the GPU failed or is not free
  local libre
  libre="$(nvidia-smi --query-gpu=memory.free,memory.total --format=csv,noheader 2>/dev/null | head -1)"
  { echo "La GPU fallo en '$1' (memoria insuficiente u otro error de CUDA). Memoria libre ahora: ${libre:-?}."
    echo "Procesos que usan la GPU en este momento:"; gpu_procesos
    echo "Libere la GPU (necesitamos al menos $((VRAM_MIN_MB / 1000)) GB libres y de uso exclusivo durante la corrida) y lance el mismo comando otra vez: retoma donde quedo."
  } | tee -a "$OUT/ERRORES.txt"
}
# gpu_fallo <paso>: after a GPU error in a step. If the GPU is no longer usable/free the whole run stops (99); otherwise only the step fails.
gpu_fallo() {
  mensaje_gpu "$1"
  if ! command -v nvidia-smi >/dev/null 2>&1 || ! nvidia-smi >/dev/null 2>&1 || ! gpu_libre_ok; then
    echo "La GPU fallo en '$1' y ya no esta libre: se detiene toda la corrida (no se sigue con resultados vacios)." | tee -a "$OUT/ERRORES.txt"
    echo "La GPU fallo en '$1' (error de CUDA o memoria no libre); libere la GPU y lance el mismo comando otra vez." > "$TRAB/.motivo"
    return 99
  fi
  return 1
}
# ejecutar <nombre-log> <comando...>: runs it, keeps its output in trabajo/<nombre>.log and treats a GPU error as a failure even if it exited 0
ejecutar() {
  local n="$1" rc=0; shift
  "$@" 2>&1 | tee "$TRAB/$n.log" || rc=$?
  if [ "$GPU" = 1 ] && gpu_error_en "$TRAB/$n.log"; then gpu_fallo "$n"; return $?; fi
  return "$rc"
}
# resumen_errores <archivo> <paso>: the most repeated error lines of that step, to the screen, the log and ERRORES.txt
resumen_errores() {
  [ -s "$1" ] || return 0
  { echo "--- Errores de '$2' (lineas mas repetidas; el detalle completo esta en trabajo/$(basename "$1")):"
    grep -E '^[EF][0-9]{8} |ERROR|Error|error:|FAILURE|Failed|failed|out of memory|invalid argument|CUDA|Traceback' "$1" \
      | grep -v '^ERROR:' | sed -E 's/^([EFW])[0-9]{8} [0-9:.]+ +[0-9]+ /\1 /; s/[^ ]+ FAILURE/<foto> FAILURE/; s/\[[0-9]+\/[0-9]+\]/[n\/N]/; s/[0-9]{8,}/N/g' \
      | sort | uniq -c | sort -rn | head -8 | cut -c1-300 || true
    echo "--- Ultimas lineas de '$2':"; tail -n 6 "$1" | cut -c1-300
  } | tee -a "$OUT/ERRORES.txt"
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

# ---- time budget (optional stages: incremental, roma, densa) ----
horas_gastadas() { awk -F'\t' 'NR>1 && $5 !~ /^omitido/ {s+=$4} END{printf "%.6f", s/3600}' "$TIEMPOS"; }
presupuesto_agotado() { # true if config presupuesto_horas > 0 and the steps already took that many hours
  local p g; p="$(cfg presupuesto_horas 0)"
  awk -v p="$p" 'BEGIN{exit !(p+0 > 0)}' || return 1
  g="$(horas_gastadas)"
  awk -v g="$g" -v p="$p" 'BEGIN{exit !(g+0 >= p+0)}'
}

# paso <nombre> <fatal|seguir|opcional> <funcion...>: skip if marker exists, time it, record status.
#   fatal: a failure stops the run. seguir: a failure is recorded and the run goes on. opcional: seguir + skipped when the time budget is spent.
#   A step that returns 77 had no input (an earlier step failed); 99 aborts the run (GPU lost).
#   tiempos.tsv states: ok, omitido (marker / budget), fallo(N) (informe counts anything else as a problem).
paso() {
  local nombre="$1" modo="$2"; shift 2
  local marca="$TRAB/.listo-$nombre" raw="$TRAB/log-$nombre.txt" i0 i1 t0 t1 rc=0 est
  if [ -f "$marca" ]; then
    log "== $nombre: ya estaba hecho, se omite"
    printf '%s\t-\t-\t0\tomitido\n' "$nombre" >> "$TIEMPOS"; return 0
  fi
  if [ "$modo" = opcional ] && presupuesto_agotado; then
    log "== $nombre: AVISO: se omite porque ya se gastaron $(horas_gastadas) h del presupuesto ($(cfg presupuesto_horas 0) h); lance otra vez con otro ANCORA_HORAS_MAX para hacerlo"
    printf '%s\t-\t-\t0\tomitido\n' "$nombre" >> "$TIEMPOS"
    AVISOS="$AVISOS $nombre"; echo "$nombre: omitido por presupuesto de horas" >> "$OUT/AVISOS.txt"; return 0
  fi
  PASO_ACTUAL="$nombre"
  gpu_estado "$nombre"
  log "== $nombre: inicio"
  i0=$(date '+%F %T'); t0=$(date +%s)
  # raw output of the step is kept whole in trabajo/log-<paso>.txt; registro.log gets it without consecutive repeats
  ( EN_PASO=1; "$@" ) 2>&1 | tee "$raw" | colapsar | stamp | tee -a "$LOG" || rc=$?
  i1=$(date '+%F %T'); t1=$(date +%s)
  est="ok"; [ "$rc" = 0 ] || est="fallo($rc)"
  printf '%s\t%s\t%s\t%s\t%s\n' "$nombre" "$i0" "$i1" "$((t1 - t0))" "$est" >> "$TIEMPOS"
  if [ "$rc" = 0 ]; then touch "$marca"; log "== $nombre: listo en $((t1 - t0)) s"; return 0; fi
  if [ "$rc" = 77 ]; then
    log "== $nombre: omitido (falta un resultado anterior)"; OMITIDOS="$OMITIDOS $nombre"
    echo "[$nombre] omitido: falta un resultado de un paso anterior" >> "$OUT/ERRORES.txt"; return 0
  fi
  log "== $nombre: FALLO (codigo $rc)"
  resumen_errores "$raw" "$nombre" | stamp | tee -a "$LOG" || true
  FALLOS="$FALLOS $nombre"
  if [ "$modo" = fatal ] || [ "$rc" = 99 ]; then
    ABORTADO="$(cat "$TRAB/.motivo" 2>/dev/null || echo "fallo el paso '$nombre'; ver registro.log")"
    exit 1
  fi
  return 0
}

# ---- zips ----
ZIPBIN=""
for z in "$ENV_MAPA/bin/zip" "$(command -v zip 2>/dev/null || true)"; do
  if [ -n "$z" ] && [ -x "$z" ]; then ZIPBIN="$z"; break; fi
done
# lista_final / lista_parcial: relative paths (to $OUT) that go into each kind of zip. Never the databases, the .h5 files or photos.
lista_final() {
  ( cd "$OUT" || exit 0
    find . -type f ! -path './trabajo/*' ! -name 'resultados-*' ! -name 'parcial-*' ! -name '*.db' ! -name '*.db-*' ! -name '*.h5' \
      ! -name 'images.txt' ! -name 'points3D.txt' ! -name '.DS_Store' -print | sed 's|^\./||'
    if [ -d trabajo ]; then
      find trabajo -maxdepth 2 -type f \( -name '*.log' -o -name 'log-*.txt' -o -name 'campus.efectivo.json' -o -name 'ranking.json' \) -print
    fi
    true )
}
lista_parcial() {
  local max_mb; max_mb="$(cfg zip.max_modelo_parcial_mb 1024)"
  ( cd "$OUT" || exit 0
    for f in registro.log tiempos.tsv ERRORES.txt AVISOS.txt versiones.txt revision.txt nvidia-smi.txt nvidia-smi-etapas.txt informe.md informe-parcial.md \
             metricas.json ranking.json; do if [ -f "$f" ]; then echo "$f"; fi; done
    if [ -d marcas ]; then find marcas -type f -print; fi
    if [ -d final ]; then find final -type f \( -name '*.json' -o -name '*.txt' -o -name '*.csv' \) ! -name images.txt ! -name points3D.txt -print; fi
    for d in corridas/*/; do
      [ -d "$d" ] || continue
      d="${d%/}"
      for f in metricas.json marcas3d.json pseudo.json; do if [ -f "$d/$f" ]; then echo "$d/$f"; fi; done
      if [ -d "$d/modelo-metrico" ]; then
        kb=$(du -sk "$d/modelo-metrico" 2>/dev/null | cut -f1); kb=${kb:-0}
        if [ "$kb" -lt $((max_mb * 1024)) ]; then find "$d/modelo-metrico" -type f ! -name images.txt ! -name points3D.txt -print; fi
      fi
    done
    if [ -d trabajo ]; then find trabajo -maxdepth 2 -type f \( -name '*.log' -o -name 'log-*.txt' -o -name 'campus.efectivo.json' \) -print; fi
    true ) | sort -u
}
comprimir() { # comprimir <destino.zip> <archivo-con-la-lista>: sets ZIP_RES to what was written (zip, else python zipfile, else tar.gz)
  local z="$1" l="$2"; ZIP_RES=""
  rm -f "$z"
  if [ -n "$ZIPBIN" ] && (cd "$OUT" && "$ZIPBIN" -q -@ "$z" < "$l"); then ZIP_RES="$z"; return 0; fi
  rm -f "$z"
  if [ -n "$PYB" ] && (cd "$OUT" && "$PYB" -I - "$z" "$l" <<'PY'
import sys, zipfile
dst, lista = sys.argv[1:3]
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
    for linea in open(lista, encoding="utf-8"):
        p = linea.rstrip("\n")
        if p:
            z.write(p)
PY
  ); then ZIP_RES="$z"; return 0; fi
  rm -f "$z"
  z="${z%.zip}.tar.gz"
  if (cd "$OUT" && tar -czf "$z" -T "$l"); then ZIP_RES="$z"; return 0; fi
  return 1
}
zip_parcial() { # zip_parcial <A|B|C>: light zip with the reports and metrics so far
  local letra="$1" lista="$TRAB/lista-parcial-$1.txt" destino
  if [ -n "$PYB" ]; then py_mapa informe parcial --salida "$OUT" --config "$CFG" --catalogo "$CAT" || echo "AVISO: no se pudo armar informe-parcial.md"; fi
  destino="$OUT/parcial-$letra-$(date +%Y%m%d-%H%M%S).zip"
  lista_parcial > "$lista"
  if ! comprimir "$destino" "$lista"; then falla "no se pudo crear el zip parcial $letra"; return 1; fi
  echo "Zip parcial $letra: $ZIP_RES ($(du -sk "$ZIP_RES" | cut -f1) KB)"
}

# On exit (success or not): report + zip, always.
al_salir() {
  local rc=$? ts host zipfinal lista
  trap - EXIT INT TERM HUP
  set +e
  log "Generando informe y zip final (codigo de salida del trabajo: $rc)"
  if [ -n "$PYB" ] && [ -d "$AQUI/codigo/ancora_mapa" ]; then
    py_mapa informe correr --salida "$OUT" --config "$CFG" --catalogo "$CAT" 2>&1 | stamp | tee -a "$LOG"
    [ "${PIPESTATUS[0]}" = 0 ] || log "AVISO: no se pudo armar informe.md (el resto va en el zip)"
  else
    log "AVISO: no hay python en el servidor; no se genera informe.md (el resto va en el zip)"
  fi
  ts="$(date +%Y%m%d-%H%M%S)"; host="$(hostname | tr -c 'A-Za-z0-9.\n-' '_')"
  lista="$TRAB/lista-final.txt"; lista_final > "$lista"
  zipfinal="$OUT/resultados-$PAQUETE-$ts-$host.zip"
  if comprimir "$zipfinal" "$lista"; then zipfinal="$ZIP_RES"; else zipfinal=""; fi
  echo
  echo "Archivo final para enviar: ${zipfinal:-(no se pudo crear)}"
  ls -1 "$OUT"/parcial-*.zip 2>/dev/null | sed 's/^/Zip parcial: /'
  if [ -n "$AVISOS" ]; then echo "Etapas omitidas por el presupuesto de horas:$AVISOS"; fi
  if [ "$rc" = 0 ] && [ -z "$FALLOS" ] && [ -z "$OMITIDOS" ]; then echo "RESULTADO FINAL: TODO BIEN."; exit 0; fi
  echo
  echo "=================== ERRORES ==================="
  if [ -s "$OUT/ERRORES.txt" ]; then cat "$OUT/ERRORES.txt"; else echo "(sin detalle; vea registro.log)"; fi
  echo "================================================"
  echo "RESULTADO FINAL: CON PROBLEMAS.${ABORTADO:+ Motivo: $ABORTADO}${FALLOS:+ Pasos con fallo:$FALLOS.}${OMITIDOS:+ Pasos omitidos por falta de datos:$OMITIDOS.} Envie igual los zips de arriba."
  if [ "$rc" != 0 ]; then exit "$rc"; fi
  exit 3
}
trap al_salir EXIT
trap 'exit 130' INT; trap 'exit 143' TERM; trap 'exit 129' HUP

# ---- Step 0: preflight ----
vram_min() { local v="${ANCORA_VRAM_MIN_MB:-}"; [ -n "$v" ] || v="$(cfg gpu.vram_min_mb 30000)"; echo "$v"; }
VRAM_MIN_MB="$(vram_min)"
escribir_versiones() { # versiones.txt / revision.txt; rewritten after the environment exists
  {
    echo "fecha: $(date '+%F %T %z')"; echo "host: $(hostname)"; echo "uname: $(uname -a)"
    echo "paquete: $PAQUETE  (script revision $REV)"
    echo "micromamba: $([ -x "$MM" ] && "$MM" --version 2>&1 | head -1 || echo '(no usado / aun no instalado)')"
    echo "sha256 entorno-linux-64.lock: $(sha "$LOCK" 2>/dev/null | cut -d' ' -f1)"
    echo "sha256 requisitos-pip.txt: $(sha "$PIPREQ" 2>/dev/null | cut -d' ' -f1)"
    echo "sha256 pesos.lock: $(sha "$PESOSLOCK" 2>/dev/null | cut -d' ' -f1)"
    echo "sha256 correr.sh: $(sha "$AQUI/correr.sh" | cut -d' ' -f1)"
    echo "sha256 config/campus.json: $(sha "$CFG_ORIG" 2>/dev/null | cut -d' ' -f1)"
    echo "sha256 catalogo.csv: $(sha "$CAT" 2>/dev/null | cut -d' ' -f1)"
    echo "colmap bin: $COLMAP_BIN"
    if [ -x "$COLMAP_BIN" ]; then
      echo "colmap: $({ "$COLMAP_BIN" version 2>&1 || "$COLMAP_BIN" help 2>&1; } | grep -i -m1 colmap || echo '(sin linea de version)')"
    else echo "colmap: (aun no instalado)"; fi
    echo "python: $PY"
    if [ -x "$PY" ]; then
      "$PY" -I -c 'import sys
print("python", sys.version.split()[0])
for m in ("numpy","scipy","h5py","cv2","torch","torchvision","kornia","PIL","einops","romatch"):
    try:
        mod = __import__(m); print(m, getattr(mod, "__version__", "?"))
    except Exception as e:
        print(m, "NO DISPONIBLE:", type(e).__name__)
try:
    import torch; print("torch cuda", torch.version.cuda, "disponible:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "")
except Exception: pass' 2>&1 || true
    fi
    echo "modo: $(if [ "$ENSAYO" = 1 ]; then echo ENSAYO; elif [ "$SIN_GPU" = 1 ]; then echo CPU; else echo GPU; fi)"
    echo "--- nvidia-smi"; { command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi 2>&1; } || echo "(no disponible)"
  } > "$OUT/versiones.txt"
  cp "$OUT/versiones.txt" "$OUT/revision.txt"
}

preflight() {
  local n libre_kb libre_ent_kb necesario_kb dev_ent dev_sal catn disco_min nuevo antes f
  disco_min="${ANCORA_DISCO_MIN_GB:-150}"
  if [ "$USA_ENTORNO" = 1 ]; then
    if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then fatal "Esto solo corre en Linux x86-64 (este equipo es $(uname -s) $(uname -m))."; fi
    [ -f "$LOCK" ] || fatal "Falta entorno-linux-64.lock junto a correr.sh."
    command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1 || fatal "Se necesita curl o wget para la descarga inicial."
  else
    [ -x "$COLMAP_BIN" ] || fatal "COLMAP no encontrado ($COLMAP_BIN): defina ANCORA_COLMAP=<binario>."
    [ -x "$PY" ] || fatal "Python no encontrado ($PY): defina ANCORA_PY=<python>."
    log "Modo de desarrollo: COLMAP $COLMAP_BIN, python $PY (sin micromamba ni entorno)."
  fi
  for f in config/campus.json control/marcas.json codigo/mapa.py pesos.lock; do
    [ -e "$AQUI/$f" ] || fatal "Falta $f en el paquete."
  done
  if [ "$ENSAYO" = 1 ]; then
    [ -n "$PYB" ] || fatal "El modo ensayo necesita python (ANCORA_PY)."
    [ -f "$AQUI/catalogo.csv" ] || fatal "Falta catalogo.csv."
    armar_ensayo || fatal "No se pudo armar el subconjunto del ensayo (seccion ensayo de config/campus.json)."
    CAT="$TRAB/catalogo.csv"; FOTOS="$TRAB/fotos"
    echo "$CAT" > "$TRAB/.catalogo-ruta"; echo "$FOTOS" > "$TRAB/.fotos-ruta"
  fi
  [ -f "$CAT" ] || fatal "Falta el catalogo de fotos: $CAT"
  armar_config || log "AVISO: aun no hay python para leer la configuracion; se usan los valores por defecto hasta que exista el entorno."
  VRAM_MIN_MB="$(vram_min)"
  n=$(imagenes "$FOTOS" | tr -cd '\0' | wc -c | tr -d ' ')
  catn=$(n_catalogo)
  [ "$n" -ge 3 ] || fatal "Se encontraron $n fotos en $FOTOS (se necesitan al menos 3)."
  if [ "$catn" -ge 0 ] && [ "$n" -lt "$catn" ]; then fatal "Faltan fotos: el catalogo lista $catn y en $FOTOS hay $n."; fi
  if [ -n "$(imagenes "$FOTOS" -size 0 | tr '\0' '\n')" ]; then fatal "Hay fotos vacias (0 bytes); copie de nuevo esos archivos."; fi
  libre_kb=$(df -Pk "$OUT" | awk 'NR==2{print $4}')
  necesario_kb=$((disco_min * 1048576))
  if [ "$USA_ENTORNO" = 1 ]; then   # 15 GB for the environment and weights: on the same disk, or on its own
    mkdir -p "$ENTORNO"
    dev_ent=$(df -Pk "$ENTORNO" | awk 'NR==2{print $1}'); dev_sal=$(df -Pk "$OUT" | awk 'NR==2{print $1}')
    libre_ent_kb=$(df -Pk "$ENTORNO" | awk 'NR==2{print $4}')
    if [ "$dev_ent" != "$dev_sal" ] && [ "${ANCORA_OMITIR_DISCO:-0}" != 1 ] && [ "$libre_ent_kb" -lt 15728640 ]; then
      fatal "Poco espacio en disco en $ENTORNO: libres $((libre_ent_kb / 1048576)) GB, se necesitan 15 GB para el entorno y los pesos."
    fi
  fi
  if [ "${ANCORA_OMITIR_DISCO:-0}" != 1 ] && [ "$ENSAYO" != 1 ] && [ "$libre_kb" -lt "$necesario_kb" ]; then
    fatal "Poco espacio en disco en $OUT: libres $((libre_kb / 1048576)) GB, se necesitan unos $disco_min GB (ANCORA_DISCO_MIN_GB cambia ese minimo)."
  fi
  log "Fotos: $n (catalogo: $catn). Disco libre: $((libre_kb / 1048576)) GB."
  if [ "$GPU" = 1 ]; then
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
    log "MODO CPU / ENSAYO (ANCORA_SIN_GPU=1 o ANCORA_ENSAYO=1): solo para pruebas; no se revisa la GPU."
  fi
  # Resuming over a different catalogue would mix results: refuse.
  nuevo="$(sha "$CAT" | cut -d' ' -f1)"; antes="$(cat "$TRAB/.catalogo-sha" 2>/dev/null || true)"
  if [ -n "$antes" ] && [ "$antes" != "$nuevo" ] && [ -f "$TRAB/.listo-sift-extraer" ]; then
    fatal "El catalogo de fotos no es el de la corrida anterior en esta carpeta de salida. Use otra carpeta de salida (o borre esta) para empezar de cero."
  fi
  echo "$nuevo" > "$TRAB/.catalogo-sha"
  escribir_versiones
}

# ---- Step 1: environment (micromamba + lock conda + pip layer + weights, all inside entorno/) ----
firma_entorno() { { sha "$LOCK" | cut -d' ' -f1; sha "$PIPREQ" 2>/dev/null | cut -d' ' -f1; } | tr '\n' ' '; }
entorno() {
  local rc=0 hb real nuevo
  nuevo="$(firma_entorno)"
  if colmap_ok && [ -x "$PY" ] && [ "$(cat "$ENTORNO/.firma" 2>/dev/null || true)" = "$nuevo" ]; then
    echo "El entorno ya existe y coincide con los lock: $ENV_MAPA"
  else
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
    echo "Creando el entorno (COLMAP, PyTorch CUDA, opencv, ...; ~5 GB desde conda.anaconda.org; puede tardar 15-45 min) ..."
    rm -rf "$ENV_MAPA" "$ENTORNO/.firma"
    ( n=0; while sleep 5; do n=$((n + 1)); if [ $((n % 12)) = 0 ]; then echo "  ... sigue descargando ($(du -sm "$ENTORNO/pkgs" 2>/dev/null | cut -f1) MB en cache)"; fi; done ) & hb=$!
    mm create -y -q -p "$ENV_MAPA" -f "$LOCK" || rc=$?
    kill "$hb" 2>/dev/null || true; wait "$hb" 2>/dev/null || true
    if [ "$rc" != 0 ] || ! colmap_ok || [ ! -x "$PY" ]; then
      rm -rf "$ENV_MAPA"
      fatal "No se pudo crear el entorno (codigo $rc). Revise el acceso a internet a github.com y conda.anaconda.org (se respetan https_proxy/HTTPS_PROXY) y el espacio en disco; vuelva a lanzar el mismo comando."
    fi
    # pip layer: only if requisitos-pip.txt has requirement lines. Hash-pinned, no dependency resolution (the conda lock has them).
    if grep -qE '^[[:space:]]*[A-Za-z0-9]' "$PIPREQ" 2>/dev/null; then
      echo "Instalando la capa pip (requisitos-pip.txt, con hashes) ..."
      PIP_CACHE_DIR="$ENTORNO/xdg/cache/pip" PIP_DISABLE_PIP_VERSION_CHECK=1 \
        "$PY" -m pip install --no-input --require-hashes --no-deps --only-binary :all: -r "$PIPREQ" \
        || fatal "Fallo 'pip install --require-hashes' de requisitos-pip.txt (revise internet a pypi.org / files.pythonhosted.org)."
    fi
    echo "$nuevo" > "$ENTORNO/.firma"
    echo "Entorno listo."
  fi
  pyb
  echo "Descargando/verificando los pesos de los modelos (pesos.lock, con sha256) en $ANCORA_PESOS ..."
  py_mapa pesos descargar --destino "$ANCORA_PESOS" --lock "$PESOSLOCK" || fatal "Fallo la descarga o verificacion de los pesos (ver arriba; si fue la red, lance el mismo comando otra vez)."
}
# A short check that the environment can really do the work (imports, aruco, GPU kernel) before any hour-long step.
verificar_entorno() {
  pyb; armar_config || fatal "No se pudo armar la configuracion efectiva (python: $PY)."
  "$PY" -I - "$GPU" <<'PY' || fatal "El entorno de python esta incompleto o la GPU no funciona (ver arriba)."
import sys
gpu = sys.argv[1] == "1"
import numpy, scipy, h5py, cv2, PIL, torch, kornia
assert hasattr(cv2, "aruco") and hasattr(cv2.aruco, "ArucoDetector"), "este opencv no trae cv2.aruco"
print("python", sys.version.split()[0], "| numpy", numpy.__version__, "| opencv", cv2.__version__, "| torch", torch.__version__, "| kornia", kornia.__version__)
if gpu:
    assert torch.cuda.is_available(), "torch no ve la GPU (CUDA no disponible: driver NVIDIA muy viejo o GPU ocupada)"
    d = torch.device("cuda")
    x = torch.randn(2048, 2048, device=d)
    float((x @ x).sum().item())
    free, total = torch.cuda.mem_get_info()
    print("GPU:", torch.cuda.get_device_name(0), "| memoria libre %.1f de %.1f GB" % (free / 2**30, total / 2**30), "| CUDA de torch", torch.version.cuda)
PY
  if [ "$GPU" = 1 ] && "$COLMAP_BIN" version 2>&1 | grep -qi 'without \(GPU\|CUDA\)'; then
    fatal "Este COLMAP se compilo sin CUDA: no sirve para el servidor (revise entorno-linux-64.lock)."
  fi
  echo "Entorno verificado."
}

# ---- Step 2: catalogue, marks ----
catalogo_validar() {
  local h=(--hashes); [ "$ENSAYO" = 1 ] && h=()   # the ensayo subset may come from a test catalogue without real hashes
  py_mapa catalogo validar --catalogo "$CAT" --fotos "$FOTOS" ${h[@]+"${h[@]}"} --procesos 0 --config "$CFG" \
    || fatal "El catalogo o las fotos no coinciden (ver arriba): no se puede seguir."
}
marcas_detectar() {
  py_mapa marcas detectar --catalogo "$CAT" --fotos "$FOTOS" --salida "$DET" --procesos "$(cfg marcas.procesos 0)" --config "$CFG" || return $?
  [ -s "$DET" ] || { falla "no se escribio $DET"; return 1; }
}

# ---- SIFT (COLMAP, GPU) ----
SIFT="$TRAB/sift"
sift_extraer() {
  local rc=0 total fallidas con_rasgos db="$SIFT/database.db"
  mkdir -p "$SIFT"; rm -f "$SIFT"/database.db*
  ejecutar sift-extraccion colmap feature_extractor --database_path "$db" --image_path "$FOTOS" \
    --ImageReader.camera_model OPENCV --ImageReader.single_camera_per_folder 1 \
    --FeatureExtraction.use_gpu "$GPU" --FeatureExtraction.max_image_size "$(cfg sift.max_image_size 3200)" \
    --SiftExtraction.max_num_features "$(cfg sift.max_features 16384)" || rc=$?
  [ "$rc" != 99 ] || return 99
  [ "$rc" = 0 ] || fatal "La extraccion de rasgos SIFT fallo (codigo $rc; ver trabajo/sift-extraccion.log y los errores de arriba)."
  total=$(n_catalogo); fallidas=$(grep -c 'FAILURE' "$TRAB/sift-extraccion.log" || true)
  con_rasgos=$(db_cuenta "$db" "select count(*) from keypoints where rows > 0")
  if [ "$con_rasgos" -lt 0 ]; then con_rasgos=$((total - fallidas)); fi   # no python: trust the log
  echo "Extraccion SIFT: $con_rasgos de $total fotos con rasgos ($fallidas con error)."
  [ "$con_rasgos" -gt 0 ] || fatal "No se extrajo ningun rasgo de las $total fotos (ver los errores arriba y trabajo/sift-extraccion.log)."
  if [ "$fallidas" -gt 0 ]; then
    echo "AVISO: $fallidas fotos fallaron:"; grep 'FAILURE' "$TRAB/sift-extraccion.log" | head -5
    [ $((fallidas * 20)) -lt "$total" ] || fatal "Fallaron $fallidas de $total fotos (5% o mas); no se sigue."
  fi
}
sift_emparejar() {
  local rc=0 pares db="$SIFT/database.db"
  necesita "$db" || return $?
  ejecutar sift-emparejado colmap exhaustive_matcher --database_path "$db" --FeatureMatching.use_gpu "$GPU" || rc=$?
  if [ "$rc" = 99 ]; then return 99; fi
  if [ "$rc" != 0 ]; then falla "el emparejado exhaustivo de COLMAP fallo (codigo $rc)"; return 1; fi
  pares=$(db_cuenta "$db" "select count(*) from two_view_geometries where rows > 0")
  echo "Emparejado SIFT: $pares pares de fotos con geometria verificada."
  [ "$pares" != 0 ] || { falla "ningun par de fotos coincidio (0 pares verificados): no hay con que reconstruir"; return 1; }
}

# mapeo <id> <global|incremental> <database>: runs the COLMAP mapper over a database; models in trabajo/<id>/<tipo>/<n>
mapeo() {
  local id="$1" tipo="$2" db="$3" dir="$TRAB/$1/$2" extra=() rc=0
  necesita "$db" || return $?
  rm -rf "${dir:?}"; mkdir -p "$dir"
  if [ "$tipo" = global ]; then
    [ "$GPU" = 1 ] || extra=(--GlobalMapper.gp_use_gpu 0 --GlobalMapper.ba_ceres_use_gpu 0)   # only in the local CPU test mode
    ejecutar "$id-$tipo" colmap global_mapper --database_path "$db" --image_path "$FOTOS" --output_path "$dir" ${extra[@]+"${extra[@]}"} || rc=$?
  else
    ejecutar "$id-$tipo" colmap mapper --database_path "$db" --image_path "$FOTOS" --output_path "$dir" || rc=$?
  fi
  if [ "$rc" = 99 ]; then return 99; fi
  if [ "$rc" != 0 ]; then falla "el mapeador $tipo de '$id' fallo (codigo $rc; ver trabajo/$id-$tipo.log)"; return 1; fi
  ls -d "$dir"/*/ >/dev/null 2>&1 || { falla "el mapeador $tipo de '$id' termino sin producir ningun modelo (ver trabajo/$id-$tipo.log)"; return 1; }
}
# mayor_submodelo <carpeta con subcarpetas numericas>: prints the path of the sub-model with most registered images, then that number
mayor_submodelo() {
  "$PYB" -I - "$1" <<'PY'
import os, struct, sys
raiz = sys.argv[1]; mejor, mn = None, -1
for d in sorted(os.listdir(raiz)):
    p = os.path.join(raiz, d)
    if not (d.isdigit() and os.path.isdir(p)):
        continue
    f = os.path.join(p, "images.bin")
    if os.path.isfile(f):
        n = struct.unpack("<Q", open(f, "rb").read(8))[0]
    else:
        f = os.path.join(p, "images.txt")
        if not os.path.isfile(f):
            continue
        n = sum(1 for l in open(f) if l.strip() and not l.startswith("#")) // 2
    if n > mn:
        mn, mejor = n, p
if mejor is None:
    sys.exit(1)
print(mejor); print(mn)
PY
}
# metrica_corrida <id> <carpeta con los modelos>: copies the largest sub-model to corridas/<id>/modelo and measures it
metrica_corrida() {
  local id="$1" modelos="$2" run="$CORR/$1" sel mayor n
  necesita "$DET" || return $?
  [ -d "$modelos" ] || { sin_datos "no hay modelos de '$id'"; return 77; }
  sel="$(mayor_submodelo "$modelos")" || { sin_datos "'$id' no produjo ningun sub-modelo"; return 77; }
  mayor="$(printf '%s\n' "$sel" | sed -n 1p)"; n="$(printf '%s\n' "$sel" | sed -n 2p)"
  echo "Corrida $id: sub-modelo mayor $(basename "$mayor") con $n imagenes registradas."
  mkdir -p "$run"; rm -rf "${run:?}/modelo"; cp -R "$mayor" "$run/modelo"
  py_mapa metrica evaluar --modelo "$run/modelo" --detecciones "$DET" --control "$CONTROL" --catalogo "$CAT" --salida "$run" --corrida "$id" --config "$CFG"
}
pseudo_corrida() { # pseudo_corrida <id> <database>: uses modelo-metrico (meters); else the raw model with the scale factor of metricas.json
  local id="$1" db="$2" run="$CORR/$1" esc=() f
  necesita "$db" || return $?
  if [ -d "$run/modelo-metrico" ]; then
    :
  elif [ -d "$run/modelo" ]; then
    f="$("$PYB" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["escala"]["factor"])' "$run/metricas.json" 2>/dev/null || true)"
    [ -n "$f" ] && esc=(--escala "$f")
  else
    sin_datos "'$id' no tiene modelo"; return 77
  fi
  py_mapa pseudo evaluar --modelo "$([ -d "$run/modelo-metrico" ] && echo "$run/modelo-metrico" || echo "$run/modelo")" --db "$db" \
    --catalogo "$CAT" --salida "$run" --fotos "$FOTOS" --config "$CFG" ${esc[@]+"${esc[@]}"}
}
# etapa_mapeo <id> <global|incremental> <database> <fatal|seguir|opcional>: mapper + metric + pseudo-queries as three steps
etapa_mapeo() {
  local id="$1" tipo="$2" db="$3" modo="${4:-seguir}"
  paso "$id-$tipo" "$modo" mapeo "$id" "$tipo" "$db"
  case " $AVISOS " in *" $id-$tipo "*) return 0;; esac   # skipped on purpose (time budget): nothing to measure
  paso "$id-$tipo-metrica" seguir metrica_corrida "$id-$tipo" "$TRAB/$id/$tipo"
  paso "$id-$tipo-pseudo" seguir pseudo_corrida "$id-$tipo" "$db"
}

# ---- retrieval and learned extractors (ALIKED, DISK) ----
PARES="$TRAB/pares.txt"
retrieval_pares() {
  local det=()
  [ -s "$DET" ] && det=(--detecciones "$DET")
  ejecutar retrieval py_mapa retrieval pares --catalogo "$CAT" --fotos "$FOTOS" ${det[@]+"${det[@]}"} --salida "$PARES" --config "$CFG" || return $?
  [ -s "$PARES" ] || { falla "retrieval no escribio pares"; return 1; }
  echo "Pares candidatos: $(wc -l < "$PARES" | tr -d ' ')"
}
aprendido_rasgos() { # aprendido_rasgos <aliked|disk>: extraction
  local x="$1" d="$TRAB/$1"
  necesita "$PARES" || return $?
  mkdir -p "$d"
  ejecutar "$x-extraer" py_mapa extraer correr --extractor "$x" --catalogo "$CAT" --fotos "$FOTOS" --salida "$d/features.h5" --config "$CFG" || return $?
  [ -s "$d/features.h5" ] || { falla "$x: no se escribio features.h5"; return 1; }
}
aprendido_emparejar() {
  local x="$1" d="$TRAB/$1"
  necesita "$d/features.h5" "$PARES" || return $?
  ejecutar "$x-emparejar" py_mapa emparejar correr --extractor "$x" --features "$d/features.h5" --pares "$PARES" --salida "$d/matches.h5" --config "$CFG" || return $?
  [ -s "$d/matches.h5" ] || { falla "$x: no se escribio matches.h5"; return 1; }
}
aprendido_base() {
  local x="$1" d="$TRAB/$1" pares
  necesita "$d/features.h5" "$d/matches.h5" || return $?
  rm -f "$d"/database.db*
  ejecutar "$x-base" py_mapa colmap_base importar --run "$x" --features "$d/features.h5" --matches "$d/matches.h5" --catalogo "$CAT" --fotos "$FOTOS" \
    --db "$d/database.db" --config "$CFG" || return $?
  [ -s "$d/database.db" ] || { falla "$x: no se escribio la base de datos"; return 1; }
  pares=$(db_cuenta "$d/database.db" "select count(*) from two_view_geometries where rows > 0")
  echo "Base $x: $pares pares con geometria verificada."
  [ "$pares" != 0 ] || { falla "$x: ningun par verificado en la base"; return 1; }
}
corridas_aprendidas() { # corridas_aprendidas <aliked|disk>: full chain up to the global mapper and its metric
  local x="$1"
  paso "$x-extraer" seguir aprendido_rasgos "$x"
  paso "$x-emparejar" seguir aprendido_emparejar "$x"
  paso "$x-base" seguir aprendido_base "$x"
  etapa_mapeo "$x" global "$TRAB/$x/database.db" seguir
}

# ---- RoMa on the best learned run ----
mejor_aprendida() { # prints the id of the best aliked-*/disk-* run according to elegir's own ranking (needs its metrics)
  local d="$TRAB/aprendidas" c elegida
  rm -rf "$d" "$TRAB/elegir-previo" "$TRAB/ranking.json"; mkdir -p "$d"
  for c in "$CORR"/aliked-* "$CORR"/disk-*; do if [ -d "$c" ]; then ln -s "$c" "$d/$(basename "$c")"; fi; done
  py_mapa elegir correr --corridas "$d" --salida "$TRAB/elegir-previo" --config "$CFG" >/dev/null 2>&1 || return 1
  elegida="$("$PYB" -I -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8")).get("elegida") or "")' "$TRAB/ranking.json" 2>/dev/null)" || return 1
  [ -n "$elegida" ] || return 1
  printf '%s\n' "$elegida"
}
roma_correr() {
  local base id tipo
  if [ "$(cfg roma.habilitado true)" != true ]; then echo "RoMa deshabilitado en la configuracion (roma.habilitado)."; return 0; fi
  base="$(mejor_aprendida)" || { sin_datos "no hay ninguna corrida ALIKED/DISK con metricas para elegir la base de RoMa"; return 77; }
  echo "RoMa sobre la mejor corrida aprendida: $base"
  id="${base%-*}"; tipo="${base##*-}"
  mkdir -p "$TRAB/roma"; rm -f "$TRAB"/roma/database.db*
  ejecutar roma-anadir py_mapa roma anadir --base-run "$id" --catalogo "$CAT" --fotos "$FOTOS" --salida "$TRAB/roma" --config "$CFG" || return $?
  [ -s "$TRAB/roma/database.db" ] || { falla "roma no escribio la base de datos"; return 1; }
  echo "$tipo" > "$TRAB/roma/.tipo"
}
etapa_roma() {
  paso roma opcional roma_correr
  if [ -s "$TRAB/roma/database.db" ] && [ -f "$TRAB/.listo-roma" ]; then
    etapa_mapeo roma "$(cat "$TRAB/roma/.tipo" 2>/dev/null || echo global)" "$TRAB/roma/database.db" opcional
  fi
}

# ---- final: choose, dense ----
elegir_final() {
  py_mapa elegir correr --corridas "$CORR" --salida "$OUT/final" --config "$CFG" || return $?
  [ -d "$OUT/final" ] || { falla "elegir no escribio final/"; return 1; }
}
informe_final() { py_mapa informe correr --salida "$OUT" --config "$CFG" --catalogo "$CAT"; }
# densa_lista <salida>: up to densa.max_imagenes photos of the final model, spread evenly over the groups camera x building
densa_lista() {
  "$PYB" -I - "$OUT/final/camaras.csv" "$CAT" "$1" "$(cfg densa.max_imagenes 600)" <<'PY'
import csv, sys
camaras, cat, salida, tope = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
with open(camaras, encoding="utf-8", newline="") as f:
    en_modelo = {r["imagen"] for r in csv.DictReader(f)}
with open(cat, encoding="utf-8", newline="") as f:
    filas = [r for r in csv.DictReader(f) if r["imagen"] in en_modelo and r.get("clase") not in ("detalle-marcas", "mano")]
def orden(r):
    try: o = float(r.get("orden") or 0)
    except ValueError: o = 0.0
    return (r.get("sesion", ""), o, r["imagen"])
grupos = {}
for r in filas:
    grupos.setdefault((r.get("camara", ""), r.get("edificio", "")), []).append(r)
for g in grupos.values():
    g.sort(key=orden)
cupo = {k: 0 for k in grupos}; resto = min(tope, len(filas))
while resto > 0:   # water-filling: equal share to every group, what small groups cannot use goes to the others
    abiertos = [k for k in grupos if cupo[k] < len(grupos[k])]
    if not abiertos:
        break
    parte = max(1, resto // len(abiertos))
    for k in sorted(abiertos, key=lambda k: len(grupos[k]) - cupo[k]):
        dar = min(parte, len(grupos[k]) - cupo[k], resto)
        cupo[k] += dar; resto -= dar
        if resto == 0:
            break
elegidas = []
for k, g in grupos.items():
    n = cupo[k]
    if n:
        elegidas += [g[int(i * len(g) / n)]["imagen"] for i in range(n)]   # evenly spaced along the group
with open(salida, "w", encoding="utf-8") as f:
    f.write("\n".join(sorted(set(elegidas))) + "\n")
print("densa: %d fotos de %d candidatas en %d grupos camara x edificio" % (len(set(elegidas)), len(filas), len(grupos)))
PY
}
densa_correr() {
  local d="$TRAB/densa" lista="$TRAB/densa-lista.txt" modelo="$OUT/final/modelo-metrico" tam rc=0
  if [ "$(cfg densa.habilitado true)" != true ]; then echo "Densa deshabilitada en la configuracion (densa.habilitado)."; return 0; fi
  [ -s "$modelo/images.bin" ] || { sin_datos "no hay modelo final en final/modelo-metrico (elegir no corrio o no hay corrida valida)"; return 77; }
  tam="$(cfg densa.max_size 2000)"
  densa_lista "$lista" || { falla "no se pudo armar la lista de fotos de la densa"; return 1; }
  rm -rf "$d"; mkdir -p "$d"
  ejecutar densa-undistort colmap image_undistorter --image_path "$FOTOS" --input_path "$modelo" --output_path "$d" --output_type COLMAP \
    --max_image_size "$tam" --image_list_path "$lista" || rc=$?
  if [ "$rc" = 99 ]; then return 99; fi
  if [ "$rc" != 0 ]; then falla "image_undistorter fallo (codigo $rc)"; return 1; fi
  ejecutar densa-patchmatch colmap patch_match_stereo --workspace_path "$d" --workspace_format COLMAP \
    --PatchMatchStereo.max_image_size "$tam" --PatchMatchStereo.geom_consistency true || rc=$?
  if [ "$rc" = 99 ]; then return 99; fi
  if [ "$rc" != 0 ]; then falla "patch_match_stereo fallo (codigo $rc)"; return 1; fi
  ejecutar densa-fusion colmap stereo_fusion --workspace_path "$d" --workspace_format COLMAP --input_type geometric --output_path "$OUT/final/fused-reducida.ply" || rc=$?
  if [ "$rc" = 99 ]; then return 99; fi
  if [ "$rc" != 0 ]; then falla "stereo_fusion fallo (codigo $rc)"; return 1; fi
  [ -s "$OUT/final/fused-reducida.ply" ] || { falla "stereo_fusion no escribio fused-reducida.ply"; return 1; }
  echo "Nube densa: $OUT/final/fused-reducida.ply ($(du -sm "$OUT/final/fused-reducida.ply" | cut -f1) MB)"
}

# =================================== main flow ===================================
log "Mapa del campus AncoRA (script rev $REV). Fotos: $FOTOS  Salida: $OUT  COLMAP: $COLMAP_BIN  $([ "$ENSAYO" = 1 ] && echo '[MODO ENSAYO]')"
rm -f "$TRAB/.listo-preflight" "$TRAB/.listo-entorno-prueba"   # checks (GPU, disk, same catalogue, environment) always run, also when resuming
paso preflight fatal preflight
if [ "$ENSAYO" = 1 ]; then CAT="$(cat "$TRAB/.catalogo-ruta")"; FOTOS="$(cat "$TRAB/.fotos-ruta")"; fi   # the step ran in a subshell
VRAM_MIN_MB="$(vram_min)"
if [ "$USA_ENTORNO" = 1 ]; then
  { colmap_ok && [ -x "$PY" ]; } || rm -f "$TRAB/.listo-entorno"   # marker without a working environment: redo
  [ "$(cat "$ENTORNO/.firma" 2>/dev/null || true)" = "$(firma_entorno)" ] || rm -f "$TRAB/.listo-entorno"
  paso entorno fatal entorno
fi
pyb
paso entorno-prueba fatal verificar_entorno
pyb; armar_config || true
VRAM_MIN_MB="$(vram_min)"
escribir_versiones   # now with the real versions
if [ "$GPU" = 1 ] && [ -s "$TRAB/.gpu-index" ]; then   # use the card the preflight checked (the one with most free memory)
  export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES="$(cat "$TRAB/.gpu-index")"
  log "GPU elegida: indice $CUDA_VISIBLE_DEVICES"
fi
if [ "$ENSAYO" = 1 ]; then log "MODO ENSAYO: $(n_catalogo) fotos, sin GPU; los resultados no valen para nada mas que para probar el flujo."; fi

paso catalogo fatal catalogo_validar
if habilitada marcas; then paso marcas seguir marcas_detectar; fi

# SIFT first: the exhaustive matching and the global mapper (A)
if habilitada sift; then
  paso sift-extraer fatal sift_extraer
  paso sift-emparejar seguir sift_emparejar
  if habilitada sift-global; then etapa_mapeo sift global "$SIFT/database.db" seguir; fi
fi
paso zip-parcial-A seguir zip_parcial A

# Retrieval + ALIKED (B), then DISK (C)
if habilitada retrieval; then paso retrieval seguir retrieval_pares; fi
if habilitada aliked; then corridas_aprendidas aliked; fi
paso zip-parcial-B seguir zip_parcial B
if habilitada disk; then corridas_aprendidas disk; fi
paso zip-parcial-C seguir zip_parcial C

# Incremental mappers (slower; optional under a time budget), then RoMa
if habilitada incremental; then
  for x in sift aliked disk; do
    if [ "$x" = sift ]; then db="$SIFT/database.db"; else db="$TRAB/$x/database.db"; fi
    [ -s "$db" ] || continue
    etapa_mapeo "$x" incremental "$db" opcional
  done
fi
if habilitada roma; then etapa_roma; fi

# Choose, report, dense
if habilitada elegir; then paso elegir seguir elegir_final; fi
if habilitada informe; then paso informe seguir informe_final; fi
if habilitada densa; then paso densa opcional densa_correr; fi
gpu_estado "fin"
exit 0
