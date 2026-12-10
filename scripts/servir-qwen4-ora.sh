#!/bin/bash
# Respaldo: Qwen4-35B-A3B Ora 3.5bpw con llama.cpp, en el puerto 8091 y con el nombre qwen4, igual que Splash.
# Creado el 10 de diciembre de 2026 a partir de servir-qwen4.sh (que sirve ISTA y no se ha tocado), con las mismas
# opciones. Solo puede haber un servidor en el puerto: para antes Splash.
#   bash ~/models/servir-qwen4-ora.sh           arranca en primer plano (Ctrl+C para parar)
#   bash ~/models/servir-qwen4-ora.sh parar     para el servidor del puerto
#   bash ~/models/servir-qwen4-ora.sh estado    dice si responde y cuánta memoria queda
# Variables: CTX (65536; probado a 131072), ESFUERZO (high, low, xhigh, off), VISION=0, VISION_GPU, SPEC_N (2; 0 = sin
#   especulativa), UB (512), CRAM (2048; 4096 para sesiones largas), PUERTO (8091), ALIAS (qwen4), SINCRONIZAR=0,
#   BIN (por defecto llama.cpp b13045, la versión que pide la ficha de Ora; b13033 también funcionó en las pruebas).
set -euo pipefail
DIR="$HOME/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw"
BIN="${BIN:-$HOME/models/bin/llama-b13045/llama-server}"
PUERTO="${PUERTO:-8091}"
pid_servidor() { lsof -nP -iTCP:"$PUERTO" -sTCP:LISTEN -t 2>/dev/null | head -1 || true; }
case "${1:-}" in
  parar)
    PID=$(pid_servidor)
    if [ -z "$PID" ]; then echo "no hay nada escuchando en el puerto $PUERTO"; exit 0; fi
    kill "$PID"
    for _ in $(seq 1 30); do [ -z "$(pid_servidor)" ] && { echo "parado (pid $PID)"; exit 0; }; sleep 1; done
    echo "sigue vivo; prueba: kill -9 $PID"; exit 1 ;;
  estado)
    PID=$(pid_servidor)
    if [ -z "$PID" ]; then echo "parado"; else echo "arrancado (pid $PID): $(curl -s -m 3 "http://127.0.0.1:$PUERTO/health" || echo 'no responde')"; fi
    memory_pressure | tail -1; sysctl -n vm.swapusage; exit 0 ;;
esac
if [ -n "$(pid_servidor)" ]; then echo "ya hay un servidor en el puerto $PUERTO" >&2; exit 1; fi
MODELO="$DIR/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf"
# La tabla n-gram (IQ4_NL, de Unsloth) es el segundo archivo y está en la misma carpeta.
NGRAM="$DIR/Qwen4-35B-A3B-Ora-3.5bpw-00002-of-00002.gguf"
args=(
  --model "$MODELO"
  --ple "$NGRAM"
  --lazy-mode on
  --ctx-size "${CTX:-65536}"
  --cache-type-k q4_0 --cache-type-v q4_0
  --flash-attn on
  --gpu-layers all
  --parallel 1
  --cache-ram "${CRAM:-2048}"     # guarda la conversación al atender otra petición (un título, por ejemplo)
  --ubatch-size "${UB:-512}"
  --fit off
  --temp 0.6 --top-p 0.95 --top-k 20
  --alias "${ALIAS:-qwen4}"
  --host 127.0.0.1 --port "$PUERTO"
)
if [ "${ESFUERZO:-high}" = "off" ]; then
  # La plantilla no admite reasoning_effort=off con el razonamiento activado: se apaga en el servidor.
  args+=(--reasoning off)
else
  args+=(--chat-template-kwargs "{\"reasoning_effort\":\"${ESFUERZO:-high}\"}")
fi
if [ "${SPEC_N:-2}" != "0" ]; then
  args+=(--spec-type draft-mtp --spec-draft-n-max "${SPEC_N:-2}")
fi
if [ "${VISION:-1}" = "1" ]; then
  GPU_DEF=1; [ "${CTX:-65536}" -gt 65536 ] && GPU_DEF=0
  # En la GPU, el proyector BF16 (el publicado por ISTA). En la CPU, el F16 de Unsloth: el BF16 tarda en la CPU
  # unos 120 s por imagen y el F16, unos 27.
  MMPROJ_F16="$DIR/mmproj-F16.gguf"
  if [ "${VISION_GPU:-$GPU_DEF}" = "1" ]; then
    args+=(--mmproj "$DIR/mmproj-Qwen4-35B-A3B-BF16.gguf" --mmproj-offload --image-max-tokens 1024)
  elif [ -f "$MMPROJ_F16" ]; then
    args+=(--mmproj "$MMPROJ_F16" --no-mmproj-offload --image-max-tokens 1024)
  else
    args+=(--mmproj "$DIR/mmproj-Qwen4-35B-A3B-BF16.gguf" --no-mmproj-offload --image-max-tokens 1024)
  fi
fi
# Cuando el servidor responda, ajusta el contexto de los clientes al real (solo si cambia).
if [ "$PUERTO" = "8091" ] && [ "${SINCRONIZAR:-1}" = "1" ]; then
  ( for _ in $(seq 1 180); do
      [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/health" || true)" = "200" ] && break
      sleep 1
    done
    { echo "== $(date '+%Y-%m-%d %H:%M:%S')"; /usr/bin/python3 -I "$HOME/models/ajustar-contexto.py" --puerto "$PUERTO"; } >> "$HOME/models/ajustar-contexto.log" 2>&1
  ) </dev/null >/dev/null 2>&1 &
fi
exec "$BIN" "${args[@]}" "$@"
