# Qwen4 local en un Mac de 24 GB

Setup probado para usar **Qwen4-35B-A3B** como modelo local de programación en un MacBook Pro M4 Pro de 24 GB:
cuantización [Ora 3.5bpw](https://huggingface.co/oracomputing/Qwen4-35B-A3B-Ora-GGUF) servida con
[Splash 1.9.0](https://github.com/incoai/splash), con llama.cpp como respaldo y una app para la barra de menús.

Sirve una API compatible con OpenAI en `http://127.0.0.1:8091/v1`, modelo `qwen4`, con visión y herramientas.

El perfil de uso diario reserva hasta **15 GiB para Metal**, admite dos solicitudes simultáneas y usa
**256K de contexto** con razonamiento High. Tras cinco minutos sin actividad, Splash libera los pesos
y vuelve a cargarlos en la siguiente petición.

| Prueba en un M4 Pro de 24 GB | Resultado |
|---|---|
| Arranque con los pesos instalados | 9,1 s |
| Lectura en frío de 2.506 tokens | 696 tok/s |
| Primer token al reutilizar 2.496 tokens | 0,10 s |
| Generación en seis respuestas cortas | 113 tok/s de mediana |
| Generación en cuatro turnos con herramientas | 85 tok/s de media |
| Lectura de una captura de pantalla | 4,9 s |
| Disco | Unos 30 GB más la caché de prefijos, hasta 32 GiB por caché |

[Comparativa de 13 a 16 GiB y método de prueba](docs/splash-m4.md) · [Mediciones anteriores](docs/medidas.md).
Una pasada por perfil. La prueba a 16 GiB se interrumpió por presión de memoria antes de completar el arranque.

## Empezar

```sh
bash instalar.sh --solo-comprobar     # requisitos: Apple silicon M3+, macOS 26.4+, 24 GB, 45 GiB libres
bash instalar.sh                      # baja y comprueba todo (30 GB); añade --con-llama y --con-app si quieres
SINCRONIZAR=0 bash ~/models/splash/servir-splash.sh
python3 ~/models/verificar.py         # en otra terminal
```

Si vas a pedirle a un agente que lo monte, dale `AGENTS.md`: tiene los pasos, las reglas y los motivos de cada ajuste.

## Actualizar una instalación anterior

Con el servidor parado, ejecuta `bash instalar.sh` desde la copia actualizada del repositorio. El instalador
verifica los pesos que ya tienes y conserva los scripts distintos con el sufijo `.antes-instalar`.
Para recompilar el menú usa `--con-app`. La app conserva tus preferencias. Selecciona Splash, 256K y High
para usar el perfil medido. Al cambiar de versión puede crearse una nueva caché de prefijos.

Si necesitas más margen para otras aplicaciones, arranca con `MEM=13G bash ~/models/splash/servir-splash.sh`.
El cambio solo se aplica a esa sesión. Los [ejemplos de clientes](clientes/README.md) usan 256K.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `AGENTS.md` | Guía paso a paso para un agente |
| `instalar.sh`, `verificar.py` | Instalación con huellas SHA-256 y comprobación de texto, herramienta e imagen |
| `scripts/` | Arranque con Splash, respaldo con llama.cpp, ajuste del contexto en los clientes, compilación de llama.cpp y limpieza de la caché de prefijos |
| `app-menu/` | App de la barra de menús (SwiftUI): estado, modelo, motor, contexto y razonamiento |
| `clientes/` | Cómo conectarlo a pi, OpenCode, Codex, DeepSeek Harness, Freehand y T3 Code |
| `docs/` | Medidas, el benchmark nocturno (16 configuraciones y cuatro harness), problemas conocidos y la alternativa con ISTA IQ3_XXS |
| `benchmarks/` | El harness de los benchmarks y los datos brutos, para repetirlos |

![App de la barra de menús](docs/app.png)

## Licencia

Los scripts y la documentación de este repositorio se publican con licencia [MIT](LICENSE).

El instalador descarga software y pesos de otros, cada uno con su licencia:
Splash (Apache 2.0), llama.cpp (MIT), Qwen4-35B-A3B y sus cuantizaciones de Ora, ISTA-DASLab y Unsloth (Apache 2.0).
