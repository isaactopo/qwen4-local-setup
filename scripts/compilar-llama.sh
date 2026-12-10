#!/bin/bash
# Compila una versión de llama.cpp junto a las que ya hay, sin tocarlas.
# Uso: bash ~/models/compilar-llama.sh b13045   -> ~/models/src/llama-b13045 y ~/models/bin/llama-b13045/llama-server
set -euo pipefail
T="$1"; S="$HOME/models/src/llama-$T"; B="$HOME/models/bin/llama-$T"
[ -x "$B/llama-server" ] && { echo "ya existe $B/llama-server"; exit 0; }
if [ ! -d "$S" ]; then git clone --depth 1 --branch "$T" --filter=blob:none https://github.com/ggml-org/llama.cpp "$S"; fi
cd "$S"
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
nice -n 19 cmake --build build --target llama-server -j 6
mkdir -p "$B"; cp build/bin/llama-server "$B/llama-server"; "$B/llama-server" --version 2>&1 | head -2
echo "instalado en $B/llama-server"
