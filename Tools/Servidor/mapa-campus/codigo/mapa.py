#!/usr/bin/env python3
"""Single entry point of the campus-map package.

Usage: python mapa.py <module> <command> [options]
Imports ancora_mapa.<module> (from the folder next to this file) and exits with module.main(argv).
Exit codes: module's own code; 2 = bad usage; 4 = module not found; 5 = module failed to import.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        sys.stderr.write("Uso: python mapa.py <modulo> <comando> [opciones]\n")
        pkg = os.path.join(HERE, "ancora_mapa")
        if os.path.isdir(pkg):
            mods = sorted(f[:-3] for f in os.listdir(pkg) if f.endswith(".py") and not f.startswith("_"))
            sys.stderr.write("Modulos disponibles: " + ", ".join(mods) + "\n")
        return 2 if len(argv) < 2 else 0
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    nombre = argv[1]
    if not nombre.isidentifier():
        sys.stderr.write("ERROR: nombre de modulo invalido: %r\n" % nombre)
        return 2
    try:
        mod = importlib.import_module("ancora_mapa." + nombre)
    except ModuleNotFoundError as e:
        if e.name in ("ancora_mapa." + nombre, "ancora_mapa"):
            sys.stderr.write("ERROR: no existe el modulo ancora_mapa.%s (carpeta %s).\n" % (nombre, HERE))
            return 4
        sys.stderr.write("ERROR: el modulo %s necesita '%s', que no esta instalado en este entorno.\n" % (nombre, e.name))
        return 5
    except Exception as e:  # any other import failure: say which module and why
        sys.stderr.write("ERROR: no se pudo importar ancora_mapa.%s: %s: %s\n" % (nombre, type(e).__name__, e))
        return 5
    if not hasattr(mod, "main"):
        sys.stderr.write("ERROR: ancora_mapa.%s no define main(argv).\n" % nombre)
        return 5
    rc = mod.main(argv[2:])
    return 0 if rc is None else int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
