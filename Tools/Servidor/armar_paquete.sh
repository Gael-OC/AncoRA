#!/usr/bin/env bash
# Builds the zip we upload to Drive for the professor. Same format every time:
#   <nombre>.zip
#     <nombre>/LEEME.txt, correr.sh, informe.py, entorno-linux-64.lock
#     <nombre>/fotos/<subcarpeta>/*.jpg     (one subfolder per camera/flight; names in plain ASCII)
# On the server: unzip <nombre>.zip && cd <nombre> && bash correr.sh
# Uso: Tools/Servidor/armar_paquete.sh <carpeta_fotos> <nombre> [carpeta_destino]
#   <carpeta_fotos>: photos directly inside, or in subfolders (each subfolder = one camera).
#   <nombre>: e.g. ancora-teologia-2026-10-28 (letters, digits, . _ - only).
set -euo pipefail

[ $# -ge 2 ] || { echo "Uso: $0 <carpeta_fotos> <nombre> [carpeta_destino]" >&2; exit 2; }
ORIGEN="$(cd "$1" && pwd)"; NOMBRE="$2"; DEST="$(cd "${3:-.}" && pwd)"
[[ "$NOMBRE" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "ERROR: el nombre solo puede tener letras, numeros, . _ -" >&2; exit 2; }
PRUEBA="$(cd "$(dirname "$0")/prueba-servidor" && pwd)"
ZIP="$DEST/$NOMBRE.zip"
[ ! -e "$ZIP" ] || { echo "ERROR: ya existe $ZIP" >&2; exit 2; }

ascii() { # folder name -> plain ASCII (accents removed, anything else -> '-')
  python3 -c 'import sys,unicodedata as u; print(u.normalize("NFKD",sys.argv[1]).encode("ascii","ignore").decode(),end="")' "$1" | tr -c 'A-Za-z0-9._-' '-' | tr -s '-' | sed 's/^-//; s/-$//'
}
es_foto() { case "$(printf %s "$1" | tr 'A-Z' 'a-z')" in *.jpg|*.jpeg|*.png|*.tif|*.tiff) return 0;; esac; return 1; }

# Staging with symlinks (zip follows them and stores the real files), so the photos are not copied.
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
P="$TMP/$NOMBRE"; mkdir -p "$P/fotos"
cp "$PRUEBA/LEEME.txt" "$PRUEBA/correr.sh" "$PRUEBA/informe.py" "$PRUEBA/entorno-linux-64.lock" "$P/"
chmod +x "$P/correr.sh"

n=0; sueltas=0
for f in "$ORIGEN"/*; do
  [ -e "$f" ] || continue
  if [ -d "$f" ]; then
    sub="$(ascii "$(basename "$f")")"; [ -n "$sub" ] || sub="carpeta"
    [ ! -e "$P/fotos/$sub" ] || { echo "ERROR: dos subcarpetas quedan con el mismo nombre: $sub" >&2; exit 1; }
    mkdir "$P/fotos/$sub"
    for g in "$f"/*; do es_foto "$g" && [ -s "$g" ] && { ln -s "$g" "$P/fotos/$sub/$(basename "$g")"; n=$((n+1)); }; done
    echo "  fotos/$sub: $(ls "$P/fotos/$sub" | wc -l | tr -d ' ') fotos  (de \"$(basename "$f")\")"
  elif es_foto "$f" && [ -s "$f" ]; then
    ln -s "$f" "$P/fotos/$(basename "$f")"; n=$((n+1)); sueltas=$((sueltas+1))
  fi
done
[ "$sueltas" = 0 ] || echo "  fotos/: $sueltas fotos sueltas"
[ "$n" -ge 3 ] || { echo "ERROR: solo $n fotos en $ORIGEN" >&2; exit 1; }
if ls "$P/fotos" "$P"/fotos/*/ 2>/dev/null | LC_ALL=C grep -q '[^ -~]'; then
  echo "ERROR: hay nombres de fotos con caracteres no ASCII; renombrelos antes." >&2; exit 1
fi

(cd "$TMP" && zip -r -0 -q "$ZIP" "$NOMBRE")   # -0: JPGs do not compress; store them as is
echo "Paquete: $ZIP  ($n fotos, $(du -h "$ZIP" | cut -f1))"
echo "SHA-256: $(shasum -a 256 "$ZIP" | cut -d' ' -f1)"
