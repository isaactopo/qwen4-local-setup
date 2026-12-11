#!/usr/bin/env python3
"""Resume resultados.jsonl de bench_noche.py en tablas. Uso: resumir.py DIR"""
import json, sys, collections
D = sys.argv[1]; F = [json.loads(l) for l in open(D + "/resultados.jsonl", encoding="utf-8")]
cfgs = []; 
for f in F:
    k = (f.get("ctx"), f.get("esfuerzo"))
    if k[0] and k not in cfgs: cfgs.append(k)
orden = sorted(cfgs, key=lambda k: (k[0], ["off", "low", "high", "xhigh"].index(k[1])))
def sel(k, **kw): return [f for f in F if (f.get("ctx"), f.get("esfuerzo")) == k and all(f.get(a) == b for a, b in kw.items())]
K = lambda k: "%dK %s" % (k[0] // 1024, k[1])
print("## Servidor: arranque, verificación, lectura\n")
print("| Config | Arranque | Humo | Lectura corta fría | 80%: tokens | 80%: lectura fría | 80%: 1.er token | Caliente | Aguja corta / 80% | Gen. | GPU máx | Libre mín | Swap máx |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for k in orden:
    ar = (sel(k, prueba="arranque") or [{}])[0]; hu = (sel(k, prueba="humo") or [{}])[0]; L = sel(k, prueba="lectura")
    g = lambda t, fa: next((x for x in L if x.get("tamano") == t and x.get("fase") == fa), {})
    cf, lf, lc, ca, la = g("corto", "frio"), g("80% del contexto", "frio"), g("80% del contexto", "caliente"), g("corto", "aguja"), g("80% del contexto", "aguja")
    mem = [x["mem"] for x in L if x.get("mem")] + sel(k, prueba="memoria_final")
    gens = [x.get("gen_tok_s") for x in L if x.get("gen_tok_s")]
    ag = lambda x: "error" if x.get("error") else ("sí" if x.get("aguja_ok") else ("no" if "aguja_ok" in x else "–"))
    print("| %s | %s s | %s | %s tok/s | %s | %s | %s | %s s | %s / %s | %s–%s | %s | %s %% | %s |" % (K(k), ar.get("arranque_s"), "bien" if hu.get("ok") else "FALLO", cf.get("lectura_tok_s"), lf.get("prompt") or "error", str(lf.get("lectura_tok_s")) + " tok/s" if lf.get("lectura_tok_s") else (lf.get("error") or "")[:40], str(lf.get("ttft_s")) + " s" if lf.get("ttft_s") else "–", lc.get("ttft_s"), ag(ca), ag(la), min(gens or [0]), max(gens or [0]), max([m.get("gpu_gb") or 0 for m in mem] or [0]), min([m.get("libre_pct") or 100 for m in mem] or [0]), max([m.get("swap_gb") or 0 for m in mem] or [0])))
print("\n## Banco de 12 tareas y sesión de 25 turnos\n")
print("| Config | Fáciles | Media | Difíciles | Media | Tokens de salida (banco) | Agente: peticiones | Válidas / inválidas | Relecturas | Total | 1.er token mediana / máx | Gen. media | Tokens generados |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for k in orden:
    b = {x["nivel"]: x for x in sel(k, prueba="banco")}; a = (sel(k, prueba="agente") or [{}])[0]
    f, d = b.get("facil", {}), b.get("dificil", {})
    print("| %s | %s/%s | %s s | %s/%s | %s s | %s | %s | %s / %s | %s | %s s | %s / %s s | %s | %s |" % (K(k), f.get("resueltas"), f.get("intentos"), f.get("media_s"), d.get("resueltas"), d.get("intentos"), d.get("media_s"), (f.get("servidor") or {}).get("tokens_salida", 0) + (d.get("servidor") or {}).get("tokens_salida", 0),
          a.get("peticiones", "error"), a.get("validas"), a.get("invalidas"), a.get("relecturas"), a.get("total_s"), a.get("ttft_mediana"), a.get("ttft_max"), a.get("gen_media"), a.get("tokens_generados")))
    if "error" in a: print("|  | | | | | | error agente: %s | | | | | | |" % a["error"][-140:].replace("\n", " ").replace("|", "/"))
    for n in ("facil", "dificil"):
        if b.get(n, {}).get("error"): print("|  | error banco %s: %s | | | | | | | | | | | |" % (n, b[n]["error"][-140:].replace("\n", " ").replace("|", "/")))
print("\n## Harness: tareas correctas y segundos por tarea (pregunta / arreglar-test / informe / nueva-función)\n")
hs = ["pi", "freehand", "opencode", "codex"]; ts = ["pregunta", "arreglar-test", "informe", "nueva-funcion"]
print("| Config | " + " | ".join(hs) + " |"); print("|---|" + "---|" * len(hs))
tot = collections.defaultdict(lambda: [0, 0, 0.0, 0, 0])
for k in orden:
    H = sel(k, prueba="harness")
    if not H: continue
    cel = []
    for h in hs:
        r = {x["tarea"]: x for x in H if x["harness"] == h}
        ok = sum(1 for t in ts if r.get(t, {}).get("ok")); cel.append("%d/4 · %s" % (ok, " / ".join(("%.0f" % r[t]["segundos"] + ("" if r[t]["ok"] else "✗")) if t in r else "–" for t in ts)))
        for t in ts:
            if t in r: x = tot[h]; x[0] += r[t]["ok"]; x[1] += 1; x[2] += r[t]["segundos"]; x[3] += r[t]["servidor"].get("peticiones", 0); x[4] += r[t]["servidor"].get("tokens_salida", 0)
    print("| %s | %s |" % (K(k), " | ".join(cel)))
print("\n| Harness | Correctas | Tiempo medio por tarea | Peticiones por tarea | Tokens de salida por tarea |"); print("|---|---|---|---|---|")
for h in hs: x = tot[h]; print("| %s | %d/%d | %.1f s | %.1f | %.0f |" % (h, x[0], x[1], x[2] / max(1, x[1]), x[3] / max(1, x[1]), x[4] / max(1, x[1])))
print("\n### Por tarea y por nivel de razonamiento (todos los harness)\n"); print("| | Correctas | Tiempo medio |"); print("|---|---|---|")
H = [f for f in F if f.get("prueba") == "harness"]
for campo, vals in (("tarea", ts), ("esfuerzo", ["off", "low", "high", "xhigh"]), ("ctx", [32768, 65536, 98304, 131072])):
    for v in vals:
        s = [x for x in H if x.get(campo) == v]
        if s: print("| %s %s | %d/%d | %.1f s |" % (campo, v if campo != "ctx" else "%dK" % (v // 1024), sum(x["ok"] for x in s), len(s), sum(x["segundos"] for x in s) / len(s)))
print("\n### Fallos de harness\n")
for x in H:
    if not x["ok"]: print("- %dK %s · %s · %s · %.0f s%s · pet=%s · %s" % (x["ctx"] // 1024, x["esfuerzo"], x["harness"], x["tarea"], x["segundos"], " (tiempo agotado)" if x["tiempo_agotado"] else "", x["servidor"].get("peticiones"), x["salida"][-170:].replace("\n", " ")))
