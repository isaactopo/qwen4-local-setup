#!/bin/bash
# Despeja el Mac antes de trabajar con Qwen4: cierra todo lo que no hace falta.
#
#   bash ~/models/despejar-mac.sh                enseña qué hay abierto y qué cerraría. No cierra nada.
#   bash ~/models/despejar-mac.sh cerrar         lo cierra.
#   bash ~/models/despejar-mac.sh cerrar qwen4   lo cierra y después arranca Qwen4 en segundo plano.
#
# Qué cierra:
#   - Todas las aplicaciones con ventana, incluidos OpenCode, Rex, Warp y los navegadores. Se cierran como
#     con Cmd+Q: si hay cambios sin guardar, preguntan.
#   - El servicio en segundo plano de OpenCode y el servidor de Rex, con todas sus sesiones.
#   - Las utilidades de la lista FONDO y los modelos que Ollama tenga cargados.
# Qué no cierra nunca: lo que está en MANTENER (Finder, Herd y Terminal).
#
# «cerrar» puede cerrar el terminal desde el que se lanza, así que sigue trabajando en segundo plano:
# el resultado queda en ~/models/despejar-mac.log y llega una notificación al terminar.
# Con «cerrar qwen4» (llama.cpp) o «cerrar splash» valen las variables de arranque: CTX, VISION, SPEC_N, ESFUERZO y MODELO.
# La primera vez, macOS pregunta si se puede controlar cada aplicación: hay que aceptar.
set -uo pipefail

# Identificadores que se conservan. El de una aplicación se saca con: osascript -e 'id of app "Nombre"'
MANTENER=(
  "com.apple.finder"
  "de.beyondco.herd"
  "com.apple.Terminal"
)
# Utilidades de la barra de menús que también se cierran: «Nombre|identificador».
FONDO=(
  "Dropbox|com.getdropbox.dropbox"
  "CodexBar|com.steipete.codexbar"
)
# Se cierran las últimas, porque suelen ser el sitio desde el que se lanza este script.
AL_FINAL=" com.superlogical.rex dev.warp.Warp-Stable anomaly.opencode-rune ai.opencode.desktop "

RAIZ="$HOME/models"
REGISTRO="$RAIZ/despejar-mac.log"
REX="$HOME/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex"
OPENCODE="$(command -v opencode 2>/dev/null || echo /opt/homebrew/bin/opencode)"
PUERTO="${PUERTO:-8091}"

# «tipo|identificador|nombre» de cada aplicación abierta. No necesita permisos.
aplicaciones() {
  lsappinfo list | awk '
    /^ *[0-9]+\) "/ { if (nombre != "") print tipo "|" id "|" nombre; match($0, /"[^"]*"/); nombre = substr($0, RSTART + 1, RLENGTH - 2); tipo = ""; id = "" }
    /bundleID="/ { match($0, /bundleID="[^"]*"/); if (RSTART) id = substr($0, RSTART + 10, RLENGTH - 11) }
    /type="/ { match($0, /type="[^"]*"/); if (RSTART) tipo = substr($0, RSTART + 6, RLENGTH - 7) }
    END { if (nombre != "") print tipo "|" id "|" nombre }' | LC_ALL=C sed 's/\xe2\x80\x8e//g'
}
abierta() { lsappinfo info -only bundlepath -app "$1" 2>/dev/null | sed -n 's/.*bundle path="\(.*\)".*/\1/p' | head -1; }
memoria_app() { ps -axo rss=,comm= | awk -v r="$1/" 'index($0, r) {s += $1} END {printf "%.1f", s / 1048576}'; }
swap_mb() { sysctl -n vm.swapusage | sed 's/.*used = \([0-9.]*\)M.*/\1/' | cut -d. -f1; }
estado() {
  echo "  memoria libre: $(memory_pressure | tail -1 | grep -o '[0-9]*%')"
  echo "  swap en uso:   $(swap_mb | awk '{printf "%.1f GB", $1 / 1024}')"
  echo "  GPU en uso:    $(ioreg -r -d 1 -w 0 -c IOAccelerator 2>/dev/null | grep -o '"Device Utilization %"=[0-9]*' | head -1 | cut -d= -f2) %"
}
pid_qwen4() { lsof -nP -iTCP:"$PUERTO" -sTCP:LISTEN -t 2>/dev/null | head -1 || true; }
servicio_opencode() { pgrep -a -f "opencode-cli serve --service|opencode serve --service" 2>/dev/null | head -1 || true; }
servidor_rex() { pgrep -a -f "rex server run" 2>/dev/null | head -1 || true; }
# Ejecuta una orden con un límite de segundos.
con_limite() {
  local limite="$1"; shift
  "$@" & local pid=$!
  for _ in $(seq 1 "$limite"); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  kill "$pid" 2>/dev/null && return 1
  wait "$pid" 2>/dev/null
}

# Lista de lo que se cerraría: «identificador|nombre», con las de AL_FINAL al final.
candidatas() {
  local primero="" despues=""
  if [ -n "${DESPEJAR_SOLO:-}" ]; then
    # Solo para probar el script: cierra únicamente estos identificadores, separados por «;».
    echo "$DESPEJAR_SOLO" | tr ';' '\n' | while read -r id; do [ -n "$id" ] && [ -n "$(abierta "$id")" ] && echo "$id|$id"; done
    return
  fi
  while IFS='|' read -r tipo id nombre; do
    [ "$tipo" = "Foreground" ] && [ -n "$id" ] || continue
    case " ${MANTENER[*]} " in *" $id "*) continue ;; esac
    case "$AL_FINAL" in *" $id "*) despues="$despues$id|$nombre"$'\n' ;; *) primero="$primero$id|$nombre"$'\n' ;; esac
  done < <(aplicaciones)
  for e in "${FONDO[@]}"; do
    [ -n "$(abierta "${e##*|}")" ] && primero="$primero${e##*|}|${e%%|*}"$'\n'
  done
  printf '%s%s' "$primero" "$despues" | awk 'NF && !visto[$0]++'
}

informe() {
  echo "Ahora:"
  estado
  echo "Se cerraría:"
  local n=0
  while IFS='|' read -r id nombre; do
    [ -n "$id" ] || continue
    printf "  %-24s %s GB\n" "$nombre" "$(memoria_app "$(abierta "$id")")"; n=$((n + 1))
  done < <(candidatas)
  [ "$n" -eq 0 ] && echo "  ninguna aplicación"
  if [ -z "${DESPEJAR_SOLO:-}" ]; then
    [ -n "$(servicio_opencode)" ] && echo "  servicio de OpenCode       (con sus sesiones y servidores MCP)"
    [ -n "$(servidor_rex)" ] && echo "  servidor de Rex            (con sus terminales)"
    local cargados; cargados=$(ollama ps 2>/dev/null | awk 'NR > 1 {print $1}' | tr '\n' ' ')
    [ -n "$cargados" ] && echo "  modelos de Ollama en memoria: $cargados"
  fi
  echo "Se conserva: Finder, Herd, Terminal y el resto de la barra de menús."
  local q; q=$(pid_qwen4)
  if [ -n "$q" ]; then
    if [ "$(ps -o tty= -p "$q" | tr -d ' ')" = "??" ]; then
      echo "Qwen4 está arrancado en segundo plano: seguirá en marcha."
    else
      echo "Qwen4 está arrancado dentro de un terminal: si ese terminal se cierra, se parará."
    fi
  fi
}

if [ "${1:-}" != "cerrar" ]; then
  informe
  echo "No he cerrado nada. Para cerrarlo: bash $0 cerrar   (o: bash $0 cerrar qwen4)"
  exit 0
fi

# Primera pasada: se relanza a sí mismo en una sesión propia, para sobrevivir al cierre del terminal.
if [ -z "${DESPEJAR_SEPARADO:-}" ]; then
  informe
  export DESPEJAR_SEPARADO=1
  /usr/bin/python3 -c '
import os, sys
if os.fork(): os._exit(0)
os.setsid()
if os.fork(): os._exit(0)
salida = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
os.dup2(salida, 1); os.dup2(salida, 2)
os.dup2(os.open("/dev/null", os.O_RDONLY), 0)
os.execv("/bin/bash", ["bash"] + sys.argv[2:])' "$REGISTRO" "$0" "$@"
  echo "Cerrando en segundo plano. El resultado quedará en $REGISTRO"
  exit 0
fi

# Segunda pasada, ya separada del terminal.
echo "Despeje del $(date '+%Y-%m-%d %H:%M:%S')"
lista=$(candidatas)
while IFS='|' read -r id nombre; do
  [ -n "$id" ] || continue
  error=$(osascript -e "try
    with timeout of 5 seconds
      tell application id \"$id\" to quit
    end timeout
    return 0
  on error number n
    return n
  end try" 2>&1)
  [ "$error" = "0" ] || echo "  $nombre: no ha aceptado cerrarse (código $error)"
done <<< "$lista"
for _ in $(seq 1 20); do
  quedan=0
  while IFS='|' read -r id nombre; do [ -n "$id" ] && [ -n "$(abierta "$id")" ] && quedan=1; done <<< "$lista"
  [ "$quedan" -eq 0 ] && break
  sleep 1
done
while IFS='|' read -r id nombre; do
  [ -n "$id" ] || continue
  if [ -n "$(abierta "$id")" ]; then
    echo "  sigue abierta: $nombre. Puede que pregunte por cambios sin guardar o que falte el permiso de Automatización."
  else
    echo "  cerrada: $nombre"
  fi
done <<< "$lista"

if [ -z "${DESPEJAR_SOLO:-}" ]; then
  if [ -n "$(servicio_opencode)" ]; then
    con_limite 20 "$OPENCODE" service stop >/dev/null 2>&1
    sleep 1
    [ -z "$(servicio_opencode)" ] && echo "  parado: servicio de OpenCode" || echo "  sigue en marcha: servicio de OpenCode"
  fi
  if [ -n "$(servidor_rex)" ] && [ -x "$REX" ]; then
    con_limite 20 "$REX" server stop >/dev/null 2>&1
    sleep 1
    [ -z "$(servidor_rex)" ] && echo "  parado: servidor de Rex" || echo "  sigue en marcha: servidor de Rex"
  fi
  if command -v ollama >/dev/null 2>&1; then
    for m in $(ollama ps 2>/dev/null | awk 'NR > 1 {print $1}'); do
      ollama stop "$m" >/dev/null 2>&1 && echo "  descargado de Ollama: $m"
    done
  fi
fi

sleep 3
echo "Después:"
estado
aviso="Mac despejado: $(memory_pressure | tail -1 | grep -o '[0-9]*%') de memoria libre."
if [ "$(swap_mb)" -gt 1024 ]; then
  echo "Queda más de 1 GB en swap. Para partir de cero del todo, reinicia el Mac."
fi

# «cerrar splash» arranca el mismo modelo con Splash en vez de con llama.cpp (mismo puerto).
# Con llama.cpp se arranca Ora (servir-qwen4-ora.sh); con MODELO=ista, el script de ISTA, si sigue instalado.
SERVIR="$RAIZ/servir-qwen4-ora.sh"; [ "${MODELO:-ora}" = "ista" ] && SERVIR="$RAIZ/servir-qwen4.sh"; REGISTRO="$RAIZ/qwen4.log"; SALUD="health"
if [ "${2:-}" = "splash" ]; then SERVIR="$RAIZ/splash/servir-splash.sh"; REGISTRO="$RAIZ/splash/splash.log"; SALUD="ready"; fi
if [ "${2:-}" = "qwen4" ] || [ "${2:-}" = "splash" ]; then
  if [ -n "$(pid_qwen4)" ]; then
    echo "Qwen4 ya estaba arrancado y sigue en marcha."
  else
    nohup bash "$SERVIR" > "$REGISTRO" 2>&1 < /dev/null &
    for _ in $(seq 1 120); do
      [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/$SALUD" || true)" = "200" ] && break
      sleep 1
    done
  fi
  if [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 "http://127.0.0.1:$PUERTO/$SALUD" || true)" = "200" ]; then
    echo "Qwen4 arrancado en http://127.0.0.1:$PUERTO/v1. Registro: $REGISTRO"
    echo "Para pararlo: bash $SERVIR parar"
    aviso="$aviso Qwen4 arrancado."
  else
    echo "Qwen4 no ha arrancado. Mira $REGISTRO"
    aviso="$aviso Qwen4 no ha arrancado."
  fi
  echo "Con Qwen4 cargado:"
  estado
fi
osascript -e "display notification \"$aviso\" with title \"despejar-mac\"" >/dev/null 2>&1 || true
echo "Terminado a las $(date '+%H:%M:%S')."
