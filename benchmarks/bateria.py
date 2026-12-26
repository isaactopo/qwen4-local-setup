#!/usr/bin/env python3
"""Batería canónica de Qwen4 en Splash. Siempre lo mismo, en este orden, con la caché vacía al empezar
(eso lo garantiza pasar.sh, que arranca el servidor con un directorio temporal).

Uso:
  python3 bateria.py --puerto 8094 --modelo prueba --version-label 1.8.2 --ctx 65536 --esfuerzo xhigh --salida out.json
  python3 bateria.py ... --rapido     # solo lectura corta, 3 generaciones y visión (para probar que arranca)

Partes: lectura en frío (3.400 y 40.000 tokens objetivo), 60 respuestas cortas sin tope de 120 (tope 600),
banco de 12 tareas sin truncar (BENCH_STEP_CAP, por defecto 16384), sesión de agente de 25 turnos,
visión con una imagen generada y muestreo de memoria/GPU/swap durante toda la batería.
El servidor se presupone ya arrancado; esta batería no lo para ni lo arranca."""
import argparse, base64, glob, json, os, re, statistics, struct, subprocess, sys, threading, time, urllib.request, zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import corpus as corpus_mod

a = argparse.ArgumentParser()
a.add_argument("--puerto", type=int, default=8094); a.add_argument("--modelo", default="prueba")
a.add_argument("--version-label", default="?"); a.add_argument("--ctx", type=int, default=98304)
a.add_argument("--esfuerzo", default="high"); a.add_argument("--salida", required=True)
a.add_argument("--rapido", action="store_true"); a.add_argument("--lecturas", default="3400,40000"); a.add_argument("--sin-banco", action="store_true"); a.add_argument("--sin-agente", action="store_true")
a = a.parse_args(); P = a.puerto


def sh(cmd, timeout=60, cwd=None, env=None):
    try:
        p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired: return -9, "TIEMPO AGOTADO"


def mem():
    gpu = re.search(r'"In use system memory"=(\d+)', sh("ioreg -r -d 1 -w 0 -c IOAccelerator")[1])
    sw = re.search(r"used = ([\d.]+)M", sh("sysctl -n vm.swapusage")[1])
    lib = re.search(r"(\d+)%", sh("memory_pressure")[1].strip().splitlines()[-1])
    return {"gpu_gb": round(int(gpu.group(1)) / 2**30, 2) if gpu else None, "libre_pct": int(lib.group(1)) if lib else None, "swap_gb": round(float(sw.group(1)) / 1024, 2) if sw else None}


class Muestreador(threading.Thread):
    def __init__(self): super().__init__(daemon=True); self.gpu = 0; self.swap = 0; self.libre = 100; self.parar = False; self.muestras = []
    def run(self):
        while not self.parar:
            m = mem(); self.muestras.append(dict(m, t=time.time()))
            if m["gpu_gb"] is not None: self.gpu = max(self.gpu, m["gpu_gb"])
            if m["swap_gb"] is not None: self.swap = max(self.swap, m["swap_gb"])
            if m["libre_pct"] is not None: self.libre = min(self.libre, m["libre_pct"])
            time.sleep(2)


def pedir(mensajes, max_tokens=256):
    cuerpo = {"model": a.modelo, "stream": True, "stream_options": {"include_usage": True}, "max_tokens": max_tokens, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "messages": mensajes}
    req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % P, data=json.dumps(cuerpo).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time(); primero = None; tim = {}; uso = {}; texto = ""; fin_razon = None
    with urllib.request.urlopen(req, timeout=3600) as r:
        for l in r:
            l = l.decode("utf-8", "replace").strip()
            if not l.startswith("data:") or l[5:].strip() == "[DONE]": continue
            d = json.loads(l[5:])
            if d.get("timings"): tim = d["timings"]
            if d.get("usage"): uso = d["usage"]
            for ch in d.get("choices") or []:
                if ch.get("finish_reason"): fin_razon = ch["finish_reason"]
                de = ch.get("delta") or {}; rz = de.get("reasoning_content") or de.get("reasoning") or ""
                if primero is None and (de.get("content") or rz): primero = time.time()
                texto += de.get("content") or ""
    fin = time.time()
    return {"prompt": tim.get("prompt_n") or uso.get("prompt_tokens"), "en_cache": tim.get("cache_n"), "ttft_s": round((primero or fin) - t0, 2), "total_s": round(fin - t0, 2),
            "lectura_tok_s": round(tim["prompt_per_second"], 1) if tim.get("prompt_per_second") else None,
            "gen_tok_s": round(tim["predicted_per_second"], 1) if tim.get("predicted_per_second") else None,
            "generados": tim.get("predicted_n") or uso.get("completion_tokens"),
            "razona_tokens": uso.get("completion_tokens_details", {}).get("reasoning_tokens"), "fin": fin_razon, "texto": texto[-240:]}


def png_dos_colores(lado=256):
    def trozo(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    fila = b"\x00" + b"\xff\x00\x00" * (lado // 2) + b"\x00\x00\xff" * (lado // 2)
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(fila * lado)) + trozo(b"IEND", b"")


RES = {"suite": "qwen4-bateria-1", "fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "splash_version": a.version_label, "ctx": a.ctx, "esfuerzo": a.esfuerzo, "puerto": P, "extra_serve": os.environ.get("EXTRA_SERVE", ""), "lecturas_objetivo": a.lecturas, "modelo": a.modelo, "memoria_antes": mem()}
def guardar(): json.dump(RES, open(a.salida, "w"), indent=1, ensure_ascii=False)
def fase_mem(nombre, t0):
    s = [m for m in mu.muestras if m["t"] >= t0]
    if not s: return
    RES.setdefault("memoria_fases", {})[nombre] = {"gpu_gb_max": max((m["gpu_gb"] for m in s if m["gpu_gb"] is not None), default=None),
        "libre_min_pct": min((m["libre_pct"] for m in s if m["libre_pct"] is not None), default=None),
        "swap_max_gb": max((m["swap_gb"] for m in s if m["swap_gb"] is not None), default=None), "muestras": len(s)}

with urllib.request.urlopen("http://127.0.0.1:%d/status" % P, timeout=10) as respuesta:
    estado = json.load(respuesta)
presupuesto = estado.get("memory_plan", {}).get("budget", {})
RES["metal_bytes"] = presupuesto.get("configured_memory_limit_bytes")
RES["concurrencia"] = presupuesto.get("concurrent_requests")
RES["inactividad_s"] = estado.get("weights", {}).get("idle_release_seconds")
mu = Muestreador(); mu.start()
txt = corpus_mod.texto()
while len(txt) < 200000: txt += txt  # el corpus puede ser corto; se repite para poder llenar 40.000 tokens
if a.rapido:
    objetivos = [3400]
else:
    objetivos = [int(x) for x in a.lecturas.split(",") if x.strip()]
RES["lectura"] = []
_t = time.time()
for objetivo in objetivos:
    pregunta = [{"role": "user", "content": "[bateria %s]\nLee esta documentación y resume en tres puntos qué cubre.\n\n%s" % (time.time(), txt[:int(objetivo * 3.75)])}]
    try: RES["lectura"].append(dict(pedir(pregunta, 256), objetivo=objetivo))
    except Exception as e: RES["lectura"].append({"objetivo": objetivo, "error": str(e)[:200]})
    guardar(); print("lectura", RES["lectura"][-1].get("ttft_s"), RES["lectura"][-1].get("lectura_tok_s"), flush=True)

fase_mem("lectura", _t); _t = time.time()
gens = []
for i in range(3 if a.rapido else 60):
    try:
        r = pedir([{"role": "user", "content": "Escribe una función en Python que diga si un número es primo. Solo el código. %d" % i}], 600)
        gens.append({"gen": r.get("gen_tok_s"), "tok": r.get("generados"), "raz": r.get("razona_tokens"), "fin": r.get("fin")})
    except Exception as e: gens.append({"error": str(e)[:120]})
_g = [g["gen"] for g in gens if g.get("gen")]; _tok = [g["tok"] for g in gens if g.get("tok")]; _rz = [g["raz"] for g in gens if g.get("raz") is not None]
RES["generacion"] = {"n": len(_g), "tope": 600, "mediana": round(statistics.median(_g), 1) if _g else None, "min": min(_g or [None]), "max": max(_g or [None]),
                     "tokens_mediana": round(statistics.median(_tok), 1) if _tok else None, "tokens_min": min(_tok or [None]), "tokens_max": max(_tok or [None]),
                     "razona_mediana": round(statistics.median(_rz), 1) if _rz else None,
                     "fines": {f: sum(1 for g in gens if g.get("fin") == f) for f in set(g.get("fin") for g in gens if g.get("fin"))}, "detalle": gens}
fase_mem("generacion", _t); _t = time.time()
guardar(); print("generacion", RES["generacion"]["mediana"], flush=True)

if not a.rapido and not a.sin_banco:
    RES["banco"] = {}
    envb = dict(os.environ, BENCH_STEP_CAP="16384", ETIQUETA="bateria-" + a.version_label.replace("/", "-"))
    for nivel, extra in (("facil", []), ("dificil", ["--solo-tareas"])):
        t0 = time.time()
        c, o = sh(["/usr/bin/python3", "-I", AQUI + "/bench.py", "--modelo", a.modelo, "--puerto", str(P), "--contexto", str(a.ctx), "--tokens", "18000", "--tareas", "2", "--nivel", nivel] + extra, timeout=5400, cwd=AQUI, env=envb)
        t = re.findall(r"Tarea (\w+), intento \d de 2…\s+resuelta=(True|False) pasos=(\d+) segundos=([\d.]+)", o)
        fila = {"tareas": [{"tarea": x[0], "resuelta": x[1] == "True", "pasos": int(x[2]), "segundos": float(x[3])} for x in t],
                "resueltas": sum(x[1] == "True" for x in t), "intentos": len(t), "media_s": round(sum(float(x[3]) for x in t) / max(1, len(t)), 1),
                "duracion_s": round(time.time() - t0), "tokens_salida": None}
        # tokens: suma de tokens_generados en el JSON que escribe bench.py
        try:
            cand = sorted(glob.glob(AQUI + "/resultados/*%s*.json" % nivel), key=os.path.getmtime)
            det = json.load(open(cand[-1]))["tareas"]
            fila["tokens_salida"] = sum(x.get("tokens_generados") or 0 for x in det)
            for i, x in enumerate(fila["tareas"]): x["tokens"] = det[i].get("tokens_generados")
        except Exception: pass
        if not t: fila["error"] = o[-600:]
        RES["banco"][nivel] = fila; guardar(); print("banco", nivel, fila["resueltas"], "/", len(t), flush=True)
    fase_mem("banco", _t); _t = time.time()
    RES["banco"]["tokens_salida_total"] = sum((RES["banco"].get(n) or {}).get("tokens_salida") or 0 for n in ("facil", "dificil"))

if not a.rapido and not a.sin_agente:
    c, o = sh(["/usr/bin/python3", "-I", AQUI + "/probar-agente.py", str(P), a.modelo, "bateria-" + a.version_label.replace("/", "-"), "25"], timeout=2400, cwd=AQUI)
    ag = {}
    r = re.search(r"RESUMEN peticiones=(\d+) llamadas_validas=(\d+) invalidas=(\d+) ttft_primera=([\d.]+) ttft_resto: mediana=([\d.]+) p90=([\d.]+) max=([\d.]+) \| leidos_max_resto=(\d+) \| prompt_final=(\d+) \| gen_media=([\d.]+)", o)
    if r:
        g = r.groups(); ag = {"peticiones": int(g[0]), "validas": int(g[1]), "invalidas": int(g[2]), "ttft_primera": float(g[3]), "ttft_mediana": float(g[4]), "ttft_p90": float(g[5]), "ttft_max": float(g[6]), "prompt_final": int(g[8]), "gen_media": float(g[9])}
        try:
            F = json.load(open(re.search(r"guardado en (\S+)", o).group(1)))["filas"]
            ag["total_s"] = round(sum(x["total_s"] for x in F), 1); ag["tokens_generados"] = sum(x.get("generados") or 0 for x in F)
            ag["relecturas"] = sum(1 for x in F[1:] if x["tipo"] != "aparte" and x["ttft_s"] > 10)
        except Exception as e: ag["error_detalle"] = str(e)
    else: ag["error"] = o[-500:]
    RES["agente"] = ag; fase_mem("agente", _t); _t = time.time(); guardar(); print("agente", ag.get("peticiones"), ag.get("total_s"), flush=True)

try:
    img = "data:image/png;base64," + base64.b64encode(png_dos_colores()).decode()
    r = pedir([{"role": "user", "content": [{"type": "text", "text": "¿De qué color es la mitad izquierda de la imagen y de qué color la derecha? Responde en una frase."}, {"type": "image_url", "image_url": {"url": img}}]}], 300)
    t = (r.get("texto") or "").lower()
    RES["vision"] = {"correcta": ("rojo" in t or "roja" in t or "red" in t) and ("azul" in t or "blue" in t), "ttft_s": r.get("ttft_s"), "total_s": r.get("total_s"), "respuesta": t[:160]}
except Exception as e: RES["vision"] = {"error": str(e)[:200]}
fase_mem("vision", _t)
mu.parar = True; time.sleep(3)
RES["memoria_max"] = {"gpu_gb": mu.gpu, "libre_min_pct": mu.libre, "swap_max_gb": mu.swap}; RES["memoria_despues"] = mem()
guardar(); print("guardado en", a.salida, flush=True)
