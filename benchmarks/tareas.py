#!/usr/bin/env python3
"""Tareas agénticas pequeñas para comparar modelos: el modelo usa herramientas hasta que los tests pasan.

Las herramientas solo actúan dentro de una carpeta temporal. Los comandos se limitan a una lista corta y se
ejecutan con sandbox-exec, sin red y sin poder escribir fuera de esa carpeta.
Autoprueba (sin modelo): python3 tareas.py --autoprueba
"""
import glob as globmod, json, os, re, shlex, shutil, subprocess, sys, tempfile, time

PY = "/usr/bin/python3"
MAX_PASOS = 25
MAX_SEGUNDOS = 900

SLUG_PY = '''import re


def slugify(texto):
    """Convierte un título en un slug para URL."""
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9]", "-", texto)
    return texto
'''
TEST_SLUG = '''import unittest

from slug import slugify


class TestSlug(unittest.TestCase):
    def test_basico(self):
        self.assertEqual(slugify("Hola mundo"), "hola-mundo")

    def test_acentos(self):
        self.assertEqual(slugify("Canción de otoño"), "cancion-de-otono")

    def test_guiones_repetidos(self):
        self.assertEqual(slugify("Kirby  --  CMS"), "kirby-cms")

    def test_extremos(self):
        self.assertEqual(slugify("  ¡Hola, mundo!  "), "hola-mundo")

    def test_numeros(self):
        self.assertEqual(slugify("Versión 5.6 de Kirby"), "version-5-6-de-kirby")

    def test_vacio(self):
        self.assertEqual(slugify("¿?"), "")


if __name__ == "__main__":
    unittest.main()
'''
REF_SLUG = '''import re
import unicodedata


def slugify(texto):
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
'''

PRECIOS_PY = '''import json
import os

RUTA_CONFIG = os.path.join(os.path.dirname(__file__), "..", "config.json")


def cargar_config():
    with open(RUTA_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def precio_con_iva(base, tipo="general"):
    """Devuelve el precio con el IVA del tipo indicado en config.json."""
    tipos = cargar_config()["iva"]
    return base * (1 + tipos["general"])
'''
CARRITO_PY = '''from tienda.precios import precio_con_iva


class Carrito:
    def __init__(self):
        self.lineas = []

    def anadir(self, nombre, precio_base, cantidad=1, tipo_iva="general"):
        self.lineas.append({"nombre": nombre, "precio_base": precio_base, "cantidad": cantidad, "tipo_iva": tipo_iva})

    def total(self):
        total = 0
        for linea in self.lineas:
            total += precio_con_iva(linea["precio_base"], linea["tipo_iva"])
        return total
'''
CONFIG_JSON = '{\n  "iva": {"general": 0.21, "reducido": 0.10, "superreducido": 0.04}\n}\n'
TEST_CARRITO = '''import unittest

from tienda.carrito import Carrito
from tienda.precios import precio_con_iva


class TestCarrito(unittest.TestCase):
    def test_iva_general(self):
        self.assertAlmostEqual(precio_con_iva(100), 121.0)

    def test_iva_reducido(self):
        self.assertAlmostEqual(precio_con_iva(100, "reducido"), 110.0)

    def test_cantidad(self):
        c = Carrito()
        c.anadir("Libro", 10, cantidad=3, tipo_iva="superreducido")
        self.assertEqual(c.total(), 31.2)

    def test_redondeo(self):
        c = Carrito()
        c.anadir("Café", 3.33, cantidad=3)
        self.assertEqual(c.total(), 12.09)

    def test_descuento(self):
        c = Carrito()
        c.anadir("Silla", 100)
        c.aplicar_descuento("OTONO10")
        self.assertEqual(c.total(), 108.9)

    def test_descuento_bienvenida(self):
        c = Carrito()
        c.anadir("Mesa", 200, tipo_iva="reducido")
        c.aplicar_descuento("BIENVENIDA5")
        self.assertEqual(c.total(), 209.0)

    def test_descuento_desconocido(self):
        c = Carrito()
        c.anadir("Silla", 100)
        with self.assertRaises(ValueError):
            c.aplicar_descuento("NOEXISTE")


if __name__ == "__main__":
    unittest.main()
'''
REF_PRECIOS = PRECIOS_PY.replace('tipos["general"]', 'tipos[tipo]')
REF_CARRITO = '''from tienda.precios import cargar_config, precio_con_iva


class Carrito:
    def __init__(self):
        self.lineas = []
        self.descuento = 0

    def anadir(self, nombre, precio_base, cantidad=1, tipo_iva="general"):
        self.lineas.append({"nombre": nombre, "precio_base": precio_base, "cantidad": cantidad, "tipo_iva": tipo_iva})

    def aplicar_descuento(self, codigo):
        descuentos = cargar_config().get("descuentos", {})
        if codigo not in descuentos:
            raise ValueError(codigo)
        self.descuento = descuentos[codigo]

    def total(self):
        total = sum(precio_con_iva(l["precio_base"], l["tipo_iva"]) * l["cantidad"] for l in self.lineas)
        return round(total * (1 - self.descuento), 2)
'''
REF_CONFIG = '{\n  "iva": {"general": 0.21, "reducido": 0.10, "superreducido": 0.04},\n  "descuentos": {"OTONO10": 0.10, "BIENVENIDA5": 0.05}\n}\n'

VENTAS_CSV = '''fecha,producto,unidades,precio_unitario
2026-09-03,Taza,4,8.50
2026-09-10,Cuaderno,10,3.20
2026-09-21,Póster,2,12.00
2026-10-02,Taza,6,8.50
2026-10-05,Cuaderno,,3.20
2026-10-11,Póster,5,12.00
2026-10-19,Bolsa,3,15.90
2026-10-30,Cuaderno,n/d,3.20
2026-11-04,Taza,1,8.50
2026-11-12,Bolsa,7,15.90
2026-11-25,Cuaderno,5,3.20
'''
TEST_INFORME = '''import json
import os
import subprocess
import sys
import tempfile
import unittest

from informe import generar_informe

AQUI = os.path.dirname(os.path.abspath(__file__))


class TestInforme(unittest.TestCase):
    def comprobar(self, ruta):
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        self.assertAlmostEqual(datos["total"], 384.5)
        self.assertEqual(sorted(datos["por_mes"]), ["2026-09", "2026-10", "2026-11"])
        self.assertAlmostEqual(datos["por_mes"]["2026-09"], 90.0)
        self.assertAlmostEqual(datos["por_mes"]["2026-10"], 158.7)
        self.assertAlmostEqual(datos["por_mes"]["2026-11"], 135.8)
        self.assertEqual(datos["producto_mas_vendido"], "Cuaderno")

    def test_funcion(self):
        with tempfile.TemporaryDirectory() as d:
            salida = os.path.join(d, "informe.json")
            generar_informe(os.path.join(AQUI, "ventas.csv"), salida)
            self.comprobar(salida)

    def test_linea_de_comandos(self):
        with tempfile.TemporaryDirectory() as d:
            salida = os.path.join(d, "informe.json")
            subprocess.run([sys.executable, os.path.join(AQUI, "informe.py"), os.path.join(AQUI, "ventas.csv"), salida], check=True, cwd=AQUI)
            self.comprobar(salida)


if __name__ == "__main__":
    unittest.main()
'''
REF_INFORME = '''import csv
import json
import sys


def generar_informe(ruta_csv, ruta_json):
    por_mes, unidades, total = {}, {}, 0.0
    with open(ruta_csv, encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            try:
                n = int(fila["unidades"])
            except ValueError:
                continue
            importe = n * float(fila["precio_unitario"])
            mes = fila["fecha"][:7]
            por_mes[mes] = round(por_mes.get(mes, 0) + importe, 2)
            unidades[fila["producto"]] = unidades.get(fila["producto"], 0) + n
            total += importe
    datos = {"total": round(total, 2), "por_mes": por_mes, "producto_mas_vendido": max(unidades, key=unidades.get)}
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    generar_informe(sys.argv[1], sys.argv[2])
'''

FIN = " El proyecto está en el directorio actual: usa rutas relativas. Ejecuta los tests con el comando python3 -m unittest y termina solo cuando pasen. No cambies los archivos de tests."
TAREAS = [
    {"id": "slug", "archivos": {"slug.py": SLUG_PY}, "tests": {"test_slug.py": TEST_SLUG},
     "referencia": {"slug.py": REF_SLUG},
     "enunciado": "Los tests de test_slug.py fallan. Corrige slug.py para que pasen." + FIN},
    {"id": "carrito", "archivos": {"tienda/__init__.py": "", "tienda/precios.py": PRECIOS_PY, "tienda/carrito.py": CARRITO_PY, "config.json": CONFIG_JSON},
     "tests": {"test_carrito.py": TEST_CARRITO},
     "referencia": {"tienda/precios.py": REF_PRECIOS, "tienda/carrito.py": REF_CARRITO, "config.json": REF_CONFIG},
     "enunciado": "En este proyecto de tienda hay tres cosas que hacer. Primera: corregir los errores del cálculo de precios y del total del carrito. "
                  "Segunda: añadir códigos de descuento, con una clave descuentos en config.json (OTONO10 resta un 10 % y BIENVENIDA5 un 5 %) y un método "
                  "Carrito.aplicar_descuento(codigo) que aplique ese porcentaje al total y lance ValueError si el código no existe. "
                  "Tercera: total() debe devolver el importe redondeado a 2 decimales. Los tests están en test_carrito.py." + FIN},
    {"id": "informe", "archivos": {"ventas.csv": VENTAS_CSV}, "tests": {"test_informe.py": TEST_INFORME},
     "referencia": {"informe.py": REF_INFORME},
     "enunciado": "Crea informe.py con una función generar_informe(ruta_csv, ruta_json) que lea ventas.csv y escriba un JSON con tres claves: total (importe total, "
                  "2 decimales), por_mes (importe por mes con claves AAAA-MM) y producto_mas_vendido (por unidades). Debe ignorar las filas cuyas unidades estén "
                  "vacías o no sean un número. También debe funcionar desde la terminal: python3 informe.py ventas.csv informe.json. Los tests están en test_informe.py." + FIN},
]


class Entorno:
    def __init__(self, tarea):
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="tarea-%s-" % tarea["id"]))
        self.raiz = os.path.join(self.base, "proyecto")
        self.tmp = os.path.join(self.base, "tmp")
        os.makedirs(self.raiz)
        os.makedirs(self.tmp)
        self.tarea = tarea
        for ruta, texto in list(tarea["archivos"].items()) + list(tarea["tests"].items()):
            self._escribir(ruta, texto)
        self.perfil = os.path.join(self.base, "perfil.sb")
        with open(self.perfil, "w") as f:
            f.write('(version 1)\n(allow default)\n(deny network*)\n(deny file-write*)\n'
                    '(allow file-write* (subpath "%s") (literal "/dev/null") (literal "/dev/tty") (subpath "/dev/fd"))\n' % self.base)

    def _escribir(self, ruta, texto):
        destino = os.path.join(self.raiz, ruta)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8") as f:
            f.write(texto)

    def cerrar(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def ruta(self, p):
        p = (p or ".").strip()
        completa = os.path.realpath(p if os.path.isabs(p) else os.path.join(self.raiz, p))
        if completa != self.raiz and not completa.startswith(self.raiz + os.sep):
            raise ValueError("Ruta fuera del proyecto. Usa rutas relativas al directorio actual.")
        return completa

    def ejecutar(self, argumentos, segundos=90):
        entorno = dict(os.environ, TMPDIR=self.tmp, PYTHONDONTWRITEBYTECODE="1")
        try:
            r = subprocess.run(["/usr/bin/sandbox-exec", "-f", self.perfil] + argumentos, cwd=self.raiz, env=entorno,
                               capture_output=True, text=True, errors="replace", timeout=segundos)
            return r.returncode, (r.stdout + r.stderr)[-6000:]
        except subprocess.TimeoutExpired:
            return 124, "Tiempo agotado."

    def comando(self, orden):
        orden = (orden or "").strip()
        m = re.match(r"^cd\s+(\S+)\s*&&\s*(.+)$", orden)
        if m:
            if self.ruta(m.group(1)) != self.raiz:
                return "En esta prueba los comandos se ejecutan siempre desde la raíz del proyecto."
            orden = m.group(2)
        orden = re.sub(r"\s+2>&1\s*$", "", orden)
        if re.search(r"[;|&><$\x60]", orden):
            return "Comando no permitido en esta prueba: sin tuberías, redirecciones ni varias órdenes. Usa python3 -m unittest."
        try:
            partes = shlex.split(orden)
        except ValueError as e:
            return "Comando mal formado: %s" % e
        if not partes:
            return "Comando vacío."
        if partes[0] in ("python", "python3", PY):
            partes[0] = PY
        elif partes[0] not in ("ls", "cat", "pwd", "head", "tail", "wc"):
            return "Comando no permitido en esta prueba. Disponibles: python3, ls, cat, head, tail, wc, pwd."
        codigo, salida = self.ejecutar(partes)
        return "Código de salida: %d\n%s" % (codigo, salida)

    def herramienta(self, nombre, a):
        try:
            if nombre == "read":
                ruta = self.ruta(a.get("path"))
                if os.path.isdir(ruta):
                    return "\n".join(sorted(os.listdir(ruta)))
                with open(ruta, encoding="utf-8", errors="replace") as f:
                    return f.read()[:20000]
            if nombre == "write":
                ruta = self.ruta(a["path"])
                os.makedirs(os.path.dirname(ruta), exist_ok=True)
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(a.get("content", ""))
                return "Archivo escrito."
            if nombre == "edit":
                ruta = self.ruta(a["path"])
                with open(ruta, encoding="utf-8") as f:
                    texto = f.read()
                veces = texto.count(a["oldString"])
                if veces == 0:
                    return "Error: oldString no aparece en el archivo."
                if veces > 1 and not a.get("replaceAll"):
                    return "Error: oldString aparece %d veces; añade contexto o usa replaceAll." % veces
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(texto.replace(a["oldString"], a["newString"]))
                return "Archivo editado."
            if nombre == "glob":
                base = self.ruta(a.get("path"))
                encontrados = globmod.glob(os.path.join(base, a.get("pattern", "*")), recursive=True)
                return "\n".join(sorted(os.path.relpath(x, self.raiz) for x in encontrados)[:200]) or "Sin resultados."
            if nombre == "grep":
                base = self.ruta(a.get("path"))
                patron, lineas = re.compile(a["pattern"]), []
                rutas = [base] if os.path.isfile(base) else [os.path.join(d, n) for d, _, ns in os.walk(base) for n in ns]
                for ruta in sorted(rutas):
                    try:
                        for i, linea in enumerate(open(ruta, encoding="utf-8"), 1):
                            if patron.search(linea):
                                lineas.append("%s:%d:%s" % (os.path.relpath(ruta, self.raiz), i, linea.rstrip()))
                    except (UnicodeDecodeError, OSError):
                        pass
                return "\n".join(lineas[:200]) or "Sin resultados."
            if nombre == "shell":
                return self.comando(a.get("command"))
            return "Herramienta no disponible en esta prueba."
        except KeyError as e:
            return "Error: falta el argumento %s." % e
        except Exception as e:
            return "Error: %s" % e

    def verificar(self):
        for ruta, texto in self.tarea["tests"].items():
            self._escribir(ruta, texto)
        codigo, salida = self.ejecutar([PY, "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"], 120)
        return codigo == 0, salida[-800:]


def resolver(tarea, pedir, sistema, herramientas):
    """pedir(mensajes, herramientas) -> dict como el de bench.pedir, con _mensaje."""
    e = Entorno(tarea)
    r = {"tarea": tarea["id"], "pasos": 0, "llamadas": [], "llamadas_invalidas": 0, "tokens_generados": 0, "fin": None}
    mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": tarea["enunciado"]}]
    inicio = time.time()
    try:
        while r["pasos"] < MAX_PASOS:
            if time.time() - inicio > MAX_SEGUNDOS:
                r["fin"] = "tiempo agotado"
                break
            resp = pedir(mensajes, herramientas)
            r["pasos"] += 1
            if resp.get("error"):
                r["fin"] = "error: " + resp["error"][:300]
                break
            r["tokens_generados"] += resp.get("tokens_generados") or 0
            m = resp["_mensaje"]
            asistente = {"role": "assistant", "content": m.get("content") or ""}
            if m.get("reasoning_content"):
                asistente["reasoning_content"] = m["reasoning_content"]
            llamadas = m.get("tool_calls") or []
            if llamadas:
                asistente["tool_calls"] = llamadas
            mensajes.append(asistente)
            if not llamadas:
                r["fin"] = "truncado" if resp.get("fin") == "length" else "respuesta final"
                r["ultimo_texto"] = (m.get("content") or "")[:300]
                break
            for n, c in enumerate(llamadas):
                nombre = c["function"]["name"]
                try:
                    argumentos = json.loads(c["function"]["arguments"] or "{}")
                    if not isinstance(argumentos, dict):
                        raise ValueError("los argumentos no son un objeto")
                    salida = e.herramienta(nombre, argumentos)
                except ValueError as err:
                    r["llamadas_invalidas"] += 1
                    salida = "Error: argumentos JSON no válidos (%s)." % err
                r["llamadas"].append(nombre)
                mensajes.append({"role": "tool", "tool_call_id": c.get("id") or "call_%d_%d" % (r["pasos"], n), "content": salida})
        else:
            r["fin"] = "límite de pasos"
        r["resuelta"], r["tests"] = e.verificar()
    finally:
        r["segundos"] = round(time.time() - inicio, 1)
        e.cerrar()
    if r["resuelta"]:
        r.pop("tests", None)
    return r


from tareas_dificiles import TAREAS_DIFICILES  # noqa: E402


def autoprueba():
    bien = True
    for t in TAREAS + TAREAS_DIFICILES:
        e = Entorno(t)
        antes, _ = e.verificar()
        for ruta, texto in t["referencia"].items():
            print("  ", t["id"], "write:", e.herramienta("write", {"path": ruta, "content": texto}))
        despues, salida = e.verificar()
        print(t["id"], "| falla al empezar:", not antes, "| pasa con la referencia:", despues)
        bien = bien and (not antes) and despues
        if not despues:
            print(salida)
        if t["id"] == "slug":
            print("   shell tests:", e.comando("python3 -m unittest 2>&1").splitlines()[0])
            print("   shell cd:", e.comando("cd . && python3 -m unittest -q").splitlines()[0])
            print("   shell prohibido:", e.comando("rm -rf /tmp/x"))
            print("   shell tubería:", e.comando("cat slug.py | wc -l")[:60])
            print("   fuera:", e.herramienta("read", {"path": "/etc/hosts"}))
            print("   edit:", e.herramienta("edit", {"path": "slug.py", "oldString": "import re", "newString": "import re  # x"}))
            print("   grep:", e.herramienta("grep", {"pattern": "def slugify"}))
            print("   glob:", e.herramienta("glob", {"pattern": "**/*.py"}).replace("\n", ", "))
            e.herramienta("write", {"path": "fuga.py", "content": "import os\ntry:\n    open(os.path.expanduser('~/models/FUGA.txt'), 'w').write('x'); print('ESCRITURA FUERA: SI')\nexcept Exception as ex:\n    print('escritura fuera bloqueada:', type(ex).__name__)\nimport urllib.request\ntry:\n    urllib.request.urlopen('https://example.com', timeout=5); print('RED: SI')\nexcept Exception as ex:\n    print('red bloqueada:', type(ex).__name__)\n"})
            print("   aislamiento:", e.comando("python3 fuga.py").replace("\n", " | "))
        e.cerrar()
    print("AUTOPRUEBA", "CORRECTA" if bien else "FALLIDA")
    return 0 if bien else 1


if __name__ == "__main__":
    sys.exit(autoprueba() if "--autoprueba" in sys.argv else 0)
