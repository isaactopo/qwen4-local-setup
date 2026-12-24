#!/bin/bash
# Splash 1.9.1 con Qwen4-35B-A3B (desde el 21 de diciembre de 2026; la 1.9.0 sigue intacta en splash-1.9.0-arm64-macos26 como vuelta atrás). --expert-file-cache queda en su valor por defecto (off): medido el 21 de diciembre, no mejora y gasta memoria libre. Desde el 10 de diciembre de 2026 (noche) sirve por defecto Ora 3.5bpw;
# MODELO=ora26 sirve el Ora 2.6bpw (ver ~/models/resultados/RESUMEN-ora-26bpw.md); MODELO=ista, el IQ3_XXS retirado (ver ~/models/CONFIG-ISTA.md).
# Desde el 10 de diciembre de 2026 escucha en el mismo puerto (8091) y con el mismo nombre de modelo (qwen4) que
# llama.cpp (~/models/servir-qwen4.sh): los clientes tienen una sola entrada y solo puede haber un motor en marcha.
#   bash ~/models/splash/servir-splash.sh          arranca en primer plano (Ctrl+C para parar)
#   bash ~/models/splash/servir-splash.sh parar    para el servidor del puerto
# Variables: MODELO (ora, o ista), PUERTO (8091; otro puerto, por ejemplo 8092, sirve para medir sin tocar los clientes), MEM (15G), CTX (262144; también 128K), KV (nvfp4), VISION=0,
#   ESFUERZO (high, low, xhigh, o off = no razona nunca), SINCRONIZAR=0 (no ajustar el contexto de los clientes).
#   CONCURRENCIA (1 desde el 20 de diciembre: dos sesiones largas en paralelo se quitaban la memoria; 2 para paralelo con contextos cortos), INACTIVIDAD (5m), EN_LINEA=1 para permitir consultar el Hub al arrancar.
# Lo demás se pasa a splash serve.
set -euo pipefail
R="$HOME/models/splash"
G="$HOME/models/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO"
PUERTO="${PUERTO:-8091}"
pid() { lsof -nP -iTCP:"$PUERTO" -sTCP:LISTEN -t 2>/dev/null | head -1 || true; }
if [ "${1:-}" = "parar" ]; then
  P=$(pid); [ -z "$P" ] && { echo "no hay nada en el puerto $PUERTO"; exit 0; }
  kill -INT "$P"; for _ in $(seq 1 40); do [ -z "$(pid)" ] && { echo "parado (pid $P)"; exit 0; }; sleep 1; done
  echo "sigue vivo; prueba: kill $P"; exit 1
fi
[ -n "$(pid)" ] && { echo "ya hay un servidor en el puerto $PUERTO (llama.cpp o Splash): páralo antes" >&2; exit 1; }
case "${MODELO:-ora}" in
  ora)  ID="oracomputing/Qwen4-35B-A3B-Ora-GGUF:3.5bpw"; D="$HOME/models/gguf/Qwen4-35B-A3B-Ora-3.5bpw"; F="$D/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf" ;;
  ora26) ID="oracomputing/Qwen4-35B-A3B-Ora-GGUF:2.6bpw"; D="$HOME/models/gguf/Qwen4-35B-A3B-Ora-26bpw"; F="$D/Qwen4-35B-A3B-Ora-2.6bpw-00001-of-00002.gguf"
        [ -f "$F" ] || { echo "Ora 2.6bpw no está instalado: ver ~/models/resultados/RESUMEN-ora-26bpw.md" >&2; exit 1; } ;;
  ista) ID="ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF:IQ3_XXS"; D="$G"; F="$G/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
        [ -f "$F" ] || { echo "ISTA no está instalado: ver ~/models/CONFIG-ISTA.md" >&2; exit 1; } ;;
  *) echo "MODELO=ora|ora26|ista" >&2; exit 1 ;;
esac
args=(serve --model "$ID"
  --model-dir "$F"
  # Responde como «qwen4», igual que llama.cpp; «qwen4-splash» se acepta por las sesiones del 9 y 10 de diciembre.
  --served-model-name qwen4 --served-model-name qwen4-splash --announce-served-name --port "$PUERTO"
  --max-memory "${MEM:-15G}" --max-context "${CTX:-262144}" --kv-format "${KV:-nvfp4}"
  --max-concurrent-requests "${CONCURRENCIA:-1}" --idle-release "${INACTIVIDAD:-5m}"
  --persistent-cache --cache-dir "$R/prefix-cache"
  # El mismo muestreo que llama.cpp para las peticiones que no lo indican (Splash usaría temperatura 1,0).
  --sampling-default temperature=0.6 --sampling-default top_p=0.95 --sampling-default top_k=20)
# Ora y el borrador DFlash2 ya están instalados en este Mac.
if [ "${MODELO:-ora}" != ista ] && [ "${EN_LINEA:-0}" != 1 ]; then args+=(--offline); fi
# off: el servidor fuerza «sin razonar» en todas las peticiones; los demás valores son solo el nivel por defecto.
if [ "${ESFUERZO:-high}" = "off" ]; then args+=(--reasoning-effort none); else args+=(--default-reasoning-effort "${ESFUERZO:-high}"); fi
# El proyector de visión es el mismo archivo para los dos modelos (el BF16 publicado por ISTA), pero cada uno usa la
# copia de su carpeta, para que Ora no dependa de la de ISTA.
if [ "${VISION:-1}" = "1" ]; then args+=(--mmproj "$D/mmproj-Qwen4-35B-A3B-BF16.gguf"); fi
# Cuando el servidor responda, ajusta el contexto de los clientes al real.
if [ "$PUERTO" = "8091" ] && [ "${SINCRONIZAR:-1}" = "1" ]; then
  servidor=$$
  ( for _ in $(seq 1 300); do
      kill -0 "$servidor" 2>/dev/null || exit 0
      [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/ready" || true)" = "200" ] && { listo=1; break; }
      sleep 1
    done
    [ "${listo:-0}" = 1 ] || exit 0
    { echo "== $(date '+%Y-%m-%d %H:%M:%S') splash"; /usr/bin/python3 -I "$HOME/models/ajustar-contexto.py"; } >> "$HOME/models/ajustar-contexto.log" 2>&1
  ) </dev/null >/dev/null 2>&1 &
fi
exec "$R/splash" "${args[@]}" "$@"
