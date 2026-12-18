# Benchmarks

Lo que produjo las tablas de `docs/benchmark-nocturno.md`: el harness y los datos brutos.

La [comparativa de memoria del 18 de diciembre](../docs/splash-m4.md) usa un protocolo corto propio.
En [perfiles.json](datos/2026-12-18/perfiles.json), `182-15-2` indica Splash 1.8.2, 15 GiB y dos solicitudes
simultáneas permitidas. Las memorias están en GiB y los tiempos en segundos. Se han omitido los textos de salida.

## Batería canónica

Para comparar versiones de Splash u otros cambios, usa siempre esta batería, no scripts sueltos:

```sh
# Splash 1.8.2 en su carpeta, etiqueta 1.8.2, 96K, esfuerzo high (por defecto):
bash benchmarks/pasar.sh ~/models/splash/splash-1.8.2-arm64-macos26 1.8.2
# Con otro contexto o esfuerzo, pásalos como 3.º y 4.º argumento. RAPIDO=1 comprueba lectura, tres generaciones y visión.
python3 benchmarks/comparar.py benchmarks/resultados/bateria-1.8.1-*.json benchmarks/resultados/bateria-1.8.2-*.json
```

- `pasar.sh` arranca la versión indicada en el puerto 8094 con el perfil actual (15 GiB, dos solicitudes, descarga tras 5 min, KV nvfp4, DFlash2,
  caché de prefijos vacía en un directorio temporal). Comprueba los puertos 8091 y 8094 y solo detiene su propio servidor.
  Para reproducir los límites anteriores, usa `MEM=16G CONCURRENCIA=4 INACTIVIDAD=10m` antes de la orden y
  añade `65536 high` al final. Para comparar versiones, usa los mismos parámetros y el mismo corpus en ambas.
- `bateria.py` hace siempre lo mismo, en este orden: lectura en frío de ~3.400 y ~40.000 tokens, 60 respuestas
  cortas con tope de 600 tokens, el banco de 12 tareas sin truncar cada paso a 4.096 (tope canónico: 16.384,
  `BENCH_STEP_CAP`), la sesión de agente de 25 turnos, una imagen generada con dos colores y muestreo de
  GPU/swap durante todo el proceso. Guarda un JSON con la versión, el contexto y el esfuerzo usados (`suite`:
  `qwen4-bateria-1`), para que dos resultados sean comparables.
- El resultado de una validación rápida contra Splash 1.8.0 quedó fuera del repositorio (`resultados/` está en el
  .gitignore): lectura 742 tok/s, generación 121 tok/s de mediana, visión correcta.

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
