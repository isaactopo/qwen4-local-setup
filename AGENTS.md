# Guía para agentes: montar Qwen4 local en un Mac de 24 GB

Este repositorio reproduce un setup concreto y probado: **Qwen4-35B-A3B, cuantización Ora 3.5bpw, servido con Splash
1.8.0** en un MacBook Pro M4 Pro de 24 GB con macOS 27.2, con llama.cpp como respaldo. Todo se sirve en
`http://127.0.0.1:8091/v1` con el nombre de modelo `qwen4`, compatible con la API de OpenAI.

Está pensado para un equipo **igual o parecido**: Apple silicon M3 o posterior, 24 GB de memoria, macOS 26.4 o
posterior y unos 45 GiB libres. Con otra memoria hay que cambiar los ajustes (ver «Si el equipo no es igual»).

## Reglas

- No uses `sudo`. Nada de este setup lo necesita. No cambies `iogpu.wired_limit_mb`.
- No borres ni sobrescribas nada de la persona sin preguntar. `instalar.sh` guarda una copia `.antes-instalar` de
  cualquier script que vaya a sustituir; haz lo mismo con las configuraciones de los clientes.
- Solo cabe un servidor en memoria. Antes de arrancar, mira si hay algo en el puerto 8091 y no pares un servidor que
  esté atendiendo una petición.
- Di lo que has comprobado y lo que no. Las cifras de `docs/medidas.md` son de un equipo concreto y de pocas pasadas.
- Las descargas llevan su revisión y su SHA-256 en `instalar.sh` (Splash, los pesos, los proyectores y el borrador).
  Si una huella no coincide, para: no sigas con un archivo distinto.

## Pasos

1. **Requisitos.** `bash instalar.sh --solo-comprobar`. Si falla algo, explícaselo a la persona y no instales nada.
2. **Instalar.** `bash instalar.sh` baja Splash (115 MB), el borrador DFlash2 (754 MB), los pesos de Ora (27 GB) y
   los dos proyectores de visión (1,8 GB), todo a `~/models`, y copia los scripts. Tarda lo que tarde la descarga.
   - `--con-llama` compila además llama.cpp b13045 para el respaldo (necesita `git`, `cmake` y `ninja`).
   - `--con-app` compila la app de la barra de menús (necesita `swiftc`, es decir, Xcode).
3. **Liberar memoria.** Splash necesita unos 17,5 GB disponibles para arrancar: 15,4 GB del modelo y 2 GB que reserva
   para macOS. Cierra navegadores y aplicaciones pesadas. `memory_pressure | tail -1` debe dar más de un 75 % libre.
4. **Arrancar.** `SINCRONIZAR=0 bash ~/models/splash/servir-splash.sh` en una terminal. Está listo cuando imprime
   `Ready · oracomputing/Qwen4-35B-A3B-Ora-GGUF:3.5bpw`. La primera vez tarda algo más, porque calcula las huellas de
   los pesos. `SINCRONIZAR=0` evita que toque las configuraciones de los clientes antes de que existan.
5. **Verificar.** `python3 ~/models/verificar.py` debe dar BIEN en texto, herramienta e imagen.
6. **Clientes.** Añade el proveedor a los clientes que use la persona, siguiendo `clientes/README.md`. Después, quita
   `SINCRONIZAR=0`: al arrancar, `ajustar-contexto.py` pondrá en cada cliente el contexto real del servidor.
7. **Respaldo (opcional).** Con Splash parado: `bash ~/models/servir-qwen4-ora.sh` y otra vez `verificar.py`.

## Uso diario

```sh
bash ~/models/splash/servir-splash.sh                 # 64K de contexto
CTX=128K bash ~/models/splash/servir-splash.sh        # 128K: usa la misma memoria
ESFUERZO=off bash ~/models/splash/servir-splash.sh    # sin razonar, se pida lo que se pida (también low y xhigh)
VISION=0 bash ~/models/splash/servir-splash.sh        # sin imágenes
bash ~/models/splash/servir-splash.sh parar
bash ~/models/servir-qwen4-ora.sh                     # respaldo con llama.cpp; mismas variables, más CRAM=4096
```

En segundo plano: `nohup bash ~/models/splash/servir-splash.sh > ~/models/splash/splash.log 2>&1 < /dev/null &`.
La app de la barra de menús (`app-menu/`) hace lo mismo con botones y muestra el estado.

## Qué hay en ~/models después de instalar

| Ruta | Qué es |
|---|---|
| `splash/splash-1.8.0-arm64-macos26/` | El runtime de Splash |
| `splash/splash` y `splash/servir-splash.sh` | Lanzador (fija dónde escribe Splash) y script de arranque |
| `splash/hf/`, `splash/data/`, `splash/prefix-cache/` | Borrador, enlaces a los pesos y caché de prefijos (hasta 32 GB) |
| `gguf/Qwen4-35B-A3B-Ora-3.5bpw/` | Los dos archivos del modelo y los dos proyectores de visión |
| `servir-qwen4-ora.sh`, `bin/llama-b13045/` | Respaldo con llama.cpp |
| `ajustar-contexto.py` | Escribe el contexto real del servidor en pi, OpenCode, Freehand, DeepSeek Harness y Codex |
| `despejar-mac.sh` | Cierra aplicaciones antes de arrancar. **Sus listas son de otro equipo: revísalas antes de usarlo** |
| `verificar.py` | Las tres comprobaciones |

Fuera de `~/models`, Splash solo escribe `~/Library/Application Support/Splash` (registros de servidores, unos KB).

## Ajustes del servidor y por qué

| Ajuste | Valor | Motivo |
|---|---|---|
| `--max-memory` | 16G | El límite de Metal de un Mac de 24 GB es de unos 17,8 GB. Con 16 GB queda en memoria el 67 % de los expertos y el resto se lee del SSD |
| `--max-context` | 64K o 128K | Los dos usan la misma memoria; el KV de las peticiones largas va al SSD |
| `--kv-format` | nvfp4 | KV de 4 bits, el formato con el que se entrenó Qwen4 |
| `--persistent-cache` | activada | Las conversaciones se retoman en 0,1–0,3 s, también tras reiniciar el servidor |
| Muestreo | temperatura 0,6, top-p 0,95, top-k 20 | El que mejor fue en pruebas; Splash usaría temperatura 1,0 |
| Razonamiento | high por defecto | Los clientes pueden pedir off, low, high o xhigh |
| `--served-model-name` | `qwen4` | Mismo nombre con Splash y con llama.cpp: los clientes tienen una sola entrada |

## Si el equipo no es igual

- **Más de 24 GB:** sube `MEM` (por ejemplo `MEM=24G` con 36 GB). Más expertos en memoria es más velocidad.
- **Menos de 24 GB:** no está probado. Ora publica una variante de 2.6bpw (11,9 GB) que no se ha medido aquí.
- **macOS anterior a 26.4 o un Mac con M1/M2:** Splash no funciona. Queda llama.cpp (`servir-qwen4-ora.sh`), más
  lento: unos 400 tok/s de lectura frente a 700.
- **Rutas:** todo asume `~/models`. Los scripts usan `$HOME`, pero la app lleva esa carpeta fija en su código.

## Problemas frecuentes

Ver `docs/problemas.md`. El más habitual: Splash dice `not enough free memory to start` porque otro proceso ocupa la
memoria; `top -l 1 -o mem -n 8` dice cuál.
