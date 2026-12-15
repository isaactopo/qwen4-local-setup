#!/usr/bin/env python3
"""Mide un modelo servido por llama-server: lectura en frío, caché, generación, herramientas y visión.

Uso: bench.py --modelo inkling [--puerto 8091] [--pid PID] [--contexto 65536] [--tokens 18000] [--dry-run]
El prompt largo se construye con documentación técnica (ver corpus.py) para que se parezca a una sesión real.
"""
import argparse, base64, glob, json, os, re, struct, subprocess, sys, time, urllib.request, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tareas, corpus

STEP_CAP = int(os.environ.get("BENCH_STEP_CAP", "16384"))  # tope de tokens por paso; el canónico es 16384 (con 4096, xhigh se trunca)

RAIZ = os.path.dirname(os.path.abspath(__file__))
DOCS = corpus.archivos()


def herramienta(nombre, descripcion, propiedades, obligatorias):
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": propiedades, "required": obligatorias, "additionalProperties": False}}}


S = {"type": "string"}
HERRAMIENTAS = [
    herramienta("read", "Lee un archivo o un directorio del proyecto.", {"path": S, "offset": {"type": "integer"}, "limit": {"type": "integer"}}, ["path"]),
    herramienta("write", "Crea o sobrescribe un archivo.", {"path": S, "content": S}, ["path", "content"]),
    herramienta("edit", "Sustituye un texto exacto por otro en un archivo.", {"path": S, "oldString": S, "newString": S, "replaceAll": {"type": "boolean"}}, ["path", "oldString", "newString"]),
    herramienta("shell", "Ejecuta un comando de shell y devuelve su salida.", {"command": S, "workdir": S, "timeout": {"type": "integer"}}, ["command"]),
    herramienta("grep", "Busca una expresión regular en los archivos del proyecto.", {"pattern": S, "path": S, "include": S}, ["pattern"]),
    herramienta("glob", "Lista los archivos que coinciden con un patrón.", {"pattern": S, "path": S}, ["pattern"]),
    herramienta("websearch", "Busca en la web.", {"query": S}, ["query"]),
    herramienta("webfetch", "Descarga una URL y devuelve su contenido como texto.", {"url": S, "format": {"type": "string", "enum": ["text", "markdown", "html"]}}, ["url"]),
    herramienta("question", "Pregunta algo a la persona y espera su respuesta.", {"question": S, "options": {"type": "array", "items": S}}, ["question"]),
    herramienta("todowrite", "Actualiza la lista de tareas de la sesión.", {"todos": {"type": "array", "items": {"type": "object", "properties": {"content": S, "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]}}, "required": ["content", "status"]}}}, ["todos"]),
    herramienta("subagent", "Lanza un subagente con una tarea.", {"agent": S, "description": S, "prompt": S}, ["agent", "description", "prompt"]),
    herramienta("skill", "Carga las instrucciones de una skill.", {"id": S}, ["id"]),
]


def prompt_largo(tokens):
    objetivo = int(tokens * 3.3)  # caracteres aproximados por token en español con Markdown
    partes, total = [], 0
    for ruta in DOCS:
        try:
            texto = open(ruta, encoding="utf-8").read()
        except OSError:
            continue
        partes.append("\n\n# Archivo: %s\n\n%s" % (ruta, texto))
        total += len(texto)
        if total >= objetivo:
            break
    cuerpo = "".join(partes)[:objetivo] if partes else ("Documento de relleno del proyecto. " * (objetivo // 35))
    return ("Eres un agente de programación que trabaja en un proyecto de software desde la terminal. "
            "Usa las herramientas para leer y cambiar archivos; no inventes su contenido. Responde en español.\n"
            "Documentación del proyecto:" + cuerpo)


def png_dos_colores(lado=256):
    filas = b""
    for _ in range(lado):
        filas += b"\x00" + b"\xff\x00\x00" * (lado // 2) + b"\x00\x00\xff" * (lado // 2)
    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(filas)) + trozo(b"IEND", b""))


def memoria(pid):
    if not pid:
        return None
    try:
        salida = subprocess.run(["footprint", str(pid)], capture_output=True, text=True, timeout=20).stdout
    except Exception as e:
        return {"error": str(e)}
    datos = {}
    for clave in ("phys_footprint", "phys_footprint_peak"):
        m = re.search(r"%s:\s*([\d.]+)\s*(KB|MB|GB)" % clave, salida)
        if m:
            datos[clave + "_gb"] = round(float(m.group(1)) * {"KB": 1 / 1048576, "MB": 1 / 1024, "GB": 1}[m.group(2)], 2)
    return datos


def memoria_sistema(base=None):
    """Memoria fijada (wired) de todo el sistema: incluye los pesos que llama.cpp mapea desde disco para la GPU."""
    try:
        vm = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=20).stdout
        gb = lambda nombre: int(re.search(nombre + r":\s+(\d+)", vm).group(1)) * 16384 / 2 ** 30
        libre = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=30).stdout.strip().splitlines()[-1]
        d = {"fijada_gb": round(gb("Pages wired down"), 2), "comprimida_gb": round(gb("Pages occupied by compressor"), 2),
             "libre_pct": int(re.search(r"(\d+)%", libre).group(1))}
        if base:
            d["modelo_gb"] = round(d["fijada_gb"] - base, 2)
        return d
    except Exception as e:
        return {"error": str(e)}


def pedir(puerto, modelo, mensajes, max_tokens, herramientas=None):
    cuerpo = {"model": modelo, "messages": mensajes, "max_tokens": max_tokens, "stream": False, "cache_prompt": True}
    if herramientas:
        cuerpo["tools"] = herramientas
    cuerpo.update(json.loads(os.environ.get("BENCH_EXTRA") or "{}"))
    cabeceras = {"Content-Type": "application/json"}
    if os.environ.get("BENCH_API_KEY"):
        cabeceras["Authorization"] = "Bearer " + os.environ["BENCH_API_KEY"]
    peticion = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % puerto, data=json.dumps(cuerpo).encode(),
                                      headers=cabeceras)
    inicio = time.time()
    try:
        with urllib.request.urlopen(peticion, timeout=3600) as r:
            datos = json.load(r)
    except Exception as e:
        detalle = e.read().decode(errors="replace")[:500] if hasattr(e, "read") else ""
        return {"error": "%s %s" % (e, detalle), "segundos": round(time.time() - inicio, 1)}
    if not datos.get("choices"):
        return {"error": json.dumps(datos, ensure_ascii=False)[:500], "segundos": round(time.time() - inicio, 1)}
    mensaje = datos["choices"][0]["message"]
    t = datos.get("timings", {})
    u = datos.get("usage") or {}
    if not t and u.get("generation_duration") is not None:
        # oMLX no devuelve "timings": se calculan a partir de "usage".
        en_cache = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        leidos = (u.get("prompt_tokens") or 0) - en_cache
        t = {"prompt_n": leidos, "cache_n": en_cache, "predicted_n": u.get("completion_tokens"),
             "prompt_per_second": leidos / u["prompt_eval_duration"] if u.get("prompt_eval_duration") else None,
             "predicted_per_second": u.get("generation_tokens_per_second")}
    llamadas = [{"nombre": c["function"]["name"], "argumentos": c["function"]["arguments"]} for c in (mensaje.get("tool_calls") or [])]
    return {
        "segundos": round(time.time() - inicio, 1),
        "tokens_leidos": t.get("prompt_n"), "tokens_en_cache": t.get("cache_n"),
        "lectura_tok_s": round(t["prompt_per_second"], 1) if t.get("prompt_per_second") else None,
        "tokens_generados": t.get("predicted_n"),
        "generacion_tok_s": round(t["predicted_per_second"], 1) if t.get("predicted_per_second") else None,
        "uso": datos.get("usage"), "fin": datos["choices"][0].get("finish_reason"),
        "llamadas": llamadas, "texto": (mensaje.get("content") or "")[:600],
        "razonamiento_caracteres": len(mensaje.get("reasoning_content") or ""),
        "_mensaje": mensaje,
    }


def solo_tareas(a, sistema):
    lista = tareas.TAREAS_DIFICILES if a.nivel == "dificil" else tareas.TAREAS
    if a.nivel == "dificil":
        tareas.MAX_PASOS, tareas.MAX_SEGUNDOS = 30, 1500
    etiqueta = os.environ.get("ETIQUETA") or a.modelo
    r = {"modelo": a.modelo, "etiqueta": etiqueta, "nivel": a.nivel, "contexto": a.contexto, "fecha": time.strftime("%Y-%m-%d %H:%M"), "tareas": []}
    os.makedirs(os.path.join(RAIZ, "resultados"), exist_ok=True)
    ruta = os.path.join(RAIZ, "resultados", "%s-%s-%s.json" % (etiqueta, a.nivel, time.strftime("%Y%m%d-%H%M")))

    def guardar():
        json.dump(r, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("Calentando: lectura del prompt largo…", flush=True)
    cal = pedir(a.puerto, a.modelo, [{"role": "system", "content": sistema}, {"role": "user", "content": "Responde solo: listo."}], 64, HERRAMIENTAS)
    cal.pop("_mensaje", None)
    r["calentamiento"] = cal
    for vuelta in range(a.tareas):
        for t in lista:
            print("Tarea %s, intento %d de %d…" % (t["id"], vuelta + 1, a.tareas), flush=True)
            res = tareas.resolver(t, lambda mensajes, herr: pedir(a.puerto, a.modelo, mensajes, STEP_CAP, herr), sistema, HERRAMIENTAS)
            print("   resuelta=%s pasos=%s segundos=%s fin=%s" % (res.get("resuelta"), res["pasos"], res["segundos"], res["fin"]), flush=True)
            r["tareas"].append(res)
            guardar()
    r["memoria_final"] = memoria(a.pid)
    r["sistema_final"] = memoria_sistema(a.fijada_base)
    guardar()
    print("Sistema final:", r["sistema_final"])
    n = len(r["tareas"]) or 1
    por_tarea = " | ".join("%d/%d" % (sum(1 for x in r["tareas"] if x["tarea"] == t["id"] and x.get("resuelta")), a.tareas) for t in lista)
    resumen = os.path.join(RAIZ, "resultados", "resumen-%s.md" % a.nivel)
    if not os.path.exists(resumen):
        open(resumen, "w", encoding="utf-8").write(
            "| Fecha | Modelo | Resueltas | %s | Segundos por tarea | Pasos por tarea | Llamadas no válidas | Memoria pico (GB) |\n|---|---|---|%s---|---|---|---|\n"
            % (" | ".join(t["id"] for t in lista), "---|" * len(lista)))
    open(resumen, "a", encoding="utf-8").write("| %s | %s | %d/%d | %s | %.0f | %.1f | %d | %s |\n" % (
        r["fecha"], etiqueta, sum(1 for x in r["tareas"] if x.get("resuelta")), len(r["tareas"]), por_tarea,
        sum(x["segundos"] for x in r["tareas"]) / n, sum(x["pasos"] for x in r["tareas"]) / n,
        sum(x["llamadas_invalidas"] for x in r["tareas"]), (r["memoria_final"] or {}).get("phys_footprint_peak_gb", "–")))
    print(open(resumen, encoding="utf-8").read().splitlines()[-1])
    print("Detalle:", ruta)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modelo", required=True)
    p.add_argument("--puerto", type=int, default=8091)
    p.add_argument("--pid", type=int, default=0)
    p.add_argument("--contexto", type=int, default=0)
    p.add_argument("--tokens", type=int, default=18000)
    p.add_argument("--tareas", type=int, default=2, help="repeticiones de cada tarea agéntica (0 las omite)")
    p.add_argument("--nivel", choices=["facil", "dificil"], default="facil")
    p.add_argument("--solo-tareas", action="store_true", help="omite las cuatro medidas básicas")
    p.add_argument("--fijada-base", type=float, default=0, help="GB de memoria fijada antes de cargar el modelo")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    sistema = prompt_largo(a.tokens)
    imagen = "data:image/png;base64," + base64.b64encode(png_dos_colores()).decode()
    if a.dry_run:
        print("Prompt de sistema: %d caracteres (objetivo: unos %d tokens)" % (len(sistema), a.tokens))
        print("Herramientas: %d, %d caracteres" % (len(HERRAMIENTAS), len(json.dumps(HERRAMIENTAS))))
        print("Imagen de prueba: %d bytes en base64" % len(imagen))
        print("Memoria de este proceso:", memoria(os.getpid()))
        return

    if a.solo_tareas:
        return solo_tareas(a, sistema)

    r = {"modelo": a.modelo, "contexto": a.contexto, "fecha": time.strftime("%Y-%m-%d %H:%M"), "memoria_tras_cargar": memoria(a.pid)}
    os.makedirs(os.path.join(RAIZ, "resultados"), exist_ok=True)
    ruta = os.path.join(RAIZ, "resultados", "%s-%s.json" % (a.modelo, time.strftime("%Y%m%d-%H%M")))

    def guardar():
        json.dump(r, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    base = [{"role": "system", "content": sistema},
            {"role": "user", "content": "Lee el archivo docs/mapa.md con la herramienta adecuada. No respondas nada más todavía."}]

    print("1/4 Lectura en frío del prompt largo y primera llamada a herramienta…", flush=True)
    frio = pedir(a.puerto, a.modelo, base, 512, HERRAMIENTAS)
    mensaje = frio.pop("_mensaje", None)
    frio["correcto"] = bool(frio.get("llamadas")) and frio["llamadas"][0]["nombre"] == "read" and "mapa" in frio["llamadas"][0]["argumentos"]
    r["frio"] = frio
    r["memoria_tras_frio"] = memoria(a.pid)
    r["sistema_tras_frio"] = memoria_sistema(a.fijada_base)

    print("2/4 Segundo turno con el prompt en caché…", flush=True)
    if mensaje and mensaje.get("tool_calls"):
        turno = base + [{"role": "assistant", "content": mensaje.get("content") or "", "tool_calls": mensaje["tool_calls"]},
                        {"role": "tool", "tool_call_id": mensaje["tool_calls"][0].get("id", "call_1"), "content": "# Mapa\n\n- Inicio: content/home\n- Blog: content/blog\n- Contacto: content/contact\n"},
                        {"role": "user", "content": "Ahora busca la palabra «blog» en la carpeta docs con la herramienta de búsqueda en archivos."}]
    else:
        turno = base + [{"role": "assistant", "content": frio.get("texto") or "De acuerdo."},
                        {"role": "user", "content": "Busca la palabra «blog» en la carpeta docs con la herramienta de búsqueda en archivos."}]
    cache = pedir(a.puerto, a.modelo, turno, 512, HERRAMIENTAS)
    cache.pop("_mensaje", None)
    cache["correcto"] = bool(cache.get("llamadas")) and cache["llamadas"][0]["nombre"] == "grep" and "blog" in cache["llamadas"][0]["argumentos"].lower()
    r["cache"] = cache

    print("3/4 Generación de código…", flush=True)
    gen = pedir(a.puerto, a.modelo, [{"role": "user", "content": "Escribe en PHP una función slugify($texto) que convierta un título en español en un slug para URL, con comentarios breves y tres ejemplos de uso."}], 700)
    gen.pop("_mensaje", None)
    r["generacion"] = gen

    print("4/4 Visión…", flush=True)
    vis = pedir(a.puerto, a.modelo, [{"role": "user", "content": [
        {"type": "text", "text": "¿De qué color es la mitad izquierda de la imagen y de qué color la derecha? Responde en una frase."},
        {"type": "image_url", "image_url": {"url": imagen}}]}], 300)
    vis.pop("_mensaje", None)
    texto = (vis.get("texto") or "").lower()
    vis["correcto"] = "roj" in texto and "azul" in texto and texto.find("roj") < texto.find("azul")
    r["vision"] = vis
    guardar()

    r["tareas"] = []
    for vuelta in range(a.tareas):
        for t in tareas.TAREAS:
            print("Tarea %s, intento %d de %d…" % (t["id"], vuelta + 1, a.tareas), flush=True)
            res = tareas.resolver(t, lambda mensajes, herr: pedir(a.puerto, a.modelo, mensajes, STEP_CAP, herr), sistema, HERRAMIENTAS)
            print("   resuelta=%s pasos=%s segundos=%s fin=%s" % (res.get("resuelta"), res["pasos"], res["segundos"], res["fin"]), flush=True)
            r["tareas"].append(res)
            guardar()
    resueltas = sum(1 for t in r["tareas"] if t.get("resuelta"))
    medio = round(sum(t["segundos"] for t in r["tareas"]) / len(r["tareas"]), 1) if r["tareas"] else None
    r["memoria_final"] = memoria(a.pid)
    r["sistema_final"] = memoria_sistema(a.fijada_base)
    guardar()

    resumen = os.path.join(RAIZ, "resultados", "resumen.md")
    if not os.path.exists(resumen):
        open(resumen, "w", encoding="utf-8").write(
            "| Fecha | Modelo | Contexto | Tokens leídos en frío | Lectura (tok/s) | Espera en frío (s) | Generación (tok/s) | Herramientas | Visión | Tareas resueltas | Segundos por tarea | Memoria pico (GB) |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    v = lambda x: "–" if x is None else str(x)
    pico = (r["memoria_final"] or {}).get("phys_footprint_peak_gb")
    open(resumen, "a", encoding="utf-8").write("| %s | %s | %s | %s | %s | %s | %s | %s/2 | %s | %s/%s | %s | %s |\n" % (
        r["fecha"], os.environ.get("ETIQUETA") or a.modelo, a.contexto, v(frio.get("tokens_leidos")), v(frio.get("lectura_tok_s")), v(frio.get("segundos")),
        v(gen.get("generacion_tok_s")), int(bool(frio.get("correcto"))) + int(bool(cache.get("correcto"))),
        "error" if vis.get("error") else ("sí" if vis["correcto"] else "no"), resueltas, len(r["tareas"]), v(medio), v(pico)))

    for nombre in ("frio", "cache", "generacion", "vision"):
        d = r[nombre]
        print("%-10s %s" % (nombre, json.dumps({k: d.get(k) for k in ("error", "segundos", "tokens_leidos", "lectura_tok_s", "generacion_tok_s", "correcto") if d.get(k) is not None}, ensure_ascii=False)))
    print("Tareas resueltas: %d de %d" % (resueltas, len(r["tareas"])))
    print("Memoria:", r["memoria_final"], "| sistema tras frío:", r.get("sistema_tras_frio"), "| sistema final:", r.get("sistema_final"))
    print("Detalle:", ruta)


if __name__ == "__main__":
    main()
