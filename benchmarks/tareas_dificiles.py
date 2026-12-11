#!/usr/bin/env python3
"""Tareas agénticas más difíciles: implementar desde una especificación, depurar varios archivos y migrar datos."""

FIN = " El proyecto está en el directorio actual: usa rutas relativas. Ejecuta los tests con el comando python3 -m unittest y termina solo cuando pasen. No cambies los archivos de tests."

# ---------------------------------------------------------------- markdown
MD_LEEME = '''# Conversor de Markdown reducido

Hay que crear md.py con una función render(texto) que devuelva HTML.

## Bloques

Los bloques se separan con líneas en blanco y se unen en la salida con un salto de línea.

- Títulos: una línea que empieza por "# ", "## " o "### " produce h1, h2 o h3.
- Listas: líneas seguidas que empiezan por "- " producen un único ul con un li por línea, sin saltos entre ellos.
- Código: lo que hay entre dos líneas con tres acentos graves produce pre y code. Dentro se conservan los saltos
  de línea y las líneas en blanco, se escapa el HTML y no se aplica ningún formato.
- Párrafos: cualquier otro bloque produce p. Sus líneas se unen con un espacio.

## Formato dentro de títulos, listas y párrafos

- Primero se escapan &, < y > como &amp;, &lt; y &gt;.
- Texto entre acentos graves: code. Dentro no se aplica ningún otro formato, pero sí se escapa el HTML.
- **texto**: strong.
- *texto*: em.
- [texto](url): a con href.

Los tests de test_md.py muestran la salida exacta.
'''
MD_TEST = '''import unittest

from md import render


class TestMd(unittest.TestCase):
    def test_titulo(self):
        self.assertEqual(render("# Título"), "<h1>Título</h1>")

    def test_titulo_y_parrafo(self):
        self.assertEqual(render("## A\\n\\nTexto"), "<h2>A</h2>\\n<p>Texto</p>")

    def test_titulo_con_formato(self):
        self.assertEqual(render("### Hola *mundo*"), "<h3>Hola <em>mundo</em></h3>")

    def test_parrafo_de_varias_lineas(self):
        self.assertEqual(render("uno\\ndos"), "<p>uno dos</p>")

    def test_negrita_y_cursiva(self):
        self.assertEqual(render("Esto es **muy** *importante*"), "<p>Esto es <strong>muy</strong> <em>importante</em></p>")

    def test_enlace(self):
        self.assertEqual(render("Visita [Kirby](https://getkirby.com) hoy"), '<p>Visita <a href="https://getkirby.com">Kirby</a> hoy</p>')

    def test_escape(self):
        self.assertEqual(render("a < b & c"), "<p>a &lt; b &amp; c</p>")

    def test_codigo_en_linea_sin_formato(self):
        self.assertEqual(render("Usa `**no**` aquí"), "<p>Usa <code>**no**</code> aquí</p>")

    def test_codigo_en_linea_escapado(self):
        self.assertEqual(render("`a<b`"), "<p><code>a&lt;b</code></p>")

    def test_lista(self):
        self.assertEqual(render("- uno\\n- **dos**\\n- tres"), "<ul><li>uno</li><li><strong>dos</strong></li><li>tres</li></ul>")

    def test_bloque_de_codigo(self):
        self.assertEqual(render("```\\nif a < b:\\n    **x**\\n\\n    fin\\n```"), "<pre><code>if a &lt; b:\\n    **x**\\n\\n    fin</code></pre>")

    def test_documento(self):
        texto = "# T\\n\\nP1 linea\\nsigue\\n\\n- a\\n- b\\n\\n```\\nx\\n```\\n\\nfinal"
        self.assertEqual(render(texto), "<h1>T</h1>\\n<p>P1 linea sigue</p>\\n<ul><li>a</li><li>b</li></ul>\\n<pre><code>x</code></pre>\\n<p>final</p>")


if __name__ == "__main__":
    unittest.main()
'''
MD_REF = '''import re


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inline(t):
    salida = []
    for p in re.split(r"(`[^`]*`)", t):
        if len(p) >= 2 and p.startswith("`") and p.endswith("`"):
            salida.append("<code>%s</code>" % _esc(p[1:-1]))
        else:
            p = _esc(p)
            p = re.sub(r"\\*\\*(.+?)\\*\\*", r"<strong>\\1</strong>", p)
            p = re.sub(r"\\*(.+?)\\*", r"<em>\\1</em>", p)
            p = re.sub(r"\\[([^\\]]+)\\]\\(([^)]+)\\)", r'<a href="\\2">\\1</a>', p)
            salida.append(p)
    return "".join(salida)


def render(texto):
    bloques, lineas, i = [], texto.split("\\n"), 0
    while i < len(lineas):
        linea = lineas[i]
        if linea.strip() == "":
            i += 1
            continue
        if linea.startswith("```"):
            i += 1
            codigo = []
            while i < len(lineas) and not lineas[i].startswith("```"):
                codigo.append(lineas[i])
                i += 1
            i += 1
            bloques.append("<pre><code>%s</code></pre>" % _esc("\\n".join(codigo)))
            continue
        m = re.match(r"(#{1,3}) (.*)", linea)
        if m:
            n = len(m.group(1))
            bloques.append("<h%d>%s</h%d>" % (n, _inline(m.group(2)), n))
            i += 1
            continue
        if linea.startswith("- "):
            elementos = []
            while i < len(lineas) and lineas[i].startswith("- "):
                elementos.append("<li>%s</li>" % _inline(lineas[i][2:]))
                i += 1
            bloques.append("<ul>%s</ul>" % "".join(elementos))
            continue
        parrafo = []
        while i < len(lineas) and lineas[i].strip() != "":
            parrafo.append(lineas[i].strip())
            i += 1
        bloques.append("<p>%s</p>" % _inline(" ".join(parrafo)))
    return "\\n".join(bloques)
'''

# ---------------------------------------------------------------- agenda
AG_FECHAS = '''from datetime import datetime, timedelta

FORMATO = "%Y-%m-%d %H:%M"


def leer(texto):
    return datetime.strptime(texto, FORMATO)


def siguiente_dia_laborable(fecha):
    """Devuelve el siguiente día laborable (de lunes a viernes) posterior a la fecha dada."""
    siguiente = fecha + timedelta(days=1)
    while siguiente.weekday() > 5:
        siguiente += timedelta(days=1)
    return siguiente


def duracion_minutos(inicio, fin):
    return (fin - inicio).seconds // 60
'''
AG_EVENTOS = '''from datetime import timedelta

from agenda.fechas import duracion_minutos, leer


class Evento:
    def __init__(self, titulo, inicio, fin, etiquetas=[]):
        self.titulo = titulo
        self.inicio = leer(inicio)
        self.fin = leer(fin)
        self.etiquetas = etiquetas

    def etiquetar(self, etiqueta):
        if etiqueta not in self.etiquetas:
            self.etiquetas.append(etiqueta)

    def duracion(self):
        return duracion_minutos(self.inicio, self.fin)

    def ocurrencias_semanales(self, hasta):
        """Inicio de cada repetición semanal, desde el primer día hasta la fecha «hasta» incluida."""
        limite = leer(hasta)
        fechas, actual = [], self.inicio
        while actual < limite:
            fechas.append(actual)
            actual += timedelta(days=7)
        return fechas
'''
AG_CALENDARIO = '''class Calendario:
    def __init__(self):
        self.eventos = []

    def anadir(self, evento):
        self.eventos.append(evento)
        self.eventos.sort(key=lambda e: e.inicio)

    def conflictos(self):
        """Pares de eventos que se solapan. Dos eventos seguidos (uno acaba cuando empieza el otro) no se solapan."""
        pares = []
        for i, a in enumerate(self.eventos):
            for b in self.eventos[i + 1:]:
                if a.inicio <= b.fin and b.inicio <= a.fin:
                    pares.append((a.titulo, b.titulo))
        return pares

    def minutos_ocupados(self, etiqueta=None):
        return sum(e.duracion() for e in self.eventos if etiqueta is None or etiqueta in e.etiquetas)
'''
AG_TEST = '''import unittest

from agenda.calendario import Calendario
from agenda.eventos import Evento
from agenda.fechas import duracion_minutos, leer, siguiente_dia_laborable


class TestAgenda(unittest.TestCase):
    def test_laborable_entre_semana(self):
        self.assertEqual(siguiente_dia_laborable(leer("2026-12-01 09:00")), leer("2026-12-02 09:00"))

    def test_laborable_desde_viernes(self):
        self.assertEqual(siguiente_dia_laborable(leer("2026-12-04 09:00")), leer("2026-12-07 09:00"))

    def test_laborable_desde_sabado(self):
        self.assertEqual(siguiente_dia_laborable(leer("2026-12-05 09:00")), leer("2026-12-07 09:00"))

    def test_duracion_corta(self):
        self.assertEqual(duracion_minutos(leer("2026-12-01 09:00"), leer("2026-12-01 10:30")), 90)

    def test_duracion_de_varios_dias(self):
        self.assertEqual(Evento("Feria", "2026-12-01 09:00", "2026-12-03 09:00").duracion(), 2880)

    def test_etiquetas_independientes(self):
        a = Evento("A", "2026-12-01 09:00", "2026-12-01 10:00")
        b = Evento("B", "2026-12-01 11:00", "2026-12-01 12:00")
        a.etiquetar("trabajo")
        self.assertEqual(b.etiquetas, [])

    def test_ocurrencias_incluyen_el_limite(self):
        clase = Evento("Clase", "2026-12-01 18:00", "2026-12-01 19:00")
        self.assertEqual(clase.ocurrencias_semanales("2026-12-15 18:00"),
                         [leer("2026-12-01 18:00"), leer("2026-12-08 18:00"), leer("2026-12-15 18:00")])

    def test_eventos_seguidos_no_chocan(self):
        c = Calendario()
        c.anadir(Evento("A", "2026-12-01 09:00", "2026-12-01 10:00"))
        c.anadir(Evento("B", "2026-12-01 10:00", "2026-12-01 11:00"))
        self.assertEqual(c.conflictos(), [])

    def test_eventos_solapados(self):
        c = Calendario()
        c.anadir(Evento("B", "2026-12-01 10:00", "2026-12-01 11:00"))
        c.anadir(Evento("A", "2026-12-01 09:00", "2026-12-01 10:30"))
        self.assertEqual(c.conflictos(), [("A", "B")])

    def test_minutos_por_etiqueta(self):
        c = Calendario()
        a = Evento("A", "2026-12-01 09:00", "2026-12-01 10:00")
        b = Evento("B", "2026-12-02 09:00", "2026-12-02 09:30")
        a.etiquetar("trabajo")
        c.anadir(a)
        c.anadir(b)
        self.assertEqual(c.minutos_ocupados("trabajo"), 60)
        self.assertEqual(c.minutos_ocupados(), 90)


if __name__ == "__main__":
    unittest.main()
'''
AG_REF_FECHAS = AG_FECHAS.replace("weekday() > 5", "weekday() >= 5").replace("(fin - inicio).seconds // 60", "int((fin - inicio).total_seconds() // 60)")
AG_REF_EVENTOS = AG_EVENTOS.replace("etiquetas=[]):", "etiquetas=None):").replace("self.etiquetas = etiquetas", "self.etiquetas = list(etiquetas or [])").replace("while actual < limite", "while actual <= limite")
AG_REF_CALENDARIO = AG_CALENDARIO.replace("a.inicio <= b.fin and b.inicio <= a.fin", "a.inicio < b.fin and b.inicio < a.fin")

# ---------------------------------------------------------------- migración
MI_LEEME = '''# Migración de clientes

La carpeta datos/ tiene tres exportaciones de clientes con formatos distintos. Hay que crear migrar.py con una
función migrar(carpeta_datos, ruta_salida) que las una en un único CSV. También debe funcionar desde la terminal:
python3 migrar.py datos clientes.csv

## Salida

Un CSV separado por comas, con la cabecera nombre,email,alta y una fila por cliente.

## Reglas

1. El nombre va sin espacios sobrantes y con mayúscula inicial en cada palabra (Ana García).
2. El email va sin espacios sobrantes y en minúsculas.
3. La fecha de alta va en formato AAAA-MM-DD.
4. Se descartan los registros cuyo email no contiene una arroba.
5. Si un email aparece varias veces, se conserva solo el registro con la fecha de alta más antigua.
6. Las filas se ordenan por fecha de alta y, a igualdad de fecha, por email.
7. En clientes_extra.txt se ignoran las líneas vacías y las que empiezan por #.
'''
MI_CSV = '''Nombre;Email;Alta
ana garcía;ANA@ejemplo.com;15/03/2024
Luis Pérez ; luis@ejemplo.com ;02/11/2024
Marta Ruiz;marta.ruiz@ejemplo.com;20/12/2024
Sin Correo;sin-correo;01/01/2024
'''
MI_JSON = '''[
  {"name": "LUIS PÉREZ", "mail": "Luis@Ejemplo.com", "signup": "2025-01-10"},
  {"name": "Carla Soto", "mail": "carla@ejemplo.com", "signup": "2025-03-01"},
  {"name": "Iván Mora", "mail": "ivan@ejemplo.com", "signup": "2024-06-30"}
]
'''
MI_TXT = '''Marta Ruiz <MARTA.RUIZ@ejemplo.com> | 2024-10-05
Pablo Gil <pablo@ejemplo.com> | 2025-05-10
# comentario que se ignora

Roto <roto-ejemplo.com> | 2025-06-01
'''
MI_TEST = '''import csv
import os
import subprocess
import sys
import tempfile
import unittest

from migrar import migrar

AQUI = os.path.dirname(os.path.abspath(__file__))
ESPERADO = [
    ["nombre", "email", "alta"],
    ["Ana García", "ana@ejemplo.com", "2024-03-15"],
    ["Iván Mora", "ivan@ejemplo.com", "2024-06-30"],
    ["Marta Ruiz", "marta.ruiz@ejemplo.com", "2024-10-05"],
    ["Luis Pérez", "luis@ejemplo.com", "2024-11-02"],
    ["Carla Soto", "carla@ejemplo.com", "2025-03-01"],
    ["Pablo Gil", "pablo@ejemplo.com", "2025-05-10"],
]


def leer(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return [fila for fila in csv.reader(f) if fila]


class TestMigrar(unittest.TestCase):
    def test_funcion(self):
        with tempfile.TemporaryDirectory() as d:
            salida = os.path.join(d, "clientes.csv")
            migrar(os.path.join(AQUI, "datos"), salida)
            self.assertEqual(leer(salida), ESPERADO)

    def test_linea_de_comandos(self):
        with tempfile.TemporaryDirectory() as d:
            salida = os.path.join(d, "clientes.csv")
            subprocess.run([sys.executable, os.path.join(AQUI, "migrar.py"), os.path.join(AQUI, "datos"), salida], check=True, cwd=AQUI)
            self.assertEqual(leer(salida), ESPERADO)


if __name__ == "__main__":
    unittest.main()
'''
MI_REF = '''import csv
import json
import os
import re
import sys
from datetime import datetime


def _fila(nombre, email, alta):
    email = email.strip().lower()
    if "@" not in email:
        return None
    return {"nombre": nombre.strip().title(), "email": email, "alta": alta}


def migrar(carpeta, salida):
    filas = []
    with open(os.path.join(carpeta, "clientes_2024.csv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            filas.append(_fila(r["Nombre"], r["Email"], datetime.strptime(r["Alta"].strip(), "%d/%m/%Y").strftime("%Y-%m-%d")))
    with open(os.path.join(carpeta, "clientes_2025.json"), encoding="utf-8") as f:
        for r in json.load(f):
            filas.append(_fila(r["name"], r["mail"], r["signup"]))
    with open(os.path.join(carpeta, "clientes_extra.txt"), encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            m = re.match(r"(.+?)\\s*<([^>]*)>\\s*\\|\\s*(\\S+)", linea)
            if m:
                filas.append(_fila(m.group(1), m.group(2), m.group(3)))
    mejores = {}
    for fila in filter(None, filas):
        if fila["email"] not in mejores or fila["alta"] < mejores[fila["email"]]["alta"]:
            mejores[fila["email"]] = fila
    with open(salida, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nombre", "email", "alta"])
        for x in sorted(mejores.values(), key=lambda x: (x["alta"], x["email"])):
            w.writerow([x["nombre"], x["email"], x["alta"]])


if __name__ == "__main__":
    migrar(sys.argv[1], sys.argv[2])
'''

TAREAS_DIFICILES = [
    {"id": "markdown", "archivos": {"LEEME.md": MD_LEEME}, "tests": {"test_md.py": MD_TEST}, "referencia": {"md.py": MD_REF},
     "enunciado": "Crea md.py siguiendo la especificación de LEEME.md. Los tests están en test_md.py." + FIN},
    {"id": "agenda", "archivos": {"agenda/__init__.py": "", "agenda/fechas.py": AG_FECHAS, "agenda/eventos.py": AG_EVENTOS, "agenda/calendario.py": AG_CALENDARIO},
     "tests": {"test_agenda.py": AG_TEST},
     "referencia": {"agenda/fechas.py": AG_REF_FECHAS, "agenda/eventos.py": AG_REF_EVENTOS, "agenda/calendario.py": AG_REF_CALENDARIO},
     "enunciado": "Varios tests de test_agenda.py fallan. Encuentra y corrige los errores del paquete agenda." + FIN},
    {"id": "migracion", "archivos": {"LEEME.md": MI_LEEME, "datos/clientes_2024.csv": MI_CSV, "datos/clientes_2025.json": MI_JSON, "datos/clientes_extra.txt": MI_TXT},
     "tests": {"test_migrar.py": MI_TEST}, "referencia": {"migrar.py": MI_REF},
     "enunciado": "Lee LEEME.md y crea migrar.py según sus reglas. Los tests están en test_migrar.py." + FIN},
]
