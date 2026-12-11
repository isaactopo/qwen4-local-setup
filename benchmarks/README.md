# Benchmarks

Lo que produjo las tablas de `docs/benchmark-nocturno.md`: el harness y los datos brutos.

## Archivos

| Archivo | Qué hace |
|---|---|
| `bench_noche.py` | Orquesta la batería: reinicia el servidor en cada configuración de contexto y razonamiento, lanza las pruebas y guarda cada resultado al momento |
| `resumir.py` | Convierte `resultados.jsonl` en las tablas |
| `bench.py`, `tareas.py`, `tareas_dificiles.py` | El banco de 12 tareas con herramientas: seis fáciles y seis difíciles, con pruebas que deciden si están resueltas |
| `probar-agente.py` | La sesión simulada de 25 turnos con 12 herramientas y una petición aparte cada 6 turnos |
| `corpus.py` | De dónde sale el texto de relleno |
| `datos/2026-12-11/resultados.jsonl` | Los 354 resultados de la batería del 11 de diciembre de 2026 |
| `datos/2026-12-11/registros-splash/` | El registro de Splash de cada configuración y el progreso de la batería |

## Repetirla

Con el setup instalado (`../instalar.sh`), los harness que quieras medir configurados (`../clientes/README.md`) y nada
más usando el servidor. **La batería para y arranca el servidor del puerto 8091 muchas veces** y cambia el contexto
de los clientes en cada arranque; al terminar lo deja a 128K y high.

```sh
cd benchmarks
python3 bench_noche.py --configs 65536:low --rapido --salida /tmp/ensayo    # ensayo de unos 7 minutos
nohup python3 bench_noche.py --salida ~/models/resultados/noche > noche.log 2>&1 &   # completa: unas 4 horas
python3 resumir.py ~/models/resultados/noche
```

- `--configs 131072:high,65536:off` elige configuraciones; `--sin-harness` omite pi, Freehand, OpenCode y Codex.
- Los harness que no estén instalados salen como fallo de lanzamiento, no paran la batería.

## Corpus

Las pruebas de lectura, el prompt del banco y la sesión de 25 turnos necesitan mucho texto técnico. Por defecto se
usa la documentación de llama.cpp, si su código está en `~/models/src/` (lo deja `instalar.sh --con-llama`). Con
`BENCH_CORPUS=/ruta` se usa cualquier carpeta con archivos `.md` o `.txt`.

**Los resultados publicados se hicieron con otro corpus:** documentación privada de un proyecto, que no está en este
repositorio, junto con la de llama.cpp. Al repetir con otro texto, los recuentos de tokens y los tiempos de lectura
cambiarán algo; las tasas (tokens por segundo) y las tareas con comprobación objetiva son comparables.

## Qué se ha cambiado en los datos brutos

Para publicarlos se ha sustituido la ruta de la carpeta personal por `~` y se han quitado los campos de texto libre
que citaban el corpus privado: las respuestas de las pruebas de lectura (se conserva si acertaron). Las cifras no se
han tocado.

## Límites conocidos

- Una pasada por configuración.
- La versión del harness de este repositorio se generalizó después de la batería (corpus configurable, rutas
  relativas). Se ha comprobado que compila y que construye los prompts, pero **no se ha vuelto a ejecutar entera**.
- El dato escondido de la prueba de lectura es ficticio, pero tiene forma de credencial («el código del armario de
  la sala de servidores»), y el modelo a veces se niega a repetirlo. Para medir solo la lectura conviene cambiarlo
  por un dato neutro (`AGUJA` en `bench_noche.py`).
- `bench.py` limita cada paso a 4.096 tokens de salida, lo que trunca las respuestas con razonamiento xhigh.
