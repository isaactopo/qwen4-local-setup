# Conectar los clientes

Todos usan lo mismo: API de OpenAI (Chat Completions) en `http://127.0.0.1:8091/v1`, modelo `qwen4`, sin clave.
El identificador del proveedor es `llamacpp` por historia; vale igual con Splash. Si el cliente exige una clave,
pon cualquier texto.

Antes de tocar un archivo de configuración, guarda una copia. Los fragmentos de esta carpeta se **añaden** a lo que
ya tenga la persona; no sustituyen el archivo entero.

| Cliente | Archivo | Fragmento | Cómo se usa |
|---|---|---|---|
| pi | `~/.pi/agent/models.json` | `pi-models.json` | `pi --model llamacpp/qwen4` |
| OpenCode | `~/.config/opencode/opencode.json` | `opencode.json` | `opencode run -m llamacpp/qwen4 "…"` |
| Codex | codex-router (ver abajo) | `codex-router.json` | `codex exec --model llamacpp/qwen4 "…"` |
| DeepSeek Harness | `~/.dsh/profiles/desktop/cordis.patch.yml` | `deepseek-harness.yml` | «Qwen4 (local)» en el selector |
| Freehand | `~/.freehand/config.json` y `models.json` | `freehand.json` | Conexión «Qwen4 (local)» |
| T3 Code | – | – | A través de su motor Pi o Codex, con el modelo de arriba |

## Contexto

Los ejemplos usan el perfil de Splash de 256K (262.144 tokens). Codex lleva un tope propio de 131.072 y compacta a
los 104.000: sus sesiones de herramientas se vuelven lentas y repetitivas si crecen hasta 208.000 antes de compactar.
DeepSeek Harness declara 270.336 por su fórmula de compactación.

Ningún cliente le pregunta al servidor cuánto contexto tiene. `~/models/ajustar-contexto.py` lo lee del servidor y lo
escribe en todos; `servir-splash.sh` y `servir-qwen4-ora.sh` lo ejecutan solos al arrancar (`SINCRONIZAR=0` lo evita).
Las sesiones ya abiertas conservan el valor que leyeron: hay que abrir una nueva.

## Notas por cliente

- **pi:** el selector de razonamiento (off, low, high, xhigh) funciona porque la entrada manda el nivel como
  argumento de la plantilla (`thinkingFormat: chat-template`). Con `--no-mcp --no-extensions --no-skills` el prompt
  ocupa unos 1.400 tokens.
- **OpenCode:** su prompt ocupa unos 17.000–21.000 tokens; el primer turno tarda unos 25 s y los siguientes van de
  la caché.
- **Codex:** hace falta [codex-router](https://github.com/duolahypercho/codex-router). Se da de alta con
  `./bin/model-router codex providers generic add llamacpp --name "Qwen4 (local)" --base-url http://127.0.0.1:8091/v1
  --adapter openai-chat --allow-private` y después se añade la entrada de `codex-router.json` a
  `~/.codex/codex-router/user-models.json`. Tres ajustes de esa entrada son imprescindibles: `searchTool` en modo
  `standalone` (si no, Codex manda todas las herramientas de los plugins y la petición no cabe),
  `supportsApplyPatchTool: false` y `multiAgentVersion: v1`. Publica los cambios con Codex cerrado. Si el modelo no
  sale en el selector, está oculto: `./bin/control picker set llamacpp/qwen4 show`.
- **DeepSeek Harness:** el `contextWindow` que se declara no es el real, a propósito. Su compactación reserva siempre
  65.536 + 8.192 tokens, así que se pone 0,75 × real + 73.728 (270.336 con 256K) para que compacte
  al 75 % del real. Lo calcula `ajustar-contexto.py`.
- **Freehand:** los niveles de razonamiento van en `models.json` (`efforts`), porque el servidor de llama.cpp rechaza
  medium y max. Cada sesión guarda una copia de su conexión: una sesión vieja sigue apuntando a donde se creó.
