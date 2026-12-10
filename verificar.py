#!/usr/bin/env python3
"""Comprueba un servidor de Qwen4 recién montado: texto, llamada a herramienta e imagen.
Uso: verificar.py [PUERTO=8091] [MODELO=qwen4]
No necesita nada fuera de la biblioteca estándar. Sale con código 0 si pasan las tres pruebas."""
import base64, json, struct, sys, time, urllib.request, zlib
puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8091
modelo = sys.argv[2] if len(sys.argv) > 2 else "qwen4"


def pedir(cuerpo):
    cuerpo = dict({"model": modelo, "max_tokens": 600}, **cuerpo)
    p = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % puerto, data=json.dumps(cuerpo).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time(); d = json.load(urllib.request.urlopen(p, timeout=600)); d["_s"] = round(time.time() - t0, 1); return d


def png_dos_colores(lado=256):
    """Mitad izquierda roja, mitad derecha azul."""
    def trozo(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    fila = b"\x00" + b"\xff\x00\x00" * (lado // 2) + b"\x00\x00\xff" * (lado // 2)
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(fila * lado)) + trozo(b"IEND", b"")


fallos = 0
def resultado(nombre, ok, detalle):
    global fallos; fallos += 0 if ok else 1
    print("%-12s %s  %s" % (nombre, "BIEN " if ok else "FALLO", detalle))

try:
    d = pedir({"messages": [{"role": "user", "content": "Escribe en Python una función que devuelva los n primeros números de Fibonacci. Solo el código."}]})
    t = d["choices"][0]["message"].get("content") or ""; tm = d.get("timings") or {}
    resultado("Texto", "def " in t and "return" in t, "%s s, modelo anunciado: %s, %.0f tok/s" % (d["_s"], d.get("model"), tm.get("predicted_per_second") or 0))
except Exception as e:
    resultado("Texto", False, str(e))
try:
    herr = [{"type": "function", "function": {"name": "leer_archivo", "description": "Lee un archivo del proyecto.", "parameters": {"type": "object", "properties": {"ruta": {"type": "string"}}, "required": ["ruta"], "additionalProperties": False}}}]
    d = pedir({"tools": herr, "messages": [{"role": "user", "content": "Usa la herramienta para leer el archivo README.md."}]})
    tc = (d["choices"][0]["message"].get("tool_calls") or [{}])[0].get("function") or {}
    args = json.loads(tc.get("arguments") or "{}")
    resultado("Herramienta", tc.get("name") == "leer_archivo" and "README" in str(args.get("ruta")), "%s s, llamada: %s %s" % (d["_s"], tc.get("name"), args))
except Exception as e:
    resultado("Herramienta", False, str(e))
try:
    img = "data:image/png;base64," + base64.b64encode(png_dos_colores()).decode()
    d = pedir({"messages": [{"role": "user", "content": [{"type": "text", "text": "¿De qué color es la mitad izquierda de la imagen y de qué color la derecha? Responde en una frase."}, {"type": "image_url", "image_url": {"url": img}}]}]})
    t = (d["choices"][0]["message"].get("content") or "").lower()
    resultado("Imagen", ("rojo" in t or "roja" in t or "red" in t) and ("azul" in t or "blue" in t), "%s s: %s" % (d["_s"], t[:90].replace("\n", " ")))
except Exception as e:
    resultado("Imagen", False, str(e))
sys.exit(1 if fallos else 0)
