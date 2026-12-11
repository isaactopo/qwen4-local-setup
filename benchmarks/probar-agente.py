#!/usr/bin/env python3
"""Sesión de agente de muchos turnos seguidos: mide si el primer token se mantiene o si el servidor relee la conversación.

Uso: probar-agente.py PUERTO MODELO ETIQUETA [TURNOS=25] [TOKENS_SISTEMA=16000]
Prompt de sistema largo con las 12 herramientas del banco. En cada turno el usuario pide algo que obliga a leer un
archivo; si el modelo llama a una herramienta se le devuelve un trozo real de documentación y responde. Cada 6 turnos
se cuela una petición aparte (un título), como hacen OpenCode y Codex. Por cada petición al modelo se apunta el
tiempo al primer token, los tokens leídos y en caché, y la velocidad de generación.
"""
import glob, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench

puerto, modelo, etiqueta = int(sys.argv[1]), sys.argv[2], sys.argv[3]
turnos = int(sys.argv[4]) if len(sys.argv) > 4 else 25
tokens_sistema = int(sys.argv[5]) if len(sys.argv) > 5 else 16000
import corpus
DOCS = corpus.archivos()
PREGUNTAS = ["Lee %s con la herramienta read y dime en dos frases qué explica.",
             "Usa read sobre %s y dime cuál es su primer encabezado de segundo nivel.",
             "Consulta %s con read y cita un comando que aparezca, si hay alguno.",
             "Abre %s con read y dime a quién le sirve ese documento, en una frase."]


def pedir(mensajes, max_tokens, herramientas=None):
    cuerpo = {"model": modelo, "messages": mensajes, "max_tokens": max_tokens, "stream": True,
              "stream_options": {"include_usage": True}, "temperature": 0.6, "top_p": 0.95, "top_k": 20}
    if herramientas:
        cuerpo["tools"] = herramientas
    p = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % puerto, data=json.dumps(cuerpo).encode(),
                               headers={"Content-Type": "application/json"})
    t0 = time.time(); primero = None; timings = {}; uso = {}; fin_razon = None
    msg = {"role": "assistant", "content": "", "reasoning_content": ""}; llamadas = {}
    with urllib.request.urlopen(p, timeout=3600) as r:
        for linea in r:
            linea = linea.decode("utf-8", "replace").strip()
            if not linea.startswith("data:") or linea[5:].strip() == "[DONE]":
                continue
            d = json.loads(linea[5:])
            if d.get("timings"): timings = d["timings"]
            if d.get("usage"): uso = d["usage"]
            for c in d.get("choices") or []:
                if c.get("finish_reason"): fin_razon = c["finish_reason"]
                delta = c.get("delta") or {}
                trozo = delta.get("content") or delta.get("reasoning_content") or delta.get("reasoning") or delta.get("tool_calls")
                if trozo and primero is None: primero = time.time()
                if delta.get("content"): msg["content"] += delta["content"]
                if delta.get("reasoning_content") or delta.get("reasoning"): msg["reasoning_content"] += delta.get("reasoning_content") or delta.get("reasoning")
                for tc in delta.get("tool_calls") or []:
                    x = llamadas.setdefault(tc.get("index", 0), {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                    if tc.get("id"): x["id"] = tc["id"]
                    f = tc.get("function") or {}
                    if f.get("name"): x["function"]["name"] += f["name"]
                    if f.get("arguments"): x["function"]["arguments"] += f["arguments"]
    fin = time.time()
    if llamadas: msg["tool_calls"] = [llamadas[k] for k in sorted(llamadas)]
    if not msg["reasoning_content"]: msg.pop("reasoning_content")
    detalles = uso.get("prompt_tokens_details") or {}
    return msg, {"ttft_s": round((primero or fin) - t0, 2), "total_s": round(fin - t0, 2), "prompt_total": uso.get("prompt_tokens"),
                 "leidos": timings.get("prompt_n"), "en_cache": timings.get("cache_n", detalles.get("cached_tokens")),
                 "generados": timings.get("predicted_n") or uso.get("completion_tokens"),
                 "gen_tok_s": round(timings["predicted_per_second"], 1) if timings.get("predicted_per_second") else None, "fin": fin_razon}


sistema = bench.prompt_largo(tokens_sistema) + "\n[sesión %s %s]" % (etiqueta, time.time())
mensajes = [{"role": "system", "content": sistema}]
filas = []; validas = 0; invalidas = 0
ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados", "%s-agente-%s.json" % (etiqueta, time.strftime("%Y%m%d-%H%M")))
for t in range(1, turnos + 1):
    doc = DOCS[(t * 3) % len(DOCS)]
    mensajes.append({"role": "user", "content": PREGUNTAS[t % len(PREGUNTAS)] % doc})
    for paso in range(1, 4):
        msg, m = pedir(mensajes, 1024, bench.HERRAMIENTAS)
        m.update({"turno": t, "paso": paso, "tipo": "herramienta" if msg.get("tool_calls") else "respuesta"})
        filas.append(m); print(json.dumps(m, ensure_ascii=False), flush=True)
        mensajes.append(msg)
        if not msg.get("tool_calls"):
            break
        for tc in msg["tool_calls"]:
            try:
                args = json.loads(tc["function"]["arguments"] or "{}"); ok = tc["function"]["name"] in [h["function"]["name"] for h in bench.HERRAMIENTAS] and isinstance(args, dict)
            except Exception:
                args = {}; ok = False
            validas += ok; invalidas += (not ok)
            try:
                texto = open(args.get("path") or doc, encoding="utf-8").read()[:2400]
            except Exception:
                texto = open(doc, encoding="utf-8").read()[:2400]
            mensajes.append({"role": "tool", "tool_call_id": tc.get("id") or "call_%d_%d" % (t, paso), "content": texto})
    if t % 6 == 0:
        _, m = pedir([{"role": "system", "content": "Genera un título corto para la conversación."},
                      {"role": "user", "content": mensajes[-2].get("content") if isinstance(mensajes[-2].get("content"), str) else "Sesión de trabajo"}], 40)
        m.update({"turno": t, "paso": 0, "tipo": "aparte"}); filas.append(m); print(json.dumps(m, ensure_ascii=False), flush=True)
    json.dump({"etiqueta": etiqueta, "puerto": puerto, "modelo": modelo, "llamadas_validas": validas, "llamadas_invalidas": invalidas, "filas": filas}, open(ruta, "w"), indent=1, ensure_ascii=False)
prop = [f for f in filas if f["tipo"] != "aparte"]
tt = sorted(f["ttft_s"] for f in prop[1:])
print("RESUMEN peticiones=%d llamadas_validas=%d invalidas=%d ttft_primera=%.1f ttft_resto: mediana=%.2f p90=%.2f max=%.2f | leidos_max_resto=%s | prompt_final=%s | gen_media=%.1f" % (
    len(prop), validas, invalidas, prop[0]["ttft_s"], tt[len(tt) // 2], tt[int(len(tt) * 0.9)], tt[-1],
    max((f["leidos"] or 0) for f in prop[1:]), prop[-1]["prompt_total"], sum((f["gen_tok_s"] or 0) for f in prop) / len(prop)))
print("guardado en", ruta)
