#!/bin/bash
# Batería canónica: arranca una versión de Splash en el puerto 8094 con el perfil de uso diario y caché vacía,
# pasa benchmarks/bateria.py y para el servidor. No toca el servidor de diario (8091) ni sus scripts.
#
# Uso: bash benchmarks/pasar.sh <carpeta-de-splash> <etiqueta> [ctx] [esfuerzo]
#   bash benchmarks/pasar.sh ~/models/splash/splash-1.8.2-arm64-macos26 1.8.2 98304 high
#   RAPIDO=1 bash benchmarks/pasar.sh <carpeta> <etiqueta>      # solo humo: lectura corta, 3 generaciones, visión
#   PUERTO=8096 (otro puerto), EXTRA_SERVE="--expert-file-cache on" (flags extra para splash serve),
#   LECTURAS=2000,40000 (tamaños objetivo de las lecturas en frío; por defecto 3400,40000)
set -euo pipefail
DIR_SPLASH="${1:?falta la carpeta de Splash}"; ETIQUETA="${2:?falta la etiqueta de versión}"
CTX="${3:-98304}"; ESFUERZO="${4:-high}"; PUERTO="${PUERTO:-8094}"
export MEM="${MEM:-15G}" CONCURRENCIA="${CONCURRENCIA:-2}" INACTIVIDAD="${INACTIVIDAD:-5m}"
AQUI="$(cd "$(dirname "$0")" && pwd)"; G="$HOME/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw"
T="$(mktemp -d)"; mkdir -p "$T/data" "$T/prefix-cache"; LOG="$T/servidor.log"
SALIDA="$AQUI/resultados/bateria-$ETIQUETA-$(date +%Y%m%d).json"; mkdir -p "$(dirname "$SALIDA")"
PID=""
parar() {
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    kill -TERM "$PID" 2>/dev/null || true
    wait "$PID" || true
  fi
  rm -rf "$T"
}
trap parar EXIT
trap 'exit 130' INT TERM
for puerto in 8091 "$PUERTO"; do
  if lsof -nP -iTCP:"$puerto" -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo "Puerto $puerto ocupado. No se inicia la batería." >&2
    exit 1
  fi
done
export SPLASH_DATA_DIR="$T/data" HF_HUB_CACHE="$HOME/models/splash/hf" HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
args=(serve --model oracomputing/Qwen4-35B-A3B-Ora-GGUF:3.5bpw
  --model-dir "$G/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf"
  --served-model-name prueba --announce-served-name --port "$PUERTO"
  --offline --max-memory "$MEM" --max-context "$CTX" --kv-format nvfp4
  --max-concurrent-requests "$CONCURRENCIA" --idle-release "$INACTIVIDAD"
  --persistent-cache --cache-dir "$T/prefix-cache"
  --sampling-default temperature=0.6 --sampling-default top_p=0.95 --sampling-default top_k=20
  --default-reasoning-effort "$ESFUERZO"
  --mmproj "$G/mmproj-Qwen4-35B-A3B-BF16.gguf")
if [ -n "${EXTRA_SERVE:-}" ]; then read -r -a extra <<< "$EXTRA_SERVE"; args+=("${extra[@]}"); fi
arrancar() {
  nohup "$DIR_SPLASH/python/bin/python3" -s -u "$DIR_SPLASH/install/launcher.py" "${args[@]}" > "$LOG" 2>&1 < /dev/null &
  PID=$!
  for i in $(seq 1 240); do
    kill -0 "$PID" 2>/dev/null || return 1
    [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/ready" || true)" = "200" ] && return 0
    grep -q "Error ·" "$LOG" 2>/dev/null && return 1
    sleep 1
  done
  return 1
}
if ! arrancar; then
  tail -n 8 "$LOG" >&2
  echo "Splash no arranca. Si falta memoria, prueba con MEM=13G." >&2
  exit 1
fi
EXTRA=""; [ "${RAPIDO:-0}" = "1" ] && EXTRA="--rapido"
[ -n "${LECTURAS:-}" ] && EXTRA="$EXTRA --lecturas $LECTURAS"
echo "Splash $ETIQUETA en marcha en el $PUERTO (ctx $CTX, esfuerzo $ESFUERZO, concurrencia $CONCURRENCIA, extra: ${EXTRA_SERVE:-ninguno}). Batería en $SALIDA"
grep -E "Routed experts|expert file cache|file cache" "$LOG" | head -3 || true
"$DIR_SPLASH/python/bin/python3" -s -I "$AQUI/bateria.py" --puerto "$PUERTO" --modelo prueba --version-label "$ETIQUETA" --ctx "$CTX" --esfuerzo "$ESFUERZO" --salida "$SALIDA" $EXTRA
echo "Hecho: $SALIDA"
