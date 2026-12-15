#!/bin/bash
# Batería canónica: arranca una versión de Splash en el puerto 8094 con los ajustes de siempre y caché vacía,
# pasa benchmarks/bateria.py y para el servidor. No toca el servidor de diario (8091) ni sus scripts.
#
# Uso: bash benchmarks/pasar.sh <carpeta-de-splash> <etiqueta> [ctx] [esfuerzo]
#   bash benchmarks/pasar.sh ~/models/splash/splash-1.8.2-arm64-macos26 1.8.2 65536 high
#   RAPIDO=1 bash benchmarks/pasar.sh <carpeta> <etiqueta>      # solo humo: lectura corta, 3 generaciones, visión
set -euo pipefail
DIR_SPLASH="${1:?falta la carpeta de Splash}"; ETIQUETA="${2:?falta la etiqueta de versión}"
CTX="${3:-65536}"; ESFUERZO="${4:-high}"; PUERTO=8094
AQUI="$(cd "$(dirname "$0")" && pwd)"; G="$HOME/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw"
T="$(mktemp -d)"; mkdir -p "$T/data" "$T/prefix-cache"; LOG="$T/servidor.log"
SALIDA="$AQUI/resultados/bateria-$ETIQUETA-$(date +%Y%m%d).json"; mkdir -p "$(dirname "$SALIDA")"
PID=""
parar() {
  [ -n "$PID" ] && kill -INT "$PID" 2>/dev/null
  Q=$(lsof -nP -iTCP:$PUERTO -sTCP:LISTEN -t 2>/dev/null | head -1)
  [ -n "$Q" ] && kill -INT "$Q" 2>/dev/null; sleep 3; [ -n "$Q" ] && kill "$Q" 2>/dev/null
  rm -rf "$T"
}
trap parar EXIT INT TERM
if [ -n "$(lsof -nP -iTCP:8091 -sTCP:LISTEN -t 2>/dev/null)" ]; then echo "Hay un servidor en el 8091 y no cabe otro modelo: páralo primero." >&2; exit 1; fi
export SPLASH_DATA_DIR="$T/data" HF_HUB_CACHE="$HOME/models/splash/hf" HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
args=(serve --model oracomputing/Qwen4-35B-A3B-Ora-GGUF:3.5bpw
  --model-dir "$G/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf"
  --served-model-name prueba --announce-served-name --port "$PUERTO"
  --max-memory 16G --max-context "$CTX" --kv-format nvfp4
  --persistent-cache --cache-dir "$T/prefix-cache"
  --sampling-default temperature=0.6 --sampling-default top_p=0.95 --sampling-default top_k=20
  --default-reasoning-effort "$ESFUERZO"
  --mmproj "$G/mmproj-Qwen4-35B-A3B-BF16.gguf")
arrancar() {
  nohup "$DIR_SPLASH/python/bin/python3" -s -u "$DIR_SPLASH/install/launcher.py" "${args[@]}" > "$LOG" 2>&1 < /dev/null &
  PID=$!
  for i in $(seq 1 240); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/ready" || true)" = "200" ] && return 0
    grep -q "Error ·" "$LOG" 2>/dev/null && return 1
    sleep 1
  done
  return 1
}
if ! arrancar; then
  echo "Primer arranque fallido ($(grep 'Error ·' "$LOG" 2>/dev/null | tail -1)); cierro los procesos de medios de macOS y reintento…"
  killall mediaanalysisd 2>/dev/null; pkill -x VTDecoderXPCService 2>/dev/null; sleep 6
  arrancar || { echo "Splash no arranca: $(grep 'Error ·' "$LOG" 2>/dev/null | tail -1)" >&2; exit 1; }
fi
EXTRA=""; [ "${RAPIDO:-0}" = "1" ] && EXTRA="--rapido"
echo "Splash $ETIQUETA en marcha (ctx $CTX, esfuerzo $ESFUERZO). Batería en $SALIDA"
"$DIR_SPLASH/python/bin/python3" -s -I "$AQUI/bateria.py" --puerto "$PUERTO" --modelo prueba --version-label "$ETIQUETA" --ctx "$CTX" --esfuerzo "$ESFUERZO" --salida "$SALIDA" $EXTRA
echo "Hecho: $SALIDA"
