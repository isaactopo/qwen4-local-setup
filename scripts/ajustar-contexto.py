#!/usr/bin/env python3
"""Ajusta el contexto de Qwen4 en todos los clientes al que tiene de verdad el servidor.

Lee n_ctx de http://127.0.0.1:PUERTO/props y lo escribe, solo si cambia, en:
  - pi              ~/.pi/agent/models.json             (llamacpp/qwen4 -> contextWindow)
  - OpenCode        ~/.config/opencode/opencode.json    (llamacpp/qwen4 -> limit.context)
  - Freehand        ~/.freehand/config.json, models.json y sessions/*/config.json (conexiones al puerto)
  - DeepSeek Harness ~/.dsh/profiles/desktop/cordis.patch.yml (contextWindow = 0,75 x contexto + 73.728)
  - Codex           ~/.codex/codex-router/user-models.json (contextWindow y autoCompact = 0,79 x contexto;
                    Codex lleva tope propio de 131072 aunque el servidor tenga más: sus sesiones de
                    herramientas no necesitan crecer hasta 208K para rendir bien),
                    y publica el catálogo; solo si no hay sesiones de Codex abiertas, porque reinicia el router.

Uso: ajustar-contexto.py [--puerto 8091] [--comprobar] [--sin-codex]
Desde el 10 de diciembre llama.cpp y Splash comparten puerto (8091) y entrada en los clientes (llamacpp/qwen4): el
script detecta solo cuál está en marcha (/props en llama.cpp, /status en Splash). --motor se acepta y se ignora.
La primera vez que cambia un archivo guarda una copia con el sufijo .antes-ajuste-contexto.
"""
import argparse, json, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path

H = Path.home()
a = argparse.ArgumentParser()
a.add_argument("--motor", default="")
a.add_argument("--puerto", type=int, default=8091)
a.add_argument("--comprobar", action="store_true", help="solo dice qué cambiaría")
a.add_argument("--sin-codex", action="store_true")
a = a.parse_args()
# Proveedor y modelo de cada motor en los clientes.
PROV, MOD, NOMBRE_CODEX = "llamacpp", "qwen4", "Qwen4 (local)"
BASE = "http://127.0.0.1:%d/v1" % a.puerto

try:
    try:
        props = json.load(urllib.request.urlopen("http://127.0.0.1:%d/props" % a.puerto, timeout=5))
        N = int(props["default_generation_settings"]["n_ctx"]); a.motor = "llama.cpp"
    except Exception:
        N = int(json.load(urllib.request.urlopen("http://127.0.0.1:%d/status" % a.puerto, timeout=5))["maximum_context_tokens"]); a.motor = "Splash"
except Exception as e:
    sys.exit("El servidor del puerto %d no responde o no da n_ctx (%s). Arráncalo antes." % (a.puerto, e))
print("Contexto del servidor (%s) en el puerto %d: %d tokens%s" % (a.motor, a.puerto, N, " (modo comprobar: no se escribe nada)" if a.comprobar else ""))
cambios, avisos = [], []


def guardar(ruta, texto):
    if a.comprobar:
        return
    copia = Path(str(ruta) + ".antes-ajuste-contexto")
    if not copia.exists():
        shutil.copy2(ruta, copia)
    tmp = Path(str(ruta) + ".nuevo")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ruta)


def json_cambia(ruta, funcion, indent=2):
    ruta = Path(ruta)
    if not ruta.exists():
        return
    d = json.loads(ruta.read_text(encoding="utf-8"))
    hechos = funcion(d)
    if hechos:
        cambios.extend(hechos)
        guardar(ruta, json.dumps(d, indent=indent, ensure_ascii=False) + "\n")


# pi
def pi(d):
    for m in d.get("providers", {}).get(PROV, {}).get("models", []):
        if m.get("id") == MOD and m.get("contextWindow") != N:
            antes = m.get("contextWindow"); m["contextWindow"] = N
            return ["pi: %s -> %d" % (antes, N)]
json_cambia(H / ".pi/agent/models.json", pi)

# OpenCode
def opencode(d):
    m = d.get("providers", {}).get(PROV, {}).get("models", {}).get(MOD)
    if m is not None and m.setdefault("limit", {}).get("context") != N:
        antes = m["limit"].get("context"); m["limit"]["context"] = N
        return ["OpenCode: %s -> %d" % (antes, N)]
json_cambia(H / ".config/opencode/opencode.json", opencode)

# Freehand: conexiones que apuntan a este servidor, la caché de modelos y la copia de cada sesión
def es_este(cfg):
    return str(cfg.get("api_base") or "").rstrip("/") == BASE
def freehand_config(d):
    hechos, activa = [], d.get("active_connection")
    for cid, c in (d.get("connections") or {}).items():
        cfg = c.get("config") or {}
        if es_este(cfg) and cfg.get("context_window") != N:
            hechos.append("Freehand, conexión «%s»: %s -> %d" % (c.get("name"), cfg.get("context_window"), N)); cfg["context_window"] = N
            if cid == activa and d.get("context_window") != N:
                d["context_window"] = N
    return hechos
json_cambia(H / ".freehand/config.json", freehand_config, indent=1)
def freehand_modelos(d):
    m = (d.get("models") or {}).get(MOD)
    if isinstance(m, dict) and m.get("context_window") != N:
        antes = m.get("context_window"); m["context_window"] = N
        return ["Freehand, caché de modelos: %s -> %d" % (antes, N)]
json_cambia(H / ".freehand/models.json", freehand_modelos, indent=1)
sesiones = 0
for cfg in sorted((H / ".freehand/sessions").glob("*/config.json")):
    def sesion(d):
        if es_este(d) and d.get("context_window") != N:
            d["context_window"] = N
            if isinstance(d.get("model_defaults"), dict) and "context_window" in d["model_defaults"]:
                d["model_defaults"]["context_window"] = N
            return ["x"]
    antes = len(cambios); json_cambia(cfg, sesion, indent=1)
    if len(cambios) > antes:
        cambios.pop(); sesiones += 1
if sesiones:
    cambios.append("Freehand: %d sesiones guardadas pasan a %d" % (sesiones, N))

# DeepSeek Harness: su compactación reserva 65.536 + 8.192 tokens, así que se declara un contexto mayor para que
# compacte al 75 % del real.
dsh = H / ".dsh/profiles/desktop/cordis.patch.yml"
if dsh.exists():
    t = dsh.read_text(encoding="utf-8")
    W = int(0.75 * N) + 73728
    bloque = re.search(r"\n      " + PROV + r":\n(.*?)(?=\n      [a-z][\w-]*:\n|\n- id:|\Z)", t, re.S)
    if bloque and re.search(r"contextWindow: (\d+)", bloque.group(1)):
        viejo = int(re.search(r"contextWindow: (\d+)", bloque.group(1)).group(1))
        if viejo != W:
            nuevo = bloque.group(0).replace("contextWindow: %d" % viejo, "contextWindow: %d" % W, 1)
            cambios.append("DeepSeek Harness: contextWindow %d -> %d (compacta a los %d tokens)" % (viejo, W, int(0.75 * N)))
            guardar(dsh, t.replace(bloque.group(0), nuevo, 1))

# Codex
um = H / ".codex/codex-router/user-models.json"
if um.exists() and not a.sin_codex:
    d = json.loads(um.read_text(encoding="utf-8"))
    e = next((m for m in d.get("models", []) if m.get("slug") == PROV + "/" + MOD), None)
    # Tope solo para Codex: el servidor puede declarar 262144, pero una sesión de herramientas que
    # crece hasta ~208K antes de compactar se vuelve lenta y repetitiva paso a paso.
    N_CODEX = min(N, 131072)
    compacta = int(N_CODEX * 0.7935 / 1000) * 1000
    if e and (e.get("contextWindow") != N_CODEX or e.get("autoCompact") != compacta):
        abiertas = subprocess.run(["pgrep", "-f", r"codex( |$)|Codex.app/Contents/MacOS"], capture_output=True, text=True).stdout.split()
        if abiertas:
            avisos.append("Codex: tiene %s y el servidor %d, pero hay %d procesos de Codex abiertos y publicar el cambio reinicia "
                          "codex-router. Ciérralo y ejecuta: python3 ~/models/ajustar-contexto.py" % (e.get("contextWindow"), N, len(abiertas))
                          + ("  ¡OJO! Codex cree que hay MÁS contexto del que hay: sus peticiones largas fallarán." if e.get("contextWindow", 0) > N else ""))
        else:
            cambios.append("Codex: contexto %s -> %d, compacta a los %d" % (e.get("contextWindow"), N_CODEX, compacta))
            e["contextWindow"] = N_CODEX; e["autoCompact"] = compacta
            guardar(um, json.dumps(d, indent=2, ensure_ascii=False) + "\n")
            if not a.comprobar:
                # codex-router pide a OpenAI la lista de modelos con el Codex que encuentra, y OpenAI la filtra por
                # versión: se le indica el de la app de ChatGPT, que se actualiza sola, para no perder los modelos nuevos.
                app = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
                entorno = dict(os.environ, CODEX_BIN=app) if os.path.exists(app) else None
                r = subprocess.run(["./bin/model-router", "codex", "providers", "generic", "edit", PROV, "--name", NOMBRE_CODEX],
                                   cwd=H / ".local/share/codex-router", capture_output=True, text=True, timeout=300, env=entorno)
                cambios.append("Codex: catálogo publicado (%s). Cierra y abre Codex para verlo." % ("bien" if r.returncode == 0 else "FALLO: " + (r.stderr or r.stdout)[-200:]))

for c in cambios:
    print("  " + c)
for v in avisos:
    print("  AVISO " + v)
if not cambios and not avisos:
    print("  Todo estaba ya en %d." % N)
if cambios and not a.comprobar:
    print("Las sesiones ya abiertas de pi, OpenCode y Freehand siguen con el valor anterior: abre una nueva.")
