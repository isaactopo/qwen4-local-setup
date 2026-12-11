"""Texto de relleno para los benchmarks: documentación técnica en Markdown.

Por defecto usa la documentación de llama.cpp, si su código está en ~/models/src/llama-* (lo deja
«instalar.sh --con-llama»). Con la variable BENCH_CORPUS se usa cualquier carpeta con archivos .md o .txt.
Hacen falta unos 450.000 caracteres para llenar el 80 % de una ventana de 128K."""
import glob, os, sys


def archivos():
    d = os.environ.get("BENCH_CORPUS")
    if d:
        d = os.path.expanduser(d)
        rutas = sorted(glob.glob(os.path.join(d, "**", "*.md"), recursive=True) + glob.glob(os.path.join(d, "**", "*.txt"), recursive=True))
    else:
        rutas = []
        for base in sorted(glob.glob(os.path.expanduser("~/models/src/llama-*")), reverse=True):
            rutas = [p for p in [os.path.join(base, "README.md"), os.path.join(base, "tools/server/README.md")] if os.path.exists(p)] + sorted(glob.glob(os.path.join(base, "docs", "**", "*.md"), recursive=True))
            if rutas: break
    if not rutas:
        sys.exit("No hay corpus: define BENCH_CORPUS con una carpeta de archivos .md o .txt, o instala el código de llama.cpp con «instalar.sh --con-llama».")
    return rutas


def texto():
    partes = []
    for r in archivos():
        try: partes.append("\n\n# Archivo: %s\n\n%s" % (os.path.basename(r), open(r, encoding="utf-8", errors="replace").read()))
        except OSError: pass
    return "".join(partes)
