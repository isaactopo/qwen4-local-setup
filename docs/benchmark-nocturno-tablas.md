# Benchmark nocturno: tablas completas

Generadas a partir de los resultados del 11 de diciembre de 2026. Ver `benchmark-nocturno.md` para la lectura.

## Servidor: arranque, verificación, lectura

| Config | Arranque | Humo | Lectura corta fría | 80%: tokens | 80%: lectura fría | 80%: 1.er token | Caliente | Aguja corta / 80% | Gen. | GPU máx | Libre mín | Swap máx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 32K off | 20.6 s | bien | 745.4 tok/s | 24154 | 729.5 tok/s | 33.14 s | 0.11 s | sí / sí | 64.1–139.4 | 14.68 | 11 % | 0.98 |
| 32K low | 9.3 s | bien | 743.4 tok/s | 24153 | 729.4 tok/s | 33.14 s | 0.11 s | sí / sí | 70.3–85.2 | 13.07 | 17 % | 0.98 |
| 32K high | 20.5 s | bien | 747.0 tok/s | 24153 | 729.6 tok/s | 33.13 s | 0.11 s | sí / sí | 71.2–85.6 | 14.65 | 11 % | 1.0 |
| 32K xhigh | 9.3 s | bien | 745.0 tok/s | 24155 | 729.7 tok/s | 33.13 s | 0.11 s | sí / no | 74.2–92.2 | 14.78 | 10 % | 0.98 |
| 64K off | 20.5 s | bien | 745.8 tok/s | 49504 | 713.0 tok/s | 69.48 s | 0.15 s | sí / sí | 66.9–140.5 | 14.53 | 12 % | 1.02 |
| 64K low | 9.3 s | bien | 746.1 tok/s | 49503 | 711.7 tok/s | 69.6 s | 0.17 s | sí / sí | 67.8–84.9 | 14.53 | 11 % | 1.02 |
| 64K high | 20.5 s | bien | 745.7 tok/s | 49503 | 712.6 tok/s | 69.51 s | 0.17 s | sí / no | 68.6–89.0 | 14.65 | 11 % | 1.51 |
| 64K xhigh | 9.3 s | bien | 743.4 tok/s | 49505 | 712.0 tok/s | 69.58 s | 0.18 s | sí / sí | 72.0–89.1 | 14.53 | 10 % | 1.01 |
| 96K off | 26.6 s | bien | 744.9 tok/s | 78522 | 702.1 tok/s | 111.91 s | 0.12 s | sí / sí | 63.5–162.8 | 14.82 | 10 % | 0.98 |
| 96K low | 9.3 s | bien | 744.1 tok/s | 78521 | 701.6 tok/s | 111.99 s | 0.14 s | no / sí | 65.9–87.3 | 14.82 | 10 % | 0.98 |
| 96K high | 26.5 s | bien | 744.2 tok/s | 78521 | 702.4 tok/s | 111.87 s | 0.13 s | sí / no | 74.0–82.2 | 14.82 | 11 % | 1.0 |
| 96K xhigh | 9.3 s | bien | 745.7 tok/s | 78523 | 702.7 tok/s | 111.81 s | 0.13 s | sí / sí | 72.5–91.7 | 13.61 | 15 % | 0.98 |
| 128K off | 20.5 s | bien | 740.2 tok/s | 107039 | 692.6 tok/s | 154.64 s | 0.16 s | sí / sí | 61.8–137.2 | 14.9 | 9 % | 1.49 |
| 128K low | 9.3 s | bien | 742.7 tok/s | 107039 | 692.7 tok/s | 154.63 s | 0.17 s | sí / sí | 66.4–93.5 | 15.03 | 9 % | 1.34 |
| 128K high | 9.3 s | bien | 731.4 tok/s | 107038 | 689.5 tok/s | 155.39 s | 0.18 s | sí / no | 67.6–88.8 | 15.15 | 9 % | 1.74 |
| 128K xhigh | 9.3 s | bien | 741.2 tok/s | 107040 | 692.8 tok/s | 154.59 s | 0.21 s | no / sí | 73.3–92.2 | 14.43 | 11 % | 1.32 |

## Banco de 12 tareas y sesión de 25 turnos

| Config | Fáciles | Media | Difíciles | Media | Tokens de salida (banco) | Agente: peticiones | Válidas / inválidas | Relecturas | Total | 1.er token mediana / máx | Gen. media | Tokens generados |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 32K off | 6/6 | 16.2 s | 6/6 | 22.2 s | 18658 | 25 | 0 / 0 | 0 | 18.9 s | 0.28 / 0.41 s | 126.7 | 1136 |
| 32K low | 6/6 | 17.4 s | 6/6 | 27.2 s | 21486 | 41 | 17 / 0 | 0 | 57.1 s | 0.5 / 1.44 s | 107.8 | 2659 |
| 32K high | 6/6 | 15.0 s | 6/6 | 28.0 s | 21528 | error | None / None | None | None s | None / None s | None | None |
|  | | | | | | error agente:  line 641, in http_error_default     raise HTTPError(req.full_url, code, msg, hdrs, fp) urllib.error.HTTPError: HTTP Error 400: Bad Request  | | | | | | |
| 32K xhigh | 5/6 | 42.4 s | 2/6 | 45.4 s | 46900 | error | None / None | None | None s | None / None s | None | None |
|  | | | | | | error agente:  line 641, in http_error_default     raise HTTPError(req.full_url, code, msg, hdrs, fp) urllib.error.HTTPError: HTTP Error 400: Bad Request  | | | | | | |
| 64K off | 6/6 | 13.4 s | 6/6 | 22.3 s | 16865 | 30 | 5 / 0 | 0 | 27.4 s | 0.3 / 1.23 s | 125.8 | 1500 |
| 64K low | 6/6 | 13.9 s | 6/6 | 24.5 s | 18770 | 48 | 23 / 0 | 0 | 62.2 s | 0.56 / 1.39 s | 104.3 | 2404 |
| 64K high | 6/6 | 13.7 s | 6/6 | 24.4 s | 18301 | 52 | 29 / 0 | 0 | 76.2 s | 1.12 / 1.4 s | 107.1 | 3175 |
| 64K xhigh | 4/6 | 42.0 s | 2/6 | 45.9 s | 46710 | 53 | 32 / 0 | 0 | 141.6 s | 1.22 / 2.05 s | 107.1 | 8671 |
| 96K off | 6/6 | 15.2 s | 6/6 | 21.7 s | 17255 | 33 | 8 / 0 | 0 | 29.1 s | 0.29 / 1.25 s | 119.6 | 1341 |
| 96K low | 6/6 | 15.3 s | 6/6 | 31.8 s | 21877 | 50 | 27 / 0 | 0 | 80.7 s | 1.05 / 1.65 s | 103.2 | 3486 |
| 96K high | 6/6 | 14.6 s | 6/6 | 24.4 s | 19161 | 52 | 28 / 0 | 0 | 71.0 s | 1.15 / 1.55 s | 111.7 | 2735 |
| 96K xhigh | 3/6 | 39.1 s | 3/6 | 53.6 s | 49654 | 54 | 32 / 0 | 0 | 147.6 s | 1.21 / 1.91 s | 98.4 | 8536 |
| 128K off | 6/6 | 14.8 s | 6/6 | 38.9 s | 18460 | 48 | 24 / 0 | 0 | 151.0 s | 1.11 / 2.35 s | 114.7 | 10928 |
| 128K low | 6/6 | 13.4 s | 6/6 | 27.8 s | 19449 | 50 | 26 / 0 | 0 | 92.1 s | 1.04 / 1.73 s | 103.4 | 2988 |
| 128K high | 6/6 | 14.7 s | 6/6 | 25.4 s | 19110 | 50 | 26 / 0 | 0 | 83.4 s | 1.03 / 1.41 s | 114.8 | 2521 |
| 128K xhigh | 5/6 | 41.8 s | 2/6 | 44.9 s | 47255 | 53 | 30 / 0 | 0 | 151.0 s | 1.18 / 2.28 s | 112.8 | 7981 |

## Harness: tareas correctas y segundos por tarea (pregunta / arreglar-test / informe / nueva-función)

| Config | pi | freehand | opencode | codex |
|---|---|---|---|---|
| 32K high | 4/4 · 2 / 6 / 4 / 14 | 4/4 · 8 / 21 / 14 / 73 | 3/4 · 13 / 603 / 366 / 386✗ | 4/4 · 42 / 26 / 18 / 29 |
| 64K off | 4/4 · 3 / 7 / 4 / 15 | 4/4 · 6 / 9 / 6 / 20 | 4/4 · 6 / 7 / 5 / 26 | 4/4 · 47 / 25 / 18 / 39 |
| 64K low | 4/4 · 3 / 6 / 3 / 14 | 4/4 · 7 / 10 / 23 / 76 | 4/4 · 8 / 16 / 8 / 42 | 4/4 · 12 / 17 / 15 / 44 |
| 64K high | 4/4 · 4 / 5 / 4 / 14 | 4/4 · 11 / 16 / 14 / 27 | 4/4 · 6 / 16 / 11 / 24 | 4/4 · 49 / 26 / 19 / 68 |
| 64K xhigh | 4/4 · 4 / 11 / 15 / 54 | 4/4 · 11 / 48 / 20 / 89 | 4/4 · 7 / 12 / 12 / 65 | 4/4 · 47 / 22 / 22 / 106 |
| 96K high | 4/4 · 4 / 7 / 4 / 24 | 4/4 · 7 / 16 / 14 / 46 | 4/4 · 15 / 17 / 9 / 36 | 4/4 · 27 / 22 / 18 / 26 |
| 128K off | 4/4 · 6 / 8 / 4 / 19 | 4/4 · 7 / 10 / 7 / 22 | 4/4 · 30 / 8 / 6 / 25 | 4/4 · 52 / 53 / 11 / 293 |
| 128K low | 4/4 · 4 / 6 / 4 / 21 | 4/4 · 7 / 9 / 7 / 41 | 4/4 · 17 / 12 / 6 / 47 | 4/4 · 47 / 21 / 25 / 30 |
| 128K high | 4/4 · 5 / 7 / 5 / 19 | 4/4 · 10 / 12 / 20 / 40 | 4/4 · 30 / 13 / 9 / 55 | 4/4 · 50 / 23 / 13 / 38 |
| 128K xhigh | 4/4 · 10 / 15 / 13 / 32 | 4/4 · 14 / 22 / 15 / 56 | 4/4 · 33 / 18 / 24 / 64 | 4/4 · 49 / 49 / 28 / 56 |

| Harness | Correctas | Tiempo medio por tarea | Peticiones por tarea | Tokens de salida por tarea |
|---|---|---|---|---|
| pi | 40/40 | 10.2 s | 5.0 | 742 |
| freehand | 40/40 | 22.3 s | 5.6 | 1601 |
| opencode | 39/40 | 52.8 s | 11.4 | 3921 |
| codex | 40/40 | 40.6 s | 8.6 | 1672 |

### Por tarea y por nivel de razonamiento (todos los harness)

| | Correctas | Tiempo medio |
|---|---|---|
| tarea pregunta | 40/40 | 18.1 s |
| tarea arreglar-test | 40/40 | 31.4 s |
| tarea informe | 40/40 | 21.0 s |
| tarea nueva-funcion | 39/40 | 55.4 s |
| esfuerzo off | 32/32 | 25.1 s |
| esfuerzo low | 32/32 | 19.0 s |
| esfuerzo high | 63/64 | 40.2 s |
| esfuerzo xhigh | 32/32 | 32.7 s |
| ctx 32K | 15/16 | 101.4 s |
| ctx 64K | 64/64 | 22.0 s |
| ctx 96K | 16/16 | 18.2 s |
| ctx 128K | 64/64 | 26.8 s |

### Fallos de harness

- 32K high · opencode · nueva-funcion · 386 s · pet=58 · escuento normal, 0%, 100%, redondeo y `ValueError` fuera de rango. 3. Ejecutar `python3 tests/test_descuento.py` y `python3 tests/test_precios.py` hasta que ambas pasen. 
