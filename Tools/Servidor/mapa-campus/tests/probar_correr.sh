#!/usr/bin/env bash
# Mechanics test of correr.sh: runs the whole flow in ensayo mode with FAKE Python modules and a FAKE colmap (they only write minimal files).
# Checks: full run -> TODO BIEN + zips A/B/C + final zip; relaunch resumes without repeating anything; a failing "seguir" step still gives the
# final zip and CON PROBLEMAS; a failing fatal step (SIFT extraction) aborts but still gives a zip.
# Uso: bash tests/probar_correr.sh      Env: PY_PRUEBAS=<python con numpy, scipy, h5py, cv2, torch, kornia, PIL>  TMP_PRUEBAS=<carpeta de trabajo>
set -uo pipefail
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
PYP="${PY_PRUEBAS:-/private/tmp/claude-501/-Users-gael-Documents-GitHub-AncoRA/b59f7575-27d5-4b88-81cb-1d5409ebb8fc/scratchpad/venv/bin/python}"
BASE="${TMP_PRUEBAS:-$(mktemp -d)}/mecanica"
rm -rf "$BASE"; mkdir -p "$BASE"
FALLAS=0
ok() { echo "  ok: $1"; }
mal() { echo "  MAL: $1"; FALLAS=$((FALLAS + 1)); }
chequea() { if eval "$2"; then ok "$1"; else mal "$1"; fi; }

# ---- fake package ----
P="$BASE/paquete"; mkdir -p "$P/codigo/ancora_mapa" "$P/fotos/15t" "$BASE/bin"
cp "$AQUI/correr.sh" "$AQUI/pesos.lock" "$AQUI/requisitos-pip.txt" "$AQUI/entorno-linux-64.lock" "$P/"
cp -R "$AQUI/config" "$AQUI/control" "$P/"
cp "$AQUI/codigo/mapa.py" "$P/codigo/"; touch "$P/codigo/ancora_mapa/__init__.py"
printf 'imagen,camara,edificio,clase,sesion,orden,t,lat,lon,alt,ancho,alto,sha256,origen,revisar\n' > "$P/catalogo.csv"
for i in 1 2 3 4; do
  printf 'jpg%s' "$i" > "$P/fotos/15t/TEO__cerca__$i.jpg"
  printf '15t/TEO__cerca__%s.jpg,15t,TEO,cerca,s1,%s,%s,,,,4096,3072,x,o,\n' "$i" "$i" "$i" >> "$P/catalogo.csv"
done
cat > "$P/codigo/ancora_mapa/_stub.py" <<'PY'
"""Fake module body: writes minimal outputs; STUB_FALLA=modulo.comando makes it fail."""
import json, os, sys
def run(mod, argv):
    cmd = argv[0]
    if os.environ.get("STUB_FALLA") == "%s.%s" % (mod, cmd):
        sys.stderr.write("Traceback (simulado): fallo pedido en %s %s\n" % (mod, cmd)); return 1
    a = {}
    for i, v in enumerate(argv[1:]):
        if v.startswith("--") and i + 2 < len(argv) + 0:
            a[v[2:]] = argv[i + 2]
    def w(path, text="{}"):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); open(path, "w").write(text)
    if mod == "marcas": w(a["salida"], json.dumps({"detecciones": []}))
    elif mod == "retrieval": w(a["salida"], "a b\nb c\n")
    elif mod == "extraer": w(a["salida"], "h5")
    elif mod == "emparejar": w(a["salida"], "h5")
    elif mod == "colmap_base":
        import sqlite3
        c = sqlite3.connect(a["db"]); c.execute("create table two_view_geometries(rows int)"); c.execute("insert into two_view_geometries values (5)"); c.commit()
    elif mod == "metrica": w(os.path.join(a["salida"], "metricas.json"), json.dumps({"corrida": a.get("corrida"), "estado": "ok"}))
    elif mod == "pseudo": w(os.path.join(a["salida"], "pseudo.json"), json.dumps({"estado": "ok"}))
    elif mod == "elegir":
        w(os.path.join(os.path.dirname(os.path.abspath(a["salida"])), "ranking.json"), json.dumps({"elegida": "aliked-global"}))
        w(os.path.join(a["salida"], "ranking.json"), json.dumps({"elegida": "aliked-global"}))
    elif mod == "informe": w(os.path.join(a["salida"], "informe.md" if cmd == "correr" else "informe-parcial.md"), "# informe de prueba\n")
    with open(os.path.join(os.environ["STUB_LOG"]), "a") as f: f.write("%s %s\n" % (mod, cmd))
    return 0
PY
for m in catalogo marcas retrieval extraer emparejar colmap_base metrica pseudo roma elegir informe pesos; do
  printf 'import sys\nfrom . import _stub\ndef main(argv):\n    return _stub.run("%s", argv)\n' "$m" > "$P/codigo/ancora_mapa/$m.py"
done
cat > "$BASE/bin/colmap" <<PYEOF
#!$PYP
import os, sqlite3, struct, sys
a = sys.argv[1:]
cmd = a[0] if a else "help"
def opt(n):
    return a[a.index(n) + 1] if n in a else None
if cmd in ("help", "-h", "version"):
    print("COLMAP 4.2.1 (falso, solo pruebas)"); sys.exit(0)
with open(os.environ["STUB_LOG"], "a") as f: f.write("colmap %s\n" % cmd)
if os.environ.get("STUB_FALLA") == "colmap." + cmd:
    print("E20261113 fallo simulado de colmap"); sys.exit(1)
if cmd == "feature_extractor":
    db = opt("--database_path"); n = sum(len(fs) for _, _, fs in os.walk(opt("--image_path")))
    c = sqlite3.connect(db); c.execute("create table keypoints(rows int)"); c.execute("create table two_view_geometries(rows int)")
    for _ in range(n): c.execute("insert into keypoints values (100)")
    c.commit()
elif cmd == "exhaustive_matcher":
    c = sqlite3.connect(opt("--database_path")); c.execute("insert into two_view_geometries values (9)"); c.commit()
elif cmd in ("global_mapper", "mapper"):
    d = os.path.join(opt("--output_path"), "0"); os.makedirs(d)
    open(os.path.join(d, "images.bin"), "wb").write(struct.pack("<Q", 4))
    open(os.path.join(d, "cameras.bin"), "wb").write(b"c"); open(os.path.join(d, "points3D.bin"), "wb").write(b"p")
sys.exit(0)
PYEOF
chmod +x "$BASE/bin/colmap"
# a database and a h5 that must NEVER reach the zips
export STUB_LOG="$BASE/llamadas.txt"

correr() { # correr <salida> [env...]: runs the package script; output to <salida>.consola
  local s="$1"; shift
  ( cd "$P" && env "$@" ANCORA_ENSAYO=1 ANCORA_PY="$PYP" ANCORA_COLMAP="$BASE/bin/colmap" ANCORA_OMITIR_DISCO=1 \
      bash correr.sh "$P/fotos" "$s" > "$s.consola" 2>&1 )
}

echo "== 1. corrida completa"
: > "$STUB_LOG"
correr "$BASE/s1"; rc=$?
chequea "termina con codigo 0" "[ $rc = 0 ]"
chequea "dice TODO BIEN" "grep -q 'RESULTADO FINAL: TODO BIEN' '$BASE/s1.consola'"
chequea "zip final" "ls '$BASE'/s1/resultados-*.zip >/dev/null 2>&1"
for L in A B C; do chequea "zip parcial $L" "ls '$BASE'/s1/parcial-$L-*.zip >/dev/null 2>&1"; done
chequea "corridas sift/aliked/disk global con metricas" "[ -f '$BASE/s1/corridas/sift-global/metricas.json' ] && [ -f '$BASE/s1/corridas/aliked-global/pseudo.json' ] && [ -f '$BASE/s1/corridas/disk-global/metricas.json' ]"
chequea "incremental de los tres" "[ -f '$BASE/s1/corridas/sift-incremental/metricas.json' ] && [ -f '$BASE/s1/corridas/aliked-incremental/metricas.json' ] && [ -f '$BASE/s1/corridas/disk-incremental/metricas.json' ]"
chequea "tiempos.tsv sin pasos con fallo" "! grep -q 'fallo' '$BASE/s1/tiempos.tsv'"
Z="$(ls "$BASE"/s1/resultados-*.zip | head -1)"
LZ0="$(unzip -l "$Z")"
chequea "el zip final no lleva .db ni .h5" "! echo \"\$LZ0\" | grep -Eq '\.(db|h5)\$'"
LZ="$(unzip -l "$Z")"
chequea "el zip final lleva registro.log y tiempos.tsv" "echo \"\$LZ\" | grep -q registro.log && echo \"\$LZ\" | grep -q tiempos.tsv"
ZA="$(ls "$BASE"/s1/parcial-A-*.zip | head -1)"
LA="$(unzip -l "$ZA")"
chequea "el parcial A lleva informe-parcial" "echo \"\$LA\" | grep -q informe-parcial.md"
N1=$(grep -vc "^informe correr" "$STUB_LOG")

echo "== 2. relanzar retoma sin repetir"
correr "$BASE/s1"; rc=$?
N2=$(grep -vc "^informe correr" "$STUB_LOG")
chequea "codigo 0 y TODO BIEN" "[ $rc = 0 ] && grep -q 'RESULTADO FINAL: TODO BIEN' '$BASE/s1.consola'"
chequea "no se llamo a ningun modulo ni a colmap otra vez ($N1 -> $N2 llamadas)" "[ '$N1' = '$N2' ]"
chequea "dice 'ya estaba hecho'" "grep -q 'ya estaba hecho' '$BASE/s1.consola'"

echo "== 3. un paso 'seguir' falla (disk extraer): el zip sale y dice CON PROBLEMAS"
correr "$BASE/s3" STUB_FALLA=extraer.correr; rc=$?
chequea "dice CON PROBLEMAS" "grep -q 'RESULTADO FINAL: CON PROBLEMAS' '$BASE/s3.consola'"
chequea "zip final igual" "ls '$BASE'/s3/resultados-*.zip >/dev/null 2>&1"
chequea "ERRORES.txt menciona el fallo" "grep -q 'aliked-extraer' '$BASE/s3/ERRORES.txt'"
chequea "la corrida SIFT si se hizo" "[ -f '$BASE/s3/corridas/sift-global/metricas.json' ]"
chequea "los pasos dependientes se omiten (no se repiten en vano)" "grep -q 'omitido' '$BASE/s3/registro.log'"
echo "-- se arregla y se relanza: retoma lo que fallo"
correr "$BASE/s3"; rc=$?
chequea "ahora TODO BIEN" "grep -q 'RESULTADO FINAL: TODO BIEN' '$BASE/s3.consola'"

echo "== 4. falla la extraccion SIFT (fatal): aborta pero deja zip"
correr "$BASE/s4" STUB_FALLA=colmap.feature_extractor; rc=$?
chequea "codigo distinto de 0" "[ $rc != 0 ]"
chequea "CON PROBLEMAS y zip" "grep -q 'RESULTADO FINAL: CON PROBLEMAS' '$BASE/s4.consola' && ls '$BASE'/s4/resultados-*.zip >/dev/null 2>&1"
chequea "no siguio a otras etapas" "! grep -q 'aliked-extraer: inicio' '$BASE/s4/registro.log'"

echo "== 5. presupuesto de horas agotado: las etapas opcionales se omiten con aviso"
correr "$BASE/s5" ANCORA_HORAS_MAX=0.00000001; rc=$?
chequea "aviso de presupuesto y sin corridas incremental" "grep -q 'presupuesto' '$BASE/s5/registro.log' && [ ! -f '$BASE/s5/corridas/sift-incremental/metricas.json' ]"
chequea "sigue siendo TODO BIEN (omision pedida)" "grep -q 'RESULTADO FINAL: TODO BIEN' '$BASE/s5.consola'"

echo
if [ "$FALLAS" = 0 ]; then echo "PRUEBA DE MECANICA: TODO BIEN"; exit 0; else echo "PRUEBA DE MECANICA: $FALLAS comprobaciones fallaron (ver $BASE)"; exit 1; fi
