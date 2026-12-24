#!/bin/bash
# Instala el setup de Qwen4-35B-A3B Ora 3.5bpw con Splash 1.9.1 en ~/models. No usa sudo y no borra nada.
#   bash instalar.sh                 comprueba requisitos, baja Splash, el borrador y los pesos, y copia los scripts
#   bash instalar.sh --solo-comprobar   solo dice si el equipo cumple los requisitos
#   bash instalar.sh --con-llama     además compila llama.cpp b13045 (el respaldo); necesita cmake y ninja
#   bash instalar.sh --con-app       además compila la app de la barra de menús; necesita swiftc (Xcode)
# Se puede repetir: lo que ya está bajado y coincide con su SHA-256 no se vuelve a bajar.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"; M="$HOME/models"
SOLO=0; LLAMA=0; APP=0
for a in "$@"; do case "$a" in --solo-comprobar) SOLO=1 ;; --con-llama) LLAMA=1 ;; --con-app) APP=1 ;; *) echo "opción desconocida: $a" >&2; exit 2 ;; esac; done

echo "== Requisitos"
fallo=0
[ "$(uname -m)" = "arm64" ] && echo "  bien: Apple silicon" || { echo "  FALLO: hace falta Apple silicon (M3 o posterior)"; fallo=1; }
V=$(sw_vers -productVersion); MAY=${V%%.*}; MEN=$(echo "$V" | cut -d. -f2)
if [ "$MAY" -gt 26 ] || { [ "$MAY" -eq 26 ] && [ "${MEN:-0}" -ge 4 ]; }; then echo "  bien: macOS $V"; else echo "  FALLO: Splash pide macOS 26.4 o posterior (hay $V)"; fallo=1; fi
CHIP=$(sysctl -n machdep.cpu.brand_string); echo "  chip: $CHIP (Splash pide M3 o posterior)"
GB=$(( $(sysctl -n hw.memsize) / 1073741824 )); [ "$GB" -ge 24 ] && echo "  bien: $GB GB de memoria" || { echo "  FALLO: este setup está medido con 24 GB (hay $GB)"; fallo=1; }
LIBRE=$(df -g "$HOME" | tail -1 | awk '{print $4}'); [ "$LIBRE" -ge 45 ] && echo "  bien: $LIBRE GiB libres" || { echo "  FALLO: hacen falta unos 45 GiB libres (hay $LIBRE)"; fallo=1; }
for c in curl shasum python3 tar; do command -v $c >/dev/null || { echo "  FALLO: falta $c"; fallo=1; }; done
[ "$LLAMA" = 1 ] && for c in git cmake ninja; do command -v $c >/dev/null || { echo "  FALLO: --con-llama necesita $c"; fallo=1; }; done
[ "$APP" = 1 ] && { command -v swiftc >/dev/null || { echo "  FALLO: --con-app necesita swiftc"; fallo=1; }; }
for p in 8091; do lsof -nP -iTCP:$p -sTCP:LISTEN -t >/dev/null 2>&1 && echo "  aviso: ya hay algo escuchando en el puerto $p"; done
[ "$fallo" = 0 ] || { echo "No se cumplen los requisitos: no instalo nada."; exit 1; }
[ "$SOLO" = 1 ] && exit 0

# bajar URL DESTINO SHA256: reanuda, y comprueba la huella antes de dar el archivo por bueno
bajar() {
  local url="$1" dest="$2" sha="$3"
  if [ -f "$dest" ] && [ "$(shasum -a 256 "$dest" | cut -d' ' -f1)" = "$sha" ]; then echo "  ya está: $(basename "$dest")"; return 0; fi
  echo "  bajando $(basename "$dest")…"; mkdir -p "$(dirname "$dest")"
  curl -L -sS --retry 8 --retry-delay 5 -C - -o "$dest" "$url" || { echo "  FALLO al bajar $url"; return 1; }
  [ "$(shasum -a 256 "$dest" | cut -d' ' -f1)" = "$sha" ] && echo "  bien: $(basename "$dest")" || { echo "  FALLO: la huella de $(basename "$dest") no coincide"; return 1; }
}
copiar() {   # no pisa un archivo distinto sin guardar antes una copia
  local o="$1" d="$2"
  if [ -f "$d" ] && ! cmp -s "$o" "$d"; then cp -p "$d" "$d.antes-instalar"; echo "  copia del anterior: $d.antes-instalar"; fi
  mkdir -p "$(dirname "$d")"; cp -p "$o" "$d"
}
set -e
mkdir -p "$M/splash/descarga" "$M/splash/hf" "$M/splash/data" "$M/splash/prefix-cache" "$M/gguf" "$M/bin" "$M/src" "$M/resultados"

echo "== Splash 1.9.1 (120 MiB)"
T="$M/splash/descarga/splash-1.9.1-arm64-macos26.tar.gz"
bajar "https://github.com/incoai/splash/releases/download/1.9.1/splash-1.9.1-arm64-macos26.tar.gz" "$T" 67166819ab453bf2ffa222d77ff50bfbe1e08e7b7c54a100a3606fe1c158df94
[ -d "$M/splash/splash-1.9.1-arm64-macos26" ] || tar -xzf "$T" -C "$M/splash"

echo "== Scripts"
copiar "$AQUI/scripts/splash" "$M/splash/splash"; copiar "$AQUI/scripts/servir-splash.sh" "$M/splash/servir-splash.sh"
for f in servir-qwen4-ora.sh ajustar-contexto.py compilar-llama.sh despejar-mac.sh limpiar-cache-splash.sh; do copiar "$AQUI/scripts/$f" "$M/$f"; done
copiar "$AQUI/verificar.py" "$M/verificar.py"
chmod +x "$M/splash/splash" "$M/splash/servir-splash.sh" "$M/servir-qwen4-ora.sh" "$M/compilar-llama.sh" "$M/limpiar-cache-splash.sh"
"$M/splash/splash" --version

echo "== Borrador DFlash2 de Splash (754 MB)"
# Revisión fija, como los pesos. Splash busca el borrador en la caché de Hugging Face por la revisión que registra
# refs/main, así que se escribe a mano: sin esa referencia no lo encuentra.
REV_BORRADOR=c5a9152602aa9af9165e518f1df3aa09688217fe
HF_HUB_CACHE="$M/splash/hf" HF_HUB_DISABLE_TELEMETRY=1 "$M/splash/splash-1.9.1-arm64-macos26/python/bin/python3" -s -c "
from huggingface_hub import snapshot_download
print(' ', snapshot_download('incoai/Qwen4-35B-A3B-DFlash2', revision='$REV_BORRADOR', allow_patterns=['config.json', 'model.safetensors', 'LICENSE', 'README.md']))"
BORRADOR="$M/splash/hf/models--incoai--Qwen4-35B-A3B-DFlash2"
[ "$(shasum -a 256 "$BORRADOR/snapshots/$REV_BORRADOR/model.safetensors" | cut -d' ' -f1)" = "9b707b7f542bedc150929ccaa303f1d9a86214d9ea8dabdb24f09189373881a1" ] && echo "  bien: model.safetensors" || { echo "  FALLO: la huella del borrador no coincide"; exit 1; }
mkdir -p "$BORRADOR/refs"; printf '%s' "$REV_BORRADOR" > "$BORRADOR/refs/main"

echo "== Pesos de Ora 3.5bpw (27 GB) y proyectores de visión (1,8 GB)"
D="$M/gguf/Qwen4-35B-A3B-Ora-3.5bpw"
ORA="https://huggingface.co/oracomputing/Qwen4-35B-A3B-Ora-GGUF/resolve/9ec7eff2ded6ad0ed4b62ed43c0de63f1065e07b"
bajar "$ORA/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf" "$D/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf" 3073cfd6b0e88d4ee3130ce0dcf8cc6a2b472fe92a6e2f3ec15c44ea2ef9c857
bajar "$ORA/Qwen4-35B-A3B-Ora-3.5bpw-00002-of-00002.gguf" "$D/Qwen4-35B-A3B-Ora-3.5bpw-00002-of-00002.gguf" 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
bajar "https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/44ffdcf79f095f919c39039aec829d7591813fe9/mmproj-Qwen4-35B-A3B-BF16.gguf" "$D/mmproj-Qwen4-35B-A3B-BF16.gguf" 93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a
bajar "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/85a51187d937d87d799be9a10fa30732ee31432c/mmproj-F16.gguf" "$D/mmproj-F16.gguf" 3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6

if [ "$LLAMA" = 1 ]; then echo "== llama.cpp b13045 (respaldo)"; bash "$M/compilar-llama.sh" b13045; fi
if [ "$APP" = 1 ]; then
  echo "== App de la barra de menús"
  mkdir -p "$M/app-menu"; for f in Qwen4Menu.swift Info.plist construir.sh; do copiar "$AQUI/app-menu/$f" "$M/app-menu/$f"; done
  bash "$M/app-menu/construir.sh" && open "$HOME/Applications/Qwen4.app"
fi
echo
echo "Instalado. Siguiente paso:"
echo "  SINCRONIZAR=0 bash ~/models/splash/servir-splash.sh      # arranca en primer plano, puerto 8091"
echo "  python3 ~/models/verificar.py                            # en otra terminal: texto, herramienta e imagen"
echo "Los clientes se configuran a mano: ver clientes/README.md."
