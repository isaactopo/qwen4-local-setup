#!/bin/bash
# Recorta o borra la caché persistente de prefijos de Splash.
#
#   bash ~/models/limpiar-cache-splash.sh              si supera UMBRAL_GB, borra las entradas usadas hace más
#                                                      tiempo hasta quedar por debajo
#   bash ~/models/limpiar-cache-splash.sh --dry-run    solo dice qué borraría
#   bash ~/models/limpiar-cache-splash.sh --all        borra toda la caché (solo si lo pasas expresamente)
#
# Reglas:
# - Primero mide la carpeta y dice cuánto ocupa.
# - Si el servidor está arrancado (8091 u 8096), se niega a borrar: páralo tú antes. En seco solo avisa.
# - Es idempotente: si la carpeta no existe o está por debajo del umbral, no hace nada y sale bien.
# - La app de la barra de menús lo llama con --all desde su botón «Cache».
#
# Ojo: borrar la caché (sobre todo con --all) hace que la siguiente conversación larga vuelva a pagar la
# lectura en frío una vez; a partir de ahí Splash la rellena sola.
UMBRAL_GB="${UMBRAL_GB:-20}"        # GiB, como los muestra du
CACHE_DIR="${CACHE_DIR:-$HOME/models/splash/prefix-cache}"
PUERTOS_SERVIDOR=(8091 8096)

set -uo pipefail
shopt -s nullglob

DRY_RUN=0; TODO=0
uso() {
  cat <<'EOFUSO'
Uso: bash limpiar-cache-splash.sh [--dry-run] [--all]

  (sin opciones)  Si la caché supera UMBRAL_GB (20 GiB por defecto), borra las entradas usadas hace más
                  tiempo hasta quedar por debajo del umbral.
  --dry-run       Solo imprime qué borraría. No borra nada.
  --all           Borra toda la caché. Solo con esta opción explícita.
  -h, --help      Esta ayuda.

Con el servidor arrancado (puertos 8091/8096) se niega a borrar: páralo tú antes.
Ajustes por entorno: UMBRAL_GB, CACHE_DIR.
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
case "$CACHE_DIR" in ''|/|"$HOME"|"${HOME}/") echo "CACHE_DIR inseguro ($CACHE_DIR): me niego." >&2; exit 2 ;; esac

fmt_gb() { awk -v kb="${1:-0}" 'BEGIN { printf "%.2f GiB", kb / 1048576 }'; }
tam_kb() { du -sk -- "$1" 2>/dev/null | awk '{print $1}'; }
# Última vez que se escribió algo dentro de una entrada (segundos desde 1970).
ultimo_uso() { find "$1" -type f -exec stat -f '%m' {} + 2>/dev/null | sort -n | tail -1; }

if [ ! -d "$CACHE_DIR" ]; then
  echo "La caché no existe: $CACHE_DIR"
  echo "Nada que hacer."
  exit 0
fi

SERVIDOR_PUERTO=""
for p in "${PUERTOS_SERVIDOR[@]}"; do
  if [ -n "$(lsof -nP -iTCP:"$p" -sTCP:LISTEN -t 2>/dev/null || true)" ]; then SERVIDOR_PUERTO="$p"; break; fi
done

ANTES_KB=$(tam_kb "$CACHE_DIR"); ANTES_KB=${ANTES_KB:-0}
UMBRAL_KB=$((UMBRAL_GB * 1024 * 1024))

echo "Caché persistente de Splash: $CACHE_DIR"
echo "Ocupaba: $(fmt_gb "$ANTES_KB") (umbral ${UMBRAL_GB} GiB$( [ "$TODO" = 1 ] && echo ', modo --all'))"
if [ -n "$SERVIDOR_PUERTO" ]; then echo "Servidor arrancado en el puerto $SERVIDOR_PUERTO."; else echo "Servidor parado."; fi
[ "$DRY_RUN" = 1 ] && echo "Modo seco (--dry-run): no voy a borrar nada."

CANDIDATAS=(); BORRAR_KB=0
if [ "$TODO" = 1 ]; then
  for entrada in "$CACHE_DIR"/*; do
    kb=$(tam_kb "$entrada"); kb=${kb:-0}
    CANDIDATAS+=("$entrada"); BORRAR_KB=$((BORRAR_KB + kb))
    echo "  candidata: ${entrada##*/} ($(fmt_gb "$kb")) [--all]"
  done
elif [ "$ANTES_KB" -le "$UMBRAL_KB" ]; then
  echo "No supera el umbral de ${UMBRAL_GB} GiB: no se borra nada."
else
  # Entradas ordenadas de la usada hace más tiempo a la más reciente; se borran hasta bajar del umbral.
  LISTA=$(for entrada in "$CACHE_DIR"/*; do printf '%s\t%s\n' "$(ultimo_uso "$entrada" || echo 0)" "$entrada"; done | sort -n)
  RESTO_KB=$ANTES_KB
  while IFS=$'\t' read -r cuando entrada; do
    [ -n "$entrada" ] || continue
    [ "$RESTO_KB" -le "$UMBRAL_KB" ] && break
    kb=$(tam_kb "$entrada"); kb=${kb:-0}
    CANDIDATAS+=("$entrada"); BORRAR_KB=$((BORRAR_KB + kb)); RESTO_KB=$((RESTO_KB - kb))
    echo "  candidata: ${entrada##*/} ($(fmt_gb "$kb")) [último uso: $(date -r "${cuando:-0}" '+%d/%m %H:%M')]"
  done <<< "$LISTA"
fi

if [ "$DRY_RUN" = 1 ]; then
  if [ ${#CANDIDATAS[@]} -eq 0 ]; then echo "En seco: no borraría ninguna entrada."
  else echo "En seco: borraría ${#CANDIDATAS[@]} entrada(s), $(fmt_gb "$BORRAR_KB") en total; quedaría $(fmt_gb $((ANTES_KB - BORRAR_KB)))."; fi
  [ -n "$SERVIDOR_PUERTO" ] && echo "Aviso: con el servidor en marcha, en modo real me negaría a ejecutar."
  echo "Ocupaba: $(fmt_gb "$ANTES_KB") | Borraría: $(fmt_gb "$BORRAR_KB") | Queda (nada borrado): $(fmt_gb "$ANTES_KB")"
  exit 0
fi

if [ ${#CANDIDATAS[@]} -eq 0 ]; then
  echo "Ocupaba: $(fmt_gb "$ANTES_KB") | Borrado: 0.00 GiB | Queda: $(fmt_gb "$ANTES_KB")"
  exit 0
fi

if [ -n "$SERVIDOR_PUERTO" ]; then
  echo "Me niego a tocar la caché con el servidor arrancado en el puerto $SERVIDOR_PUERTO. Páralo y vuelve a ejecutar." >&2
  exit 1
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