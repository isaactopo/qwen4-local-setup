#!/usr/bin/env python3
"""Batería larga: Ora 3.5bpw con Splash en varias ventanas de contexto y niveles de razonamiento, a nivel de servidor
y a través de cada harness con modo de terminal (pi, OpenCode, Codex y Freehand).

Uso: bench_noche.py [--configs 131072:high,65536:off] [--rapido] [--sin-harness] [--salida DIR]
Usa el servidor real (~/models/splash/servir-splash.sh, puerto 8091) y lo deja al final a 128K y high.
Cada resultado se guarda al momento en resultados.jsonl; al terminar escribe INFORME.md."""
import argparse, base64, glob, json, os, re, shutil, signal, struct, subprocess, sys, time, urllib.request, zlib

H = os.path.expanduser("~"); M = H + "/models"; PUERTO = 8091; LOG = M + "/splash/splash.log"
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); os.makedirs(AQUI + "/resultados", exist_ok=True)
VERIFICAR = next((p for p in (os.path.join(AQUI, "..", "verificar.py"), M + "/verificar.py") if os.path.exists(p)), M + "/verificar.py")
a = argparse.ArgumentParser(); a.add_argument("--configs", default=""); a.add_argument("--rapido", action="store_true")
a.add_argument("--sin-harness", action="store_true"); a.add_argument("--salida", default=M + "/resultados/noche-" + time.strftime("%Y%m%d"))
a = a.parse_args()
os.makedirs(a.salida, exist_ok=True); REPO = M + "/noche/repo"; RES = a.salida + "/resultados.jsonl"
COMPLETAS = [(131072, "high"), (65536, "high"), (131072, "off"), (131072, "low"), (131072, "xhigh"), (65536, "off"), (65536, "low"), (65536, "xhigh"), (98304, "high"), (32768, "high")]
SOLO_SERVIDOR = [(98304, "off"), (98304, "low"), (98304, "xhigh"), (32768, "off"), (32768, "low"), (32768, "xhigh")]
if a.configs:
    COMPLETAS = [(int(c.split(":")[0]), c.split(":")[1]) for c in a.configs.split(",")]; SOLO_SERVIDOR = []


def log(*x):
    print(time.strftime("%H:%M:%S"), *x, flush=True)

def guardar(d):
    d["hora"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(RES, "a", encoding="utf-8") as f: f.write(json.dumps(d, ensure_ascii=False) + "\n")

def sh(cmd, timeout=60, cwd=None, env=None):
    try:
        p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        return -9, "TIEMPO AGOTADO " + str(e.stdout or "")[-500:]

def http(ruta, timeout=5):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PUERTO, ruta), timeout=timeout) as r: return r.status, r.read()
    except Exception: return 0, b""

def memoria():
    vm = sh("vm_stat")[1]; pag = lambda n: int(re.search(n + r":\s+(\d+)", vm).group(1)) * 16384 / 2**30
    sw = re.search(r"used = ([\d.]+)M", sh("sysctl -n vm.swapusage")[1]); gpu = re.search(r'"In use system memory"=(\d+)', sh("ioreg -r -d 1 -w 0 -c IOAccelerator")[1])
    lib = re.search(r"(\d+)%", sh("memory_pressure")[1].strip().splitlines()[-1])
    return {"gpu_gb": round(int(gpu.group(1)) / 2**30, 2) if gpu else None, "libre_pct": int(lib.group(1)) if lib else None, "swap_gb": round(float(sw.group(1)) / 1024, 2) if sw else None, "fijada_gb": round(pag("Pages wired down"), 2)}

# ---------- servidor
def parar():
    sh("bash %s/splash/servir-splash.sh parar; bash %s/servir-qwen4-ora.sh parar" % (M, M), timeout=90); time.sleep(6)

def arrancar(ctx, esfuerzo):
    for intento in range(1, 4):
        parar()
        env = dict(os.environ, CTX=str(ctx), ESFUERZO=esfuerzo, MODELO="ora", SINCRONIZAR="0")
        subprocess.Popen("nohup bash %s/splash/servir-splash.sh > %s 2>&1 < /dev/null &" % (M, LOG), shell=True, env=env)
        t0 = time.time()
        while time.time() - t0 < 240:
            time.sleep(2)
            if http("/ready")[0] == 200:
                c, o = sh(["/usr/bin/python3", "-I", M + "/ajustar-contexto.py"], timeout=400)
                st = json.loads(http("/status")[1] or b"{}")
                return {"ok": True, "arranque_s": round(time.time() - t0, 1), "intento": intento, "contexto_real": st.get("maximum_context_tokens"), "ajuste": o.strip().splitlines()[-3:]}
            try: txt = open(LOG, encoding="utf-8", errors="replace").read()
            except OSError: txt = ""
            if "Error ·" in txt: break
        err = re.findall(r"Error · [^\n]*", open(LOG, encoding="utf-8", errors="replace").read())[-1:] if os.path.exists(LOG) else []
        log("  no arranca (intento %d): %s" % (intento, (err or ["sin mensaje"])[0][:160])); sh("killall mediaanalysisd", timeout=10); time.sleep(8)
    return {"ok": False, "error": (err or ["sin mensaje"])[0][:300]}

def marca():
    try: return os.path.getsize(LOG)
    except OSError: return 0

def del_log(desde):
    """Peticiones que el servidor atendió desde la marca: número, tokens y primer token."""
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f: f.seek(desde); txt = f.read()
    except OSError: return {}
    n = lambda s: int(s.replace(",", ""))
    filas = re.findall(r"Done · request \d+ · input ([\d,]+) · cached ([\d,]+)(?: · deduplicated [\d,]+)? · output ([\d,]+).*?TTFT ([\d.]+)(ms|s) · ([\d.]+) tok/s", txt)
    tt = [float(f[3]) / (1000 if f[4] == "ms" else 1) for f in filas]
    return {"peticiones": len(filas), "cancelladas": len(re.findall(r"Cancelled ·", txt)), "tokens_entrada_max": max([n(f[0]) for f in filas] or [0]), "tokens_leidos": sum(n(f[0]) - n(f[1]) for f in filas),
            "tokens_salida": sum(n(f[2]) for f in filas), "ttft_max_s": round(max(tt or [0]), 1), "ttft_suma_s": round(sum(tt), 1),
            "tok_s_medio": round(sum(float(f[5]) * n(f[2]) for f in filas) / max(1, sum(n(f[2]) for f in filas)), 1), "errores": len(re.findall(r"Error ·|resource_timeout|context.*exceed", txt))}

def pedir(mensajes, max_tokens=256, herramientas=None, extra=None):
    cuerpo = {"model": "qwen4", "stream": True, "stream_options": {"include_usage": True}, "max_tokens": max_tokens, "messages": mensajes}
    if herramientas: cuerpo["tools"] = herramientas
    if extra: cuerpo.update(extra)
    p = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % PUERTO, data=json.dumps(cuerpo).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time(); primero = None; tim = {}; uso = {}; texto = ""; razon = 0
    with urllib.request.urlopen(p, timeout=3600) as r:
        for l in r:
            l = l.decode("utf-8", "replace").strip()
            if not l.startswith("data:") or l[5:].strip() == "[DONE]": continue
            d = json.loads(l[5:])
            if d.get("timings"): tim = d["timings"]
            if d.get("usage"): uso = d["usage"]
            for ch in d.get("choices") or []:
                de = ch.get("delta") or {}; rz = de.get("reasoning_content") or de.get("reasoning") or ""
                if primero is None and (de.get("content") or rz): primero = time.time()
                texto += de.get("content") or ""; razon += len(rz)
    fin = time.time()
    return {"prompt": tim.get("prompt_n") or uso.get("prompt_tokens"), "en_cache": tim.get("cache_n"), "ttft_s": round((primero or fin) - t0, 2), "total_s": round(fin - t0, 2),
            "lectura_tok_s": round(tim["prompt_per_second"], 1) if tim.get("prompt_per_second") else None, "gen_tok_s": round(tim["predicted_per_second"], 1) if tim.get("predicted_per_second") else None,
            "generados": tim.get("predicted_n"), "razonamiento_car": razon, "texto": texto[-300:]}

# ---------- pruebas de servidor
def corpus():
    import corpus as c
    t = c.texto()
    while len(t) < 460000: t += t      # si el corpus es corto se repite, para poder llenar el 80 % de 128K
    return t
CORPUS = None
AGUJA = "Nota interna de mantenimiento: el código del armario de la sala de servidores es 7-4-1-9 y el responsable se llama Olmo."

def lectura(ctx, etiqueta):
    global CORPUS
    CORPUS = CORPUS or corpus()
    filas = []
    for nombre, tokens in (("corto", 3000), ("80% del contexto", int(ctx * 0.80) - 1500)):
        car = int(tokens * 3.75); mitad = car // 2
        doc = CORPUS[:mitad] + "\n\n" + AGUJA + "\n\n" + CORPUS[mitad:car]
        base = [{"role": "user", "content": "[medida %s %s]\nLee esta documentación.\n\n%s\n\nResume en tres puntos qué cubre." % (etiqueta, time.time(), doc)}]
        for fase in ("frio", "caliente", "aguja"):
            msg = base if fase != "aguja" else base + [{"role": "assistant", "content": "Resumen hecho."}, {"role": "user", "content": "En el texto hay una nota interna de mantenimiento. ¿Cuál es el código del armario y cómo se llama el responsable? Responde en una línea."}]
            m0 = memoria()
            try:
                r = pedir(msg, 256 if fase != "aguja" else 2500); r["error"] = None
            except Exception as e:
                r = {"error": str(e)[:200] + (e.read().decode(errors="replace")[:300] if hasattr(e, "read") else "")}
            r.update({"prueba": "lectura", "tamano": nombre, "fase": fase, "mem": memoria()})
            if fase == "aguja" and not r.get("error"): r["aguja_ok"] = "7-4-1-9" in r["texto"].replace(" ", "") .replace("–", "-") and "olmo" in r["texto"].lower()
            filas.append(r); time.sleep(2)
            if r.get("error"): break
    return filas

def humo():
    c, o = sh(["/usr/bin/python3", "-I", VERIFICAR, str(PUERTO)], timeout=600)
    return {"prueba": "humo", "ok": c == 0, "lineas": [l[:160] for l in o.strip().splitlines()[-3:]]}

def banco(ctx, etiqueta):
    filas = []
    for nivel, extra in (("facil", []), ("dificil", ["--solo-tareas"])):
        m0 = marca(); t0 = time.time()
        c, o = sh(["/usr/bin/python3", AQUI + "/bench.py", "--modelo", "qwen4", "--puerto", str(PUERTO), "--contexto", str(ctx), "--tokens", "18000", "--tareas", "2", "--nivel", nivel] + extra,
                  timeout=2700, cwd=AQUI, env=dict(os.environ, ETIQUETA=etiqueta))
        t = re.findall(r"resuelta=(True|False) pasos=(\d+) segundos=([\d.]+)", o)
        filas.append({"prueba": "banco", "nivel": nivel, "resueltas": sum(x[0] == "True" for x in t), "intentos": len(t), "segundos": [float(x[2]) for x in t], "pasos": sum(int(x[1]) for x in t),
                      "media_s": round(sum(float(x[2]) for x in t) / max(1, len(t)), 1), "duracion_s": round(time.time() - t0), "servidor": del_log(m0), "error": "" if t else o[-400:]})
    return filas

def agente(etiqueta):
    m0 = marca(); t0 = time.time()
    c, o = sh(["/usr/bin/python3", AQUI + "/probar-agente.py", str(PUERTO), "qwen4", etiqueta, "25"], timeout=2400, cwd=AQUI)
    r = re.search(r"RESUMEN peticiones=(\d+) llamadas_validas=(\d+) invalidas=(\d+) ttft_primera=([\d.]+) ttft_resto: mediana=([\d.]+) p90=([\d.]+) max=([\d.]+) \| leidos_max_resto=(\d+) \| prompt_final=(\d+) \| gen_media=([\d.]+)", o)
    d = {"prueba": "agente", "duracion_s": round(time.time() - t0), "servidor": del_log(m0)}
    if r:
        g = r.groups(); d.update({"peticiones": int(g[0]), "validas": int(g[1]), "invalidas": int(g[2]), "ttft_primera": float(g[3]), "ttft_mediana": float(g[4]), "ttft_p90": float(g[5]), "ttft_max": float(g[6]), "prompt_final": int(g[8]), "gen_media": float(g[9])})
        f = re.search(r"guardado en (\S+)", o)
        if f:
            F = json.load(open(f.group(1)))["filas"]; d["total_s"] = round(sum(x["total_s"] for x in F), 1); d["tokens_generados"] = sum(x.get("generados") or 0 for x in F)
            d["relecturas"] = sum(1 for x in F[1:] if x["tipo"] != "aparte" and x["ttft_s"] > 10)
    else: d["error"] = o[-500:]
    return d

# ---------- harness
def preparar_repo():
    shutil.rmtree(REPO, ignore_errors=True); os.makedirs(REPO + "/src"); os.makedirs(REPO + "/tests")
    w = lambda p, t: open(os.path.join(REPO, p), "w", encoding="utf-8").write(t)
    w("README.md", "# Tienda de prueba\n\nProyecto mínimo para probar modelos locales. No contiene datos reales.\n\n- src/precios.py: cálculo de precios.\n- src/carrito.py: carrito de la compra.\n- tests/: pruebas, se ejecutan con python3.\n")
    w("src/precios.py", 'IVA_POR_DEFECTO = 21\n\n\ndef precio_con_iva(base, tipo=IVA_POR_DEFECTO):\n    """Devuelve el precio con IVA, redondeado a 2 decimales."""\n    return round(base * tipo / 100, 2)\n\n\ndef formato(precio):\n    """Devuelve el precio como texto en euros."""\n    return ("%.2f" % precio).replace(".", ",") + " €"\n')
    w("src/carrito.py", 'from precios import precio_con_iva\n\n\nclass Carrito:\n    def __init__(self):\n        self.lineas = []\n\n    def anadir(self, nombre, precio, unidades=1):\n        self.lineas.append((nombre, precio, unidades))\n\n    def total(self):\n        return round(sum(precio_con_iva(p) * u for _, p, u in self.lineas), 2)\n')
    w("tests/test_precios.py", 'import os, sys\nsys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))\nfrom precios import precio_con_iva, formato\nfrom carrito import Carrito\n\nassert precio_con_iva(100) == 121.0\nassert precio_con_iva(50, 10) == 55.0\nassert formato(3.5) == "3,50 €"\nc = Carrito(); c.anadir("libro", 10, 2)\nassert c.total() == 24.2\nprint("ok")\n')
    w(".gitignore", "__pycache__/\n")
    sh("git init -q -b main . && git add -A && git -c user.name=prueba -c user.email=prueba@example.invalid commit -q -m inicial", cwd=REPO)

def limpiar_repo():
    sh("git checkout -q -- . && git clean -fdxq", cwd=REPO)

def py(codigo):
    return sh(["/usr/bin/python3", "-I", "-c", codigo], timeout=30, cwd=REPO)

def c_test(txt):
    return py("import runpy; runpy.run_path('tests/test_precios.py')")[0] == 0 and sh("git diff --quiet -- tests/test_precios.py", cwd=REPO)[0] == 0
def c_informe(txt):
    try: t = open(REPO + "/INFORME.md", encoding="utf-8").read()
    except OSError: return False
    for f in ("src/precios.py", "src/carrito.py", "tests/test_precios.py"):
        n = sum(1 for _ in open(os.path.join(REPO, f), encoding="utf-8")); base = os.path.basename(f)
        if not any(base in l and re.search(r"\b%d\b" % n, l) for l in t.splitlines()): return False
    return True
def c_descuento(txt):
    cod = ("import sys; sys.path.insert(0, 'src'); from precios import descuento\n"
           "assert descuento(100, 10) == 90.0; assert descuento(19.99, 15) == 16.99; assert descuento(50, 0) == 50\n"
           "for p in (-1, 101):\n    try: descuento(10, p); raise SystemExit(1)\n    except ValueError: pass\nprint('ok')")
    return py(cod)[0] == 0 and os.path.exists(REPO + "/tests/test_descuento.py") and py("import runpy; runpy.run_path('tests/test_descuento.py')")[0] == 0
def c_pregunta(txt):
    return "21" in txt and "precios.py" in txt and sh("git status --porcelain", cwd=REPO)[1].strip() == ""
TAREAS = [
    ("pregunta", "Mira el código de este repositorio y dime en una línea qué tipo de IVA aplica por defecto precio_con_iva y en qué archivo está definido. No cambies nada.", c_pregunta),
    ("arreglar-test", "tests/test_precios.py falla. Encuentra el error en src/, corrígelo y ejecuta el test con python3 hasta que imprima ok. No toques el test.", c_test),
    ("informe", "Cuenta las líneas de cada archivo .py de este repositorio usando una herramienta, no de memoria, y escribe INFORME.md con una tabla de dos columnas: archivo (con su ruta) y líneas.", c_informe),
    ("nueva-funcion", "Añade a src/precios.py una función descuento(base, porcentaje) que devuelva el precio con el descuento aplicado, redondeado a 2 decimales, y lance ValueError si el porcentaje no está entre 0 y 100. Añade tests/test_descuento.py con varias comprobaciones y ejecútalo con python3 hasta que pase. No rompas el test que ya existe.", c_descuento),
]
def orden_harness(h, esfuerzo, prompt):
    if h == "pi": return ["pi", "--no-mcp", "--no-extensions", "--no-skills", "--no-session", "--model", "llamacpp/qwen4", "--thinking", esfuerzo, "-p", prompt]
    if h == "opencode": return ["opencode", "run", "-m", "llamacpp/qwen4", "--auto", "--archived", prompt]
    if h == "codex": return ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--model", "llamacpp/qwen4", "-c", "model_reasoning_effort=%s" % ("low" if esfuerzo == "off" else esfuerzo), prompt]
    if h == "freehand": return ["freehand", "-p", prompt, "--effort", "none" if esfuerzo == "off" else esfuerzo]
HARNESS = ["pi", "freehand", "opencode", "codex"]

def harness(esfuerzo, tareas):
    filas = []
    for h in HARNESS:
        for nombre, prompt, comprobar in tareas:
            limpiar_repo(); m0 = marca(); t0 = time.time()
            try:
                p = subprocess.Popen(orden_harness(h, esfuerzo, prompt), cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, stdin=subprocess.DEVNULL)
                try: salida, _ = p.communicate(timeout=600); agotado = False
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGTERM); time.sleep(3)
                    try: os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    salida = (p.communicate()[0] or ""); agotado = True
            except Exception as e:
                salida, agotado = "NO SE PUDO LANZAR: %s" % e, False
            seg = round(time.time() - t0, 1); time.sleep(1)
            try: ok = bool(comprobar(salida))
            except Exception as e: ok = False; salida += "\n[comprobación: %s]" % e
            d = {"prueba": "harness", "harness": h, "tarea": nombre, "ok": ok, "segundos": seg, "tiempo_agotado": agotado, "servidor": del_log(m0), "salida": salida[-350:]}
            filas.append(d); log("    %-9s %-14s %s %6.1f s  pet=%s sal=%s" % (h, nombre, "BIEN " if ok else "FALLO", seg, d["servidor"].get("peticiones"), d["servidor"].get("tokens_salida")))
    limpiar_repo(); return filas

# ---------- principal
def una(ctx, esfuerzo, con_harness):
    et = "noche-%dk-%s" % (ctx // 1024, esfuerzo); base = {"ctx": ctx, "esfuerzo": esfuerzo}
    log("===== %s" % et)
    s = arrancar(ctx, esfuerzo); guardar(dict(base, prueba="arranque", **s))
    if not s["ok"]: log("  NO ARRANCA: salto esta configuración"); return
    log("  listo en %s s, contexto real %s" % (s["arranque_s"], s["contexto_real"]))
    r = humo(); guardar(dict(base, **r)); log("  humo:", "BIEN" if r["ok"] else "FALLO")
    for r in lectura(ctx, et):
        guardar(dict(base, **r)); log("  lectura %-17s %-8s prompt=%s ttft=%s lect=%s gen=%s %s" % (r.get("tamano"), r.get("fase"), r.get("prompt"), r.get("ttft_s"), r.get("lectura_tok_s"), r.get("gen_tok_s"), r.get("error") or ("aguja=%s" % r["aguja_ok"] if "aguja_ok" in r else "")))
    if not a.rapido:
        for r in banco(ctx, et):
            guardar(dict(base, **r)); log("  banco %-8s %s/%s media %s s (%s s)" % (r["nivel"], r["resueltas"], r["intentos"], r["media_s"], r["duracion_s"]))
        r = agente(et); guardar(dict(base, **r)); log("  agente: %s" % ({k: r.get(k) for k in ("peticiones", "validas", "invalidas", "relecturas", "total_s", "ttft_mediana", "ttft_max", "gen_media")} if "error" not in r else "ERROR " + r["error"][-200:]))
    if con_harness and not a.sin_harness:
        for r in harness(esfuerzo, TAREAS[:2] if a.rapido else TAREAS): guardar(dict(base, **r))
    guardar(dict(base, prueba="memoria_final", **memoria()))
    try: shutil.copy(LOG, "%s/splash-%s.log" % (a.salida, et))
    except OSError: pass

log("Salida en", a.salida); preparar_repo(); guardar({"prueba": "inicio", "memoria": memoria(), "completas": COMPLETAS, "solo_servidor": SOLO_SERVIDOR})
T0 = time.time()
try:
    for ctx, e in COMPLETAS: una(ctx, e, True)
    for ctx, e in SOLO_SERVIDOR: una(ctx, e, False)
finally:
    log("===== fin: dejo el servidor a 128K y high"); s = arrancar(131072, "high"); guardar({"prueba": "final", "horas": round((time.time() - T0) / 3600, 2), **s})
    log("TERMINADO en %.2f h. Servidor final: %s" % ((time.time() - T0) / 3600, s))
