# Problemas conocidos

| Síntoma | Causa | Qué hacer |
|---|---|---|
| Splash espera memoria durante el calentamiento | El presupuesto de Metal deja poco margen para las demás aplicaciones | Consulta `top -l 1 -o mem -n 8`. Con el servidor parado, prueba `MEM=13G bash ~/models/splash/servir-splash.sh` |
| Falta el borrador en modo local | La instalación está incompleta | Repite `bash instalar.sh` para recuperar y verificar los archivos |
| `ya hay un servidor en el puerto 8091` | Splash y llama.cpp comparten puerto y solo cabe uno | Parar el otro: `bash ~/models/splash/servir-splash.sh parar` o `bash ~/models/servir-qwen4-ora.sh parar` |
| Un cliente dice que la petición no cabe en el contexto | El cliente cree que hay más contexto que el servidor | `python3 ~/models/ajustar-contexto.py` y abrir una sesión nueva |
| Tras cambiar de motor, el primer turno tarda mucho | Las cachés de Splash y de llama.cpp no se comparten | Esperar: unos 100 s con 70.000 tokens en Splash |
| Con llama.cpp, un turno de cada pocos tarda un minuto | El estado no cabe en `--cache-ram 2048` y se relee la conversación | `CRAM=4096 bash ~/models/servir-qwen4-ora.sh` |
| Con llama.cpp, `Compute error` o `Insufficient Memory` | La GPU se quedó sin memoria (a 128K va muy justo) | Parar, cerrar aplicaciones y arrancar de nuevo, o usar 64K |
| La respuesta se corta | Los clientes están configurados con 8.192 tokens de salida | Pedir que continúe |
| Codex: `exceeds the available context size` | La entrada de codex-router ha perdido `searchTool: standalone` | Ver `clientes/README.md` |
| El modelo no aparece en el selector de Codex | codex-router da de alta los modelos nuevos como ocultos | `./bin/control picker set llamacpp/qwen4 show`, con Codex cerrado |
| Con codex-router instalado, en Codex no sale el último modelo de OpenAI | codex-router pide la lista de modelos con el `codex` que encuentra primero, y OpenAI la filtra por la versión del cliente: uno antiguo recibe la lista corta | Actualizar ese `codex` (`brew upgrade codex`) o indicar el de la app: `CODEX_BIN=/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex ./bin/refresh-catalog`, y reabrir Codex. Para que dure, añadir `CODEX_BIN` al entorno del servicio de codex-router |
| Un hilo de Codex o una sesión de Freehand no responde | Guarda el modelo o la conexión con que se creó | Elegir de nuevo «Qwen4 (local)» en ese hilo, o abrir uno nuevo |
| La primera petición tras una pausa tarda más | Splash libera los pesos tras cinco minutos de inactividad | Espera a que se recarguen o usa `INACTIVIDAD=15m` al arrancar |

## Cosas a tener en cuenta

- El binario de Splash lleva firma local, sin notarizar. El proyecto publica versiones cada pocos días; este setup
  fija la 1.9.0.
- La ficha de Ora pide llama.cpp b13045 o posterior. La b13033 también funcionó en las pruebas.
- El proyector de visión BF16 es el que publica ISTA-DASLab; el F16 es de Unsloth y solo lo usa llama.cpp por encima
  de 64K, cuando el codificador pasa a la CPU.
- La caché de prefijos de Splash puede ocupar hasta 32 GiB por caché. Al actualizar, la caché anterior puede seguir en disco. Se limita con `--max-cache-disk 16G` en `servir-splash.sh`. Para recortarla sin borrar lo útil está `~/models/limpiar-cache-splash.sh` (primero con `--dry-run`).
- Un modelo local no puede usar conectores de cuentas en la nube (los de claude.ai, por ejemplo). Solo los MCP
  configurados en el propio cliente.
