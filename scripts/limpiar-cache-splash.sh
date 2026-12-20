#!/bin/bash
# Recorta la caché persistente de prefijos de Splash sin cargarse lo útil.
#
#   bash ~/models/limpiar-cache-splash.sh              recorta si la caché supera el umbral
#   bash ~/models/limpiar-cache-splash.sh --dry-run    solo dice qué borraría; no borra nada
#   bash ~/models/limpiar-cache-splash.sh --all        borra toda la caché (solo si lo pasas expresamente)
#   bash ~/models/limpiar-cache-splash.sh --all --dry-run
#
# Reglas:
# - Primero mide la carpeta y dice cuánto ocupa. Sin --all, solo actúa si supera UMBRAL_GB.
# - Sin --all, solo borra entradas (carpetas de espacio de nombres de la raíz de la caché) en las que
#   ningún archivo se haya modificado en los últimos DIAS días.
# - Si el servidor está arrancado (8091 o 8096 escuchando), se niega a ejecutar en modo real: páralo tú
#   antes. En seco no borra nada, así que solo avisa y enseña qué haría.
# - Es idempotente: si la carpeta no existe o ya está por debajo del umbral, no hace nada y sale bien.
#
# Ojo: borrar la caché entera (sobre todo con --all) implica que la siguiente conversación larga volverá
# a pagar la lectura en frío una vez; a partir de ahí Splash la rellena sola.
#
# Variables de ajuste (también puedes pisarlas por entorno: UMBRAL_GB=30 bash limpiar-cache-splash.sh):
UMBRAL_GB="${UMBRAL_GB:-20}"        # GiB, como los muestra du; sin --all no se toca nada por debajo de esto
DIAS="${DIAS:-7}"                    # antigüedad mínima sin tocar para que una entrada sea borrable
CACHE_DIR="${CACHE_DIR:-$HOME/models/splash/prefix-cache}"
PUERTOS_SERVIDOR=(8091 8096)

set -uo pipefail
shopt -s nullglob

DRY_RUN=0; TODO=0
uso() {
  cat <<'EOFUSO'
Uso: bash limpiar-cache-splash.sh [--dry-run] [--all]

  (sin opciones)  Recorta la caché persistente si supera UMBRAL_GB (20 GiB por defecto),
                  borrando solo entradas sin modificar en los últimos DIAS días (7 por defecto).
  --dry-run       Solo imprime qué borraría. No borra nada.
  --all           Borra toda la caché, sin umbral ni antigüedad. Solo con esta opción explícita.
  -h, --help      Esta ayuda.

Con el servidor arrancado (puertos 8091/8096) se niega a borrar en modo real: páralo tú antes.
Ajustes por entorno: UMBRAL_GB, DIAS, CACHE_DIR.
EOFUSO
}
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --all) TODO=1 ;;
    -h|--help) uso; exit 0 ;;
    *) echo "Opción desconocida: $arg" >&2; uso >&2; exit 2 ;;
  esac
done

case "$UMBRAL_GB" in ''|*[!0-9]*) echo "UMBRAL_GB debe ser un entero de GiB (vale $UMBRAL_GB)." >&2; exit 2 ;; esac
case "$DIAS" in ''|*[!0-9]*) echo "DIAS debe ser un entero (vale $DIAS)." >&2; exit 2 ;; esac
case "$CACHE_DIR" in ''|/|"$HOME"|"${HOME}/") echo "CACHE_DIR inseguro ($CACHE_DIR): me niego." >&2; exit 2 ;; esac

fmt_gb() { awk -v kb="${1:-0}" 'BEGIN { printf "%.2f GiB", kb / 1048576 }'; }
tam_kb() { du -sk -- "$1" 2>/dev/null | awk '{print $1}'; }

if [ ! -d "$CACHE_DIR" ]; then
  echo "La caché no existe: $CACHE_DIR"
  echo "Nada que hacer."
  exit 0
fi

# ¿Servidor en marcha? (comprobar los dos puertos que usa esta casa: diario y prueba)
SERVIDOR_PUERTO=""
for p in "${PUERTOS_SERVIDOR[@]}"; do
  if [ -n "$(lsof -nP -iTCP:"$p" -sTCP:LISTEN -t 2>/dev/null || true)" ]; then SERVIDOR_PUERTO="$p"; break; fi
done

ANTES_KB=$(tam_kb "$CACHE_DIR"); ANTES_KB=${ANTES_KB:-0}
UMBRAL_KB=$((UMBRAL_GB * 1024 * 1024))
MINUTOS=$((DIAS * 1440))

echo "Caché persistente de Splash: $CACHE_DIR"
echo "Ocupaba: $(fmt_gb "$ANTES_KB") (umbral ${UMBRAL_GB} GiB, antigüedad ${DIAS} días$( [ "$TODO" = 1 ] && echo ', modo --all'))"
if [ -n "$SERVIDOR_PUERTO" ]; then
  echo "Servidor arrancado en el puerto $SERVIDOR_PUERTO."
else
  echo "Servidor parado (nada escucha en ${PUERTOS_SERVIDOR[*]})."
fi
[ "$DRY_RUN" = 1 ] && echo "Modo seco (--dry-run): no voy a borrar nada."

# Recoger candidatas
CANDIDATAS=(); BORRAR_KB=0
if [ "$TODO" != 1 ] && [ "$ANTES_KB" -le "$UMBRAL_KB" ]; then
  echo "No supera el umbral de ${UMBRAL_GB} GiB: no se borra nada."
else
  for entrada in "$CACHE_DIR"/*; do
    [ -e "$entrada" ] || continue
    kb=$(tam_kb "$entrada"); kb=${kb:-0}
    if [ "$TODO" = 1 ]; then
      CANDIDATAS+=("$entrada"); BORRAR_KB=$((BORRAR_KB + kb))
      echo "  candidata: ${entrada##*/} ($(fmt_gb "$kb")) [--all]"
    elif [ -z "$(find "$entrada" -type f -mmin -"$MINUTOS" -print -quit 2>/dev/null)" ]; then
      CANDIDATAS+=("$entrada"); BORRAR_KB=$((BORRAR_KB + kb))
      echo "  candidata: ${entrada##*/} ($(fmt_gb "$kb")) [sin tocar hace más de ${DIAS} días]"
    fi
  done
fi

if [ "$DRY_RUN" = 1 ]; then
  if [ ${#CANDIDATAS[@]} -eq 0 ]; then
    echo "En seco: no borraría ninguna entrada."
  else
    echo "En seco: borraría ${#CANDIDATAS[@]} entrada(s), $(fmt_gb "$BORRAR_KB") en total."
    echo "Quedaría: $(fmt_gb $((ANTES_KB - BORRAR_KB)))."
  fi
  [ -n "$SERVIDOR_PUERTO" ] && echo "Aviso: con el servidor en marcha, en modo real me negaría a ejecutar."
  echo "Ocupaba: $(fmt_gb "$ANTES_KB") | Borraría: $(fmt_gb "$BORRAR_KB") | Queda (nada borrado): $(fmt_gb "$ANTES_KB")"
  exit 0
fi

if [ -n "$SERVIDOR_PUERTO" ]; then
  echo "Me niego a tocar la caché con el servidor arrancado en el puerto $SERVIDOR_PUERTO." >&2
  echo "Páralo tú (bash ~/models/splash/servir-splash.sh parar) y vuelve a ejecutar." >&2
  exit 1
fi

if [ ${#CANDIDATAS[@]} -eq 0 ]; then
  echo "Nada que borrar."
  echo "Ocupaba: $(fmt_gb "$ANTES_KB") | Borrado: 0,00 GiB | Queda: $(fmt_gb "$ANTES_KB")"
  exit 0
fi

FALLOS=0
for entrada in "${CANDIDATAS[@]}"; do
  case "$entrada" in
    "$CACHE_DIR"/*) rm -rf -- "$entrada" || FALLOS=$((FALLOS + 1)) ;;
    *) echo "Saltada por seguridad (fuera de la caché): $entrada" >&2; FALLOS=$((FALLOS + 1)) ;;
  esac
done

DESPUES_KB=0
[ -d "$CACHE_DIR" ] && DESPUES_KB=$(tam_kb "$CACHE_DIR"); DESPUES_KB=${DESPUES_KB:-0}
echo "Ocupaba: $(fmt_gb "$ANTES_KB") | Borrado: $(fmt_gb $((ANTES_KB - DESPUES_KB))) | Queda: $(fmt_gb "$DESPUES_KB")"
[ "$FALLOS" = 0 ] || echo "Con $FALLOS fallos al borrar." >&2
[ "$FALLOS" = 0 ]