# Benchmark nocturno: contexto, razonamiento y harness (11 de diciembre de 2026)

Qwen4-35B-A3B Ora 3.5bpw con Splash 1.8.0 en un MacBook Pro M4 Pro de 24 GB, en el servidor real (puerto 8091, límite
de 16 GB, KV de 4 bits, caché persistente, visión cargada). 16 configuraciones: contexto de 32K, 64K, 96K y 128K con
razonamiento off, low, high y xhigh. Cuatro horas seguidas, de 00:17 a 04:18, con solo un editor abierto.

**Una pasada por configuración.** Las diferencias pequeñas entre celdas no son significativas; las tendencias que se
repiten en varias configuraciones, sí. Las tablas completas están en `benchmark-nocturno-tablas.md`; el harness y los
datos brutos, en `../benchmarks/`.

## Conclusiones

1. **La ventana de contexto no cuesta nada.** Entre 32K y 128K la velocidad de lectura (690–745 tok/s), la generación,
   la memoria de GPU (14,4–15,2 GB) y el arranque (9–27 s) son los mismos. Lo que cuesta es lo que se manda: leer
   107.000 tokens en frío tarda 155 s. Recomendación: **128K**.
2. **32K es poco para un harness.** OpenCode, cuyo prompt ocupa 17.000 tokens, entró en un bucle de compactación: 116
   peticiones y 10 minutos para arreglar un test, y una tarea fallada. La sesión de 25 turnos se pasa del contexto
   con high y xhigh (error 400). pi, Freehand y Codex sí terminaron a 32K.
3. **xhigh no aporta y sale caro.** En las tareas de los harness acertó lo mismo que los demás niveles (32/32) tardando
   un 60 % más y generando el doble de tokens. En el banco de 12 tareas cayó a 26/48 porque el razonamiento agota el
   límite de 4.096 tokens por paso del banco: todas las tareas falladas terminaron «truncadas», no mal resueltas.
4. **low y high empatan** en aciertos (32/32 y 48/48 en el banco) y en tiempo (19 y 21 s por tarea de harness).
   Recomendación: **high** por defecto; low si se quiere algo más de agilidad.
5. **off es el más rápido en tareas simples, pero más irregular.** Acertó todo (32/32 y 48/48), con una mediana de
   9,6 s por tarea. En la sesión de 25 turnos llamó a la herramienta mucho menos (0, 5 y 8 llamadas en tres de las
   cuatro pasadas, frente a 26–29 con high): respondió sin leer el archivo que se le pedía leer.
6. **Los cuatro harness funcionan.** 159 de 160 tareas correctas. El más rápido es pi, por el tamaño de su prompt.
7. **Sin relecturas ni llamadas inválidas** en ninguna configuración: el primer token de los turnos siguientes se
   mantuvo en 0,3–1,2 s de mediana, con un máximo de 2,4 s.

## Servidor por contexto

Valores iguales en los cuatro niveles de razonamiento, salvo donde se indica.

| | 32K | 64K | 96K | 128K |
|---|---|---|---|---|
| Arranque | 9–21 s | 9–21 s | 9–27 s | 9–21 s |
| Texto, herramienta e imagen | Bien | Bien | Bien | Bien |
| Lectura en frío, 3.000 tokens | 743–747 tok/s | 743–746 | 744–746 | 731–743 |
| Prompt al 80 % del contexto | 24.150 tokens | 49.500 | 78.500 | 107.000 |
| Lectura en frío de ese prompt | 730 tok/s | 712 | 702 | 690–693 |
| Primer token de ese prompt, en frío | 33 s | 70 s | 112 s | 155 s |
| El mismo prompt, con la caché caliente | 0,11 s | 0,15–0,18 s | 0,12–0,14 s | 0,16–0,21 s |
| GPU máxima | 13,1–14,8 GB | 14,5–14,7 GB | 13,6–14,8 GB | 14,4–15,2 GB |
| Memoria libre mínima | 10–17 % | 10–12 % | 10–15 % | 9–11 % |

**Dato escondido en mitad del prompt.** La prueba inserta una frase inventada en mitad del texto y después pregunta
por ella. En las 32 pruebas el modelo localizó la frase. En 26 respondió con el dato; en 6 la identificó pero no quiso
repetirla, porque le pareció una credencial colada en la documentación («no la he tratado como dato fiable»). Es un
defecto del diseño de la prueba, no un fallo de lectura: el dato es ficticio, pero se redactó con forma de código de
acceso. Con un dato neutro se mediría solo la lectura.

## Razonamiento

| | off | low | high | xhigh |
|---|---|---|---|---|
| Tareas de harness, 64K y 128K (32 por nivel) | 32/32 | 32/32 | 32/32 | 32/32 |
| Tiempo por tarea: media / mediana | 25,1 / 9,6 s | 19,0 / 14,3 s | 20,7 / 15,6 s | 32,7 / 22,4 s |
| Tokens de salida por tarea | 1.208 | 1.144 | 1.162 | 2.089 |
| Banco de 12 tareas, cuatro contextos (48 por nivel) | 48/48 | 48/48 | 48/48 | 26/48 (truncadas) |
| Tiempo medio por tarea del banco | 20,6 s | 21,4 s | 20,0 s | 44,4 s |
| Tokens de salida del banco | 71.000 | 82.000 | 78.000 | 191.000 |
| Sesión de 25 turnos a 128K: tiempo / llamadas | 151 s / 24 | 92 s / 26 | 83 s / 26 | 151 s / 30 |
| Sesión de 25 turnos a 64K: tiempo / llamadas | 27 s / 5 | 62 s / 23 | 76 s / 29 | 142 s / 32 |

La media de off está inflada por una sola tarea de Codex de 293 s (ver «Casos raros»).

## Harness

Cuatro tareas en un repositorio git temporal, cada una con comprobación objetiva: responder una pregunta sobre el
código, arreglar un test que falla, escribir un informe con el número de líneas de cada archivo y añadir una función
con sus pruebas. 10 configuraciones, 40 tareas por harness.

| | pi | Freehand | OpenCode | Codex |
|---|---|---|---|---|
| Correctas (las 10 configuraciones) | 40/40 | 40/40 | 39/40 | 40/40 |
| Tiempo medio por tarea, sin 32K | 10,6 s | 21,5 s | 20,7 s | 41,9 s |
| Mediana, sin 32K | 6,7 s | 14,5 s | 16,0 s | 27,7 s |
| Tamaño típico de la petición | 2.200 tokens | 2.700 | 17.600 | 25.200 |
| Media con off / low / high / xhigh | 8 / 8 / 8 / 19 s | 11 / 22 / 19 / 34 s | 14 / 20 / 20 / 29 s | 67 / 26 / 36 / 47 s |
| A 32K | 4/4, 2–14 s | 4/4, 8–73 s | 3/4, hasta 603 s | 4/4, 18–42 s |

- **Cómo se lanzó cada uno:** pi con `--no-mcp --no-extensions --no-skills`; OpenCode con `opencode run --auto` y su
  configuración completa; Codex con `codex exec --sandbox workspace-write` a través de codex-router; Freehand con
  `freehand -p`. El nivel de razonamiento se fijó en el servidor y, donde el harness lo permite, también en su opción.
- **T3 Code y DeepSeek Harness no se midieron:** no tienen modo sin interfaz. T3 Code usa por debajo los motores de pi
  y Codex.
- El único fallo fue OpenCode a 32K en la tarea de añadir una función, tras 58 peticiones.

## Casos raros

- **Codex, 128K, off, «añadir función»: 293 s.** Mandó una petición de 104.000 tokens de entrada, cuatro veces su
  tamaño habitual. Terminó bien. No se ha investigado la causa.
- **Banco difícil a 128K con off:** una tarea tardó 127 s (media de 38,9 s frente a 22 s en los otros contextos).
- **Arranques de 20–27 s** en algunas configuraciones frente a 9 s en otras: corresponden a la primera vez que Splash
  prepara la caché para ese contexto.

## Qué queda sin medir

- Repeticiones: todo es una pasada.
- Sesiones reales largas en cada harness; las tareas son cortas, de 3 a 12 peticiones.
- Calidad en trabajo de verdad: las comprobaciones son objetivas pero sencillas.
- El respaldo con llama.cpp en esta misma matriz.
- T3 Code y DeepSeek Harness.
