# Medidas

El [perfil actual de Splash 1.8.2](splash-m4.md) se probó el 18 de diciembre de 2026 con 15 GiB y 96K.

## Resultados históricos

MacBook Pro M4 Pro, 24 GB, macOS 27.2. Hechas entre el 7 y el 10 de diciembre de 2026, casi todas con solo Finder y
un editor abiertos. **Son pocas pasadas** (una o dos por prueba): sirven para comparar, no como cifras exactas.

## Ora 3.5bpw con Splash 1.8.0 (perfil anterior)

Límite de 16 GB, KV de 4 bits, caché persistente, visión cargada.

| | 64K | 128K |
|---|---|---|
| Arranque del servidor | 9 s | 9 s |
| Expertos en memoria | 67 % | 67 % |
| GPU en reposo / máxima | 15,1 / 15,6 GB | 15,0 / 15,5 GB |
| Memoria libre mínima | 11 % | 11 % |
| Lectura en frío, unos 3.000 tokens | 734 tok/s | 729 tok/s |
| Lectura en frío, 40.000–50.000 tokens | 710 tok/s | 699 tok/s |
| Lectura en frío, 104.600 tokens | – | 688 tok/s (152 s hasta el primer token) |
| Mismo prompt con la caché caliente | 0,1–0,2 s | 0,2 s |
| Generación | 67–90 tok/s | 70–94 tok/s |
| Imagen | 4,3 s | 5,0 s |
| Banco de 12 tareas con herramientas | 12/12 | 12/12 |
| Sesión de agente de 25 turnos | 94 s, 0 relecturas | 78–101 s, 0 relecturas |

## El mismo modelo con llama.cpp (el respaldo)

| | b13033, 128K, `--cache-ram 4096` | b13045, 64K |
|---|---|---|
| Lectura | 394–424 tok/s | 389 tok/s con 47.500 tokens |
| Generación | 49–64 tok/s | 52–66 tok/s |
| Imagen | 24 s (codificador en la CPU) | 7,6–8,7 s (en la GPU) |
| GPU máxima | 16,9 GB | 16,5 GB |
| Banco de 12 tareas | 12/12 | no pasado |
| Sesión de 25 turnos | 171 s, 0 relecturas | no pasada |

Con `--cache-ram 2048`, llama.cpp relee la conversación entera tras cada petición aparte (un título, una
compactación) a partir de unos 20.000 tokens: 52–76 s cada vez. Con 4.096 no pasó hasta los 37.000 tokens probados.

## Comparaciones que llevaron a este setup

| Comparación | Resultado |
|---|---|
| Splash frente a llama.cpp, mismo GGUF | Splash lee 1,7 veces más rápido y genera en torno a 1,3 veces más |
| Ora 3.5bpw frente a ISTA IQ3_XXS, los dos en Splash | Leen igual; Ora genera en torno a un 10 % más rápido y ocupa 30 GB menos. Mismas tareas resueltas |
| OpenCode real, seis tareas (skills, un MCP, editar un repositorio) | 12/12 con los dos modelos, sin llamadas fallidas |

Lo que no se ha medido: calidad en sesiones largas reales, más de dos pasadas, y equipos con otra memoria.
