#!/bin/bash
# Compila la app de la barra de menús y la instala en ~/Applications/Qwen4.app.
set -euo pipefail
cd "$(dirname "$0")"
APP="$HOME/Applications/Qwen4.app"
rm -rf build && mkdir -p build/Qwen4.app/Contents/MacOS
cp Info.plist build/Qwen4.app/Contents/Info.plist
swiftc -swift-version 5 -parse-as-library -O -target arm64-apple-macos14.0 Qwen4Menu.swift -o build/Qwen4.app/Contents/MacOS/Qwen4
codesign --force --deep -s - build/Qwen4.app
pkill -x Qwen4 2>/dev/null || true
mkdir -p "$HOME/Applications"; rm -rf "$APP"; cp -R build/Qwen4.app "$APP"
echo "instalada en $APP"
