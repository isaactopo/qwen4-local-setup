> Nota: este documento se escribió en el equipo original al retirar ISTA IQ3_XXS. Describe cómo montar esa
> cuantización en lugar de Ora. Las rutas de «copias» que menciona son de aquel equipo y no están en este repositorio.

# ISTA IQ3_XXS: cómo volver a instalarlo y dejarlo igual

Escrito el 10 de diciembre de 2026, al retirar ISTA y dejar Ora 3.5bpw como modelo principal. ISTA fue el modelo de
trabajo del 8 al 10 de diciembre. Con este documento se puede volver a montar exactamente lo mismo.

- Copia de los scripts y configuraciones de ese día: `~/models/copias/antes-retirar-ista-20261210/`.
- Medidas de ISTA: `resultados/RESUMEN-ista-iq3xxs.md` (llama.cpp), `RESUMEN-splash.md` y `RESUMEN-ora.md` (Splash).

## 0. Estado: borrado el 11 de diciembre de 2026 (madrugada)

ISTA ya no está en este Mac. Se borraron el troncal, la tabla n-gram, su enlace, `README.md`, `tensor-allocation/`, la
carpeta `~/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO` (con los dos proyectores, que eran duplicados) y su caché de
prefijos de Splash. Para volver hay que seguir las secciones 1 a 4: descargar unos 56,5 GB y copiar los proyectores.

Lo que **sí se conservó** para poder volver:

- `~/models/descargar-ista.sh`: baja de la revisión fija y comprueba las huellas.
- `~/models/servir-qwen4.sh` (llama.cpp con ISTA, sin tocar) y `~/models/bin/llama-b13033/llama-server`.
- `~/models/splash/servir-splash.sh`, que acepta `MODELO=ista`, y la app, que vuelve a mostrar la opción sola.
- Los dos proyectores de visión, en `~/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw/` (misma huella).
- El borrador DFlash2 de Splash, que es común con Ora.
- `~/models/copias/antes-retirar-ista-20261210/`: scripts, app y configuraciones de los clientes de ese día, y la
  documentación de ISTA (`README.md` y `tensor-allocation/`).

El 11 de diciembre se comprobó que el troncal y la tabla siguen publicados en esa revisión, con el mismo tamaño y la
misma huella.

## 1. Archivos

Todos son públicos y se pueden volver a descargar; ninguno es local ni de origen dudoso. Las huellas se calcularon
sobre los archivos de este Mac el 10 de diciembre y coinciden con las que publica Hugging Face para esas revisiones.

Carpeta de destino: `~/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO`.

| Archivo (ruta dentro de la carpeta) | Bytes | SHA-256 | Origen |
|---|---|---|---|
| `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` (troncal, con la capa MTP del 7 de diciembre) | 15.537.914.144 | `6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033` | ISTA |
| `ngram/Qwen4-35B-A3B-ngram-BF16.gguf` (tabla n-gram) | 40.960.917.696 | `7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49` | ISTA |
| `mmproj-Qwen4-35B-A3B-BF16.gguf` (visión) | 902.822.048 | `93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a` | ISTA |
| `mmproj-F16.gguf` (visión en la CPU, solo llama.cpp por encima de 64K) | 899.283.200 | `3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6` | Unsloth |
| `README.md` y `tensor-allocation/*.txt` (documentación, no hacen falta para servir) | 19.211 y unos 30.000 | – | ISTA |

- **ISTA:** [ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF),
  revisión `44ffdcf79f095f919c39039aec829d7591813fe9`. Cada archivo:
  `https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/44ffdcf79f095f919c39039aec829d7591813fe9/<ruta>`.
- **Unsloth:** [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), revisión
  `85a51187d937d87d799be9a10fa30732ee31432c`, archivo `mmproj-F16.gguf`.
- **Enlace simbólico:** `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf` → `ngram/Qwen4-35B-A3B-ngram-BF16.gguf`.
  llama.cpp y Splash esperan la tabla con ese nombre junto al troncal.
- **Los dos proyectores de visión no se pierden al retirar ISTA:** hay copias idénticas (misma huella) en
  `~/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw/`, que son las que usa Ora. Para reinstalar ISTA basta con copiarlas de ahí.

### Descargar de nuevo (57,4 GB; con los proyectores copiados de Ora, 56,5 GB)

```sh
cd ~/models
bash descargar-ista.sh Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf ngram/Qwen4-35B-A3B-ngram-BF16.gguf \
  mmproj-Qwen4-35B-A3B-BF16.gguf            # baja de la revisión fija y comprueba cada SHA-256
G=gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO
cp -p gguf/Qwen4-35B-A3B-Ora-3.5bpw/mmproj-F16.gguf $G/     # o bajarlo de Unsloth, de la revisión de arriba
ln -s $PWD/$G/ngram/Qwen4-35B-A3B-ngram-BF16.gguf $G/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf
shasum -a 256 $G/*.gguf $G/ngram/*.gguf     # comparar con la tabla
```

`descargar-ista.sh` está en `~/models` y en la carpeta de copias. Si la revisión dejara de existir, la huella de la
tabla sirve para saber si lo que se baje es el mismo archivo.

## 2. Motores, versiones y ajustes

| | Splash | llama.cpp |
|---|---|---|
| Versión | 1.8.0, `~/models/splash/splash-1.8.0-arm64-macos26` (`.tar.gz`: SHA-256 `b7c16546f663a8ba40270951248db0ee7c72ec482f644fa574cac30e80a9255a`, de [incoai/splash](https://github.com/incoai/splash/releases/tag/1.8.0)) | build 13033, commit `d27064223`, `~/models/bin/llama-b13033/llama-server` (SHA-256 `59f27a16b2fd510c170d39e049bffe9e4147180937406ae619779dcbb98627af`; se recompila con `bash ~/models/compilar-llama.sh b13033`) |
| Script | `~/models/splash/servir-splash.sh` con `MODELO=ista` | `~/models/servir-qwen4.sh` (no se ha tocado) |
| Puerto y nombre | 8091, `qwen4` | 8091, `qwen4` |
| Extra | Borrador [incoai/Qwen4-35B-A3B-DFlash2](https://huggingface.co/incoai/Qwen4-35B-A3B-DFlash2), revisión `c5a9152602aa9af9165e518f1df3aa09688217fe`, en `~/models/splash/hf` (`model.safetensors`, 790.326.328 bytes, `9b707b7f542bedc150929ccaa303f1d9a86214d9ea8dabdb24f09189373881a1`). Lo comparte con Ora | Ninguno: la capa MTP va dentro del troncal |

### Splash: orden completa

```sh
export SPLASH_DATA_DIR=~/models/splash/data HF_HUB_CACHE=~/models/splash/hf HF_HUB_DISABLE_TELEMETRY=1
G=~/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO
~/models/splash/splash serve --model ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF:IQ3_XXS \
  --model-dir $G/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
  --served-model-name qwen4 --served-model-name qwen4-splash --announce-served-name --port 8091 \
  --max-memory 16G --max-context 64K --kv-format nvfp4 \
  --persistent-cache --cache-dir ~/models/splash/prefix-cache \
  --sampling-default temperature=0.6 --sampling-default top_p=0.95 --sampling-default top_k=20 \
  --default-reasoning-effort high \
  --mmproj $G/mmproj-Qwen4-35B-A3B-BF16.gguf
```

- 128K: `--max-context 128K`. Sin razonar: `--reasoning-effort none` en lugar de `--default-reasoning-effort high`.
- Ajustes efectivos medidos el 10 de diciembre con 16 GB: 62–63 % de los expertos en memoria (6.418–6.452 de
  10.240), tabla n-gram leída del SSD con una caché de filas de 595 MiB, pesos `original`, KV `nvfp4`, estados en
  caché `int8`, activaciones `bf16`. GPU: 14,3–14,5 GB en reposo y 14,9–15,2 GB de máximo.
- Rendimiento: lectura en frío de 668–734 tok/s, generación de 63–94 tok/s, imagen en 4,6–4,7 s.

### llama.cpp: orden completa (lo que ejecuta `servir-qwen4.sh` sin variables)

```sh
G=~/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO
~/models/bin/llama-b13033/llama-server \
  --model $G/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
  --ple $G/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf --lazy-mode on \
  --ctx-size 65536 --cache-type-k q4_0 --cache-type-v q4_0 --flash-attn on --gpu-layers all --parallel 1 \
  --cache-ram 2048 --ubatch-size 512 --fit off --temp 0.6 --top-p 0.95 --top-k 20 \
  --alias qwen4 --host 127.0.0.1 --port 8091 \
  --chat-template-kwargs '{"reasoning_effort":"high"}' \
  --spec-type draft-mtp --spec-draft-n-max 2 \
  --mmproj $G/mmproj-Qwen4-35B-A3B-BF16.gguf --mmproj-offload --image-max-tokens 1024
```

- Por encima de 64K: `--ctx-size 131072` y la visión en la CPU, `--mmproj $G/mmproj-F16.gguf --no-mmproj-offload`.
- Sin razonar: `--reasoning off` en lugar de `--chat-template-kwargs`. Sesiones largas: `--cache-ram 4096`.
- Rendimiento a 64K: lectura de 397–430 tok/s, generación de 52–57 tok/s, imagen en 8 s, GPU máxima de 16,9 GB.

## 3. Clientes y app

- **Clientes:** nada es específico de ISTA. Proveedor `llamacpp`, modelo `qwen4`, `http://127.0.0.1:8091/v1`, sin
  clave. Sus archivos del 10 de diciembre están en la carpeta de copias, en `clientes/`.
- **App de la barra de menús:** la opción «ISTA IQ3_XXS» del selector «Model» aparece sola cuando existe
  `~/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. No hay que recompilar:
  basta con reinstalar los archivos y volver a abrir el panel. Con ISTA elegido, el motor Splash usa
  `servir-splash.sh` con `MODELO=ista` y el motor llama.cpp usa `servir-qwen4.sh`.
- **Sin la app:** `MODELO=ista bash ~/models/splash/servir-splash.sh` o `bash ~/models/servir-qwen4.sh`.
- **Para que vuelva a ser el modelo por defecto:** en `servir-splash.sh`, cambiar `${MODELO:-ora}` por
  `${MODELO:-ista}`; en la app, elegirlo (lo recuerda).

## 4. Comprobar que funciona tras reinstalar

Con un solo servidor arrancado en el 8091 (Splash o llama.cpp):

```sh
# Texto: debe responder y decir qué modelo anuncia (qwen4)
curl -s http://127.0.0.1:8091/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"qwen4","max_tokens":200,"messages":[{"role":"user","content":"Di hola en una frase."}]}'
# Qué está cargado de verdad
~/Applications/Qwen4.app/Contents/MacOS/Qwen4 --estado      # debe decir modelo=ista
# Visión: debe transcribir «Cada proyecto, una nueva forma.» y el botón «Explorar la base»
python3 ~/models/probar-vision.py ~/models/resultados/qwen4-iq2m-captura.png 8091 /tmp/vision-ista.json
# Banco de 12 tareas (referencia: 12/12)
cd ~/models && ETIQUETA=ista-reinstalado python3 bench.py --modelo qwen4 --puerto 8091 --contexto 65536 --tokens 18000 --tareas 2 --nivel facil
```

En el registro de Splash debe aparecer `Ready · ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF:IQ3_XXS`; en el de llama.cpp,
`loaded multimodal model` y `listening on http://127.0.0.1:8091`.
