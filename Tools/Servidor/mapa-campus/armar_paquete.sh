#!/usr/bin/env bash
# Builds the zip we upload to Drive for the professor (campus map package).
#   <nombre>.zip
#     <nombre>/LEEME.txt correr.sh entorno-linux-64.lock pesos.lock requisitos-pip.txt
#     <nombre>/config/ control/ codigo/        (copied from this folder; no tests, no __pycache__)
#     <nombre>/catalogo.csv                    (from the staging folder; column "origen" reduced to the file name)
#     <nombre>/fotos/<camara>/*.jpg            (flat; symlinks followed, stored with zip -0)
# On the server: unzip <nombre>.zip && cd <nombre> && bash correr.sh
#
# Uso: Tools/Servidor/mapa-campus/armar_paquete.sh [--seco] [--nombre N] <paquete_staging> [carpeta_destino]
#   <paquete_staging>: folder made by "python codigo/mapa.py catalogo construir --salida <carpeta>"
#                      (it has catalogo.csv and fotos/<camara>/ with symlinks).
#   --seco: only assemble the folder <carpeta_destino>/<nombre>/ (photos stay symlinks), no zip.
#   --nombre N: default ancora-mapa-campus-AAAA-MM-DD.
#   Env: ANCORA_TOPE_GB (default 20) = largest zip we accept; PYTHON (default python3).
set -euo pipefail

SECO=0; NOMBRE="ancora-mapa-campus-$(date +%Y-%m-%d)"
while [ $# -gt 0 ]; do
  case "$1" in
    --seco) SECO=1; shift;;
    --nombre) [ $# -ge 2 ] || { echo "ERROR: --nombre necesita un valor" >&2; exit 2; }; NOMBRE="$2"; shift 2;;
    -h|--help) sed -n '2,15p' "$0"; exit 0;;
    --*) echo "ERROR: opcion desconocida: $1" >&2; exit 2;;
    *) break;;
  esac
done
[ $# -ge 1 ] || { echo "Uso: $0 [--seco] [--nombre N] <paquete_staging> [carpeta_destino]" >&2; exit 2; }
STAGING="$(cd "$1" && pwd)"; DEST="$(cd "${2:-.}" && pwd)"
[[ "$NOMBRE" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "ERROR: el nombre solo puede tener letras, numeros, . _ -" >&2; exit 2; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
TOPE_GB="${ANCORA_TOPE_GB:-20}"
ZIP="$DEST/$NOMBRE.zip"
SALIDA_SECA="$DEST/$NOMBRE"

# 1) Everything the other modules provide must exist: never build an incomplete package.
faltan=()
for f in LEEME.txt correr.sh entorno-linux-64.lock pesos.lock requisitos-pip.txt \
         config/campus.json control/marcas.json codigo/mapa.py codigo/ancora_mapa; do
  [ -e "$AQUI/$f" ] || faltan+=("$f")
done
ls "$AQUI"/codigo/ancora_mapa/*.py >/dev/null 2>&1 || faltan+=("codigo/ancora_mapa/*.py")
[ -e "$STAGING/catalogo.csv" ] || faltan+=("(staging) catalogo.csv")
[ -d "$STAGING/fotos" ] || faltan+=("(staging) fotos/")
if [ ${#faltan[@]} -gt 0 ]; then
  echo "ERROR: faltan archivos para armar el paquete (no se arma uno incompleto):" >&2
  printf '  - %s\n' "${faltan[@]}" >&2
  exit 1
fi
if [ -e "$ZIP" ] && [ "$SECO" = 0 ]; then echo "ERROR: ya existe $ZIP" >&2; exit 2; fi
if [ -e "$SALIDA_SECA" ] && [ "$SECO" = 1 ]; then echo "ERROR: ya existe $SALIDA_SECA" >&2; exit 2; fi

# 2) Assemble the folder (staging area with symlinks for photos; they are not copied).
if [ "$SECO" = 1 ]; then
  P="$SALIDA_SECA"; mkdir -p "$P"; LISTO=0
  trap '[ "$LISTO" = 1 ] || rm -rf "$SALIDA_SECA"' EXIT   # do not leave a half-built folder behind
else
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  P="$TMP/$NOMBRE"; mkdir -p "$P"
fi
for f in LEEME.txt correr.sh entorno-linux-64.lock pesos.lock requisitos-pip.txt; do cp "$AQUI/$f" "$P/"; done
chmod +x "$P/correr.sh"
cp -R "$AQUI/config" "$AQUI/control" "$P/"
# code: no tests, caches or macOS junk
mkdir -p "$P/codigo"
(cd "$AQUI/codigo" && find . \( -name tests -o -name __pycache__ -o -name .pytest_cache \) -prune -o \
    -type f ! -name '*.pyc' ! -name '.DS_Store' -print0) |
  while IFS= read -r -d '' rel; do
    mkdir -p "$P/codigo/$(dirname "$rel")"; cp "$AQUI/codigo/$rel" "$P/codigo/$rel"
  done
find "$P" -name '.DS_Store' -delete
cp -RP "$STAGING/fotos" "$P/fotos"
find "$P/fotos" -name '.DS_Store' -delete

# catalogo.csv: replace the absolute "origen" path by the original file name only
"$PYTHON" - "$STAGING/catalogo.csv" "$P/catalogo.csv" <<'PY'
import csv, os, sys
with open(sys.argv[1], encoding="utf-8", newline="") as f:
    r = csv.DictReader(f); campos = r.fieldnames; filas = list(r)
for fila in filas:
    fila["origen"] = os.path.basename(fila["origen"])
with open(sys.argv[2], "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=campos, lineterminator="\n"); w.writeheader(); w.writerows(filas)
PY

# 3) Consistency: catalogue vs photos (needs Pillow; skipped with a notice if missing)
if PYTHONPATH="$P/codigo" "$PYTHON" -c 'import PIL' 2>/dev/null; then
  PYTHONPATH="$P/codigo" "$PYTHON" -c 'import sys; from ancora_mapa import catalogo; sys.exit(catalogo.main(sys.argv[1:]))' \
    validar --catalogo "$P/catalogo.csv" --fotos "$P/fotos" || { echo "ERROR: el catalogo no coincide con las fotos." >&2; exit 1; }
else
  echo "AVISO: $PYTHON no tiene Pillow; no se valido el catalogo (use PYTHON=<python con Pillow>)." >&2
fi

# 4) No absolute paths of this Mac anywhere in the package (text files; photos are binary)
rutas_malas=$(grep -rIlE '/Users/|/private/tmp|/private/var|/var/folders|/Volumes/' "$P" --exclude-dir=fotos 2>/dev/null || true)
if [ -n "$rutas_malas" ]; then
  echo "ERROR: hay rutas absolutas del Mac dentro del paquete en:" >&2
  echo "$rutas_malas" | sed 's/^/  - /' >&2
  exit 1
fi

n="$(find "$P/fotos" -type l -o -type f | wc -l | tr -d ' ')"
bytes="$(find -L "$P/fotos" -type f -print0 | xargs -0 wc -c | awk '$2 != "total" {s+=$1} END {printf "%.0f", s}')"
gb="$(awk -v b="$bytes" 'BEGIN {printf "%.1f", b/1e9}')"
echo "Paquete armado: $n fotos, $gb GB de fotos"

if [ "$SECO" = 1 ]; then
  LISTO=1
  echo "Modo --seco: carpeta lista en $P (sin zip)."
  exit 0
fi

# 5) Size cap, zip, checks
if awk -v b="$bytes" -v t="$TOPE_GB" 'BEGIN {exit !(b/1e9 > t)}'; then
  echo "ERROR: las fotos suman $gb GB y el tope del zip es $TOPE_GB GB (ANCORA_TOPE_GB). No se crea el zip." >&2
  exit 1
fi
(cd "$TMP" && zip -r -0 -q "$ZIP" "$NOMBRE" -x '*.DS_Store')   # -0: JPGs do not compress; zip follows symlinks
esperados="$(find -L "$P" -type f | wc -l | tr -d ' ')"
en_zip="$(unzip -Z1 "$ZIP" | grep -vc '/$' || true)"
[ "$esperados" = "$en_zip" ] || { echo "ERROR: el zip tiene $en_zip archivos y se esperaban $esperados" >&2; exit 1; }
tam="$(wc -c < "$ZIP" | tr -d ' ')"
echo "Paquete: $ZIP  ($(du -h "$ZIP" | cut -f1), $en_zip archivos)"
awk -v b="$tam" -v t="$TOPE_GB" 'BEGIN {if (b/1e9 > t) print "AVISO: el zip pasa de " t " GB"}'
echo "SHA-256: $(shasum -a 256 "$ZIP" | cut -d' ' -f1)"
