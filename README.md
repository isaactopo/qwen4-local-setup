# Qwen4 local en un Mac de 24 GB

Setup probado para usar **Qwen4-35B-A3B** como modelo local de programación en un MacBook Pro M4 Pro de 24 GB:
cuantización [Ora 3.5bpw](https://huggingface.co/oracomputing/Qwen4-35B-A3B-Ora-GGUF) servida con
[Splash 1.8.0](https://github.com/incoai/splash), con llama.cpp como respaldo y una app para la barra de menús.

Sirve una API compatible con OpenAI en `http://127.0.0.1:8091/v1`, modelo `qwen4`, con visión y herramientas.

| | Medido en un M4 Pro de 24 GB |
|---|---|
| Lectura del prompt | 690–730 tok/s en frío; 0,1–0,3 s si la conversación está en caché |
| Generación | 67–90 tok/s |
| Imagen | 4–5 s |
| Contexto | 64K o 128K, con la misma memoria |
| Memoria | Unos 15,5 GB de GPU; necesita 17,5 GB disponibles para arrancar |
| Disco | Unos 30 GB, más la caché de prefijos (hasta 32 GB) |

## Empezar

```sh
bash instalar.sh --solo-comprobar     # requisitos: Apple silicon M3+, macOS 26.4+, 24 GB, 45 GiB libres
bash instalar.sh                      # baja y comprueba todo (30 GB); añade --con-llama y --con-app si quieres
SINCRONIZAR=0 bash ~/models/splash/servir-splash.sh
python3 ~/models/verificar.py         # en otra terminal
```

Si vas a pedirle a un agente que lo monte, dale `AGENTS.md`: tiene los pasos, las reglas y los motivos de cada ajuste.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `AGENTS.md` | Guía paso a paso para un agente |
| `instalar.sh`, `verificar.py` | Instalación con huellas SHA-256 y comprobación de texto, herramienta e imagen |
| `scripts/` | Arranque con Splash, respaldo con llama.cpp, ajuste del contexto en los clientes y compilación de llama.cpp |
| `app-menu/` | App de la barra de menús (SwiftUI): estado, modelo, motor, contexto y razonamiento |
| `clientes/` | Cómo conectarlo a pi, OpenCode, Codex, DeepSeek Harness, Freehand y T3 Code |
| `docs/` | Medidas, el benchmark nocturno (16 configuraciones y cuatro harness), problemas conocidos y la alternativa con ISTA IQ3_XXS |
| `benchmarks/` | El harness de los benchmarks y los datos brutos, para repetirlos |

![App de la barra de menús](docs/app.png)

## Licencia

Los scripts y la documentación de este repositorio se publican con licencia [MIT](LICENSE).

El instalador descarga software y pesos de otros, cada uno con su licencia:
Splash (Apache 2.0), llama.cpp (MIT), Qwen4-35B-A3B y sus cuantizaciones de Ora, ISTA-DASLab y Unsloth (Apache 2.0).
