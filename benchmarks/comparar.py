#!/usr/bin/env python3
"""Compara dos resultados de bateria.py en una tabla Markdown.

Uso: comparar.py bateria-1.8.1-20260101.json bateria-1.8.2-20260102.json"""
import json, sys
a, b = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))


def lec(r, i): 
    try: return r["lectura"][i]
    except Exception: return {}
def gen(r): return r.get("generacion") or {}
def ban(r, n): return (r.get("banco") or {}).get(n) or {}
def ag(r): return r.get("agente") or {}
def fmt(x, suf=""): return ("–" if x is None else "%s%s" % (x, suf))
L0, L1 = lec(a, 0), lec(b, 0); L0b, L1b = lec(a, 1), lec(b, 1)
filas = [
    ("Splash", a.get("splash_version"), b.get("splash_version")),
    ("Metal (GiB)", *[fmt(r["metal_bytes"] / 2**30 if r.get("metal_bytes") else None) for r in (a, b)]),
    ("Concurrencia", fmt(a.get("concurrencia")), fmt(b.get("concurrencia"))),
    ("Inactividad (s)", fmt(a.get("inactividad_s")), fmt(b.get("inactividad_s"))),
    ("Contexto / esfuerzo", "%s / %s" % (a.get("ctx"), a.get("esfuerzo")), "%s / %s" % (b.get("ctx"), b.get("esfuerzo"))),
    ("Lectura corta: tok/s", fmt(L0.get("lectura_tok_s")), fmt(L1.get("lectura_tok_s"))),
    ("Lectura corta: 1.er token (s)", fmt(L0.get("ttft_s")), fmt(L1.get("ttft_s"))),
    ("Lectura larga: tok/s", fmt(L0b.get("lectura_tok_s")), fmt(L1b.get("lectura_tok_s"))),
    ("Lectura larga: 1.er token (s)", fmt(L0b.get("ttft_s")), fmt(L1b.get("ttft_s"))),
    ("Generación: mediana (tok/s)", fmt(gen(a).get("mediana")), fmt(gen(b).get("mediana"))),
    ("Generación: rango", "%s–%s" % (fmt(gen(a).get("min")), fmt(gen(a).get("max"))), "%s–%s" % (fmt(gen(b).get("min")), fmt(gen(b).get("max")))),
    ("Tokens por respuesta corta (mediana)", fmt(gen(a).get("tokens_mediana")), fmt(gen(b).get("tokens_mediana"))),
    ("Banco fáciles", "%s/%s · %s s" % (fmt(ban(a, "facil").get("resueltas")), fmt(ban(a, "facil").get("intentos")), fmt(ban(a, "facil").get("media_s"))), "%s/%s · %s s" % (fmt(ban(b, "facil").get("resueltas")), fmt(ban(b, "facil").get("intentos")), fmt(ban(b, "facil").get("media_s")))),
    ("Banco difíciles", "%s/%s · %s s" % (fmt(ban(a, "dificil").get("resueltas")), fmt(ban(a, "dificil").get("intentos")), fmt(ban(a, "dificil").get("media_s"))), "%s/%s · %s s" % (fmt(ban(b, "dificil").get("resueltas")), fmt(ban(b, "dificil").get("intentos")), fmt(ban(b, "dificil").get("media_s")))),
    ("Banco: tokens de salida", fmt((a.get("banco") or {}).get("tokens_salida_total")), fmt((b.get("banco") or {}).get("tokens_salida_total"))),
    ("Agente: tiempo total (s)", fmt(ag(a).get("total_s")), fmt(ag(b).get("total_s"))),
    ("Agente: peticiones", fmt(ag(a).get("peticiones")), fmt(ag(b).get("peticiones"))),
    ("Agente: llamadas válidas/inválidas", "%s/%s" % (fmt(ag(a).get("validas")), fmt(ag(a).get("invalidas"))), "%s/%s" % (fmt(ag(b).get("validas")), fmt(ag(b).get("invalidas")))),
    ("Agente: relecturas", fmt(ag(a).get("relecturas")), fmt(ag(b).get("relecturas"))),
    ("Agente: primer token mediana/máx (s)", "%s/%s" % (fmt(ag(a).get("ttft_mediana")), fmt(ag(a).get("ttft_max"))), "%s/%s" % (fmt(ag(b).get("ttft_mediana")), fmt(ag(b).get("ttft_max")))),
    ("Agente: tokens de salida", fmt(ag(a).get("tokens_generados")), fmt(ag(b).get("tokens_generados"))),
    ("Visión correcta", fmt((a.get("vision") or {}).get("correcta")), fmt((b.get("vision") or {}).get("correcta"))),
    ("GPU máxima (GB)", fmt((a.get("memoria_max") or {}).get("gpu_gb")), fmt((b.get("memoria_max") or {}).get("gpu_gb"))),
    ("Swap máximo (GB)", fmt((a.get("memoria_max") or {}).get("swap_max_gb")), fmt((b.get("memoria_max") or {}).get("swap_max_gb"))),
]
print("| Métrica | %s | %s |" % (a.get("splash_version"), b.get("splash_version"))); print("|---|---|---|")
for n, x, y in filas: print("| %s | %s | %s |" % (n, x, y))
