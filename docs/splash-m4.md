# Qwen4 en el M4 Pro de 24 GB

18 de diciembre de 2026 · Actualizado el 20 de diciembre de 2026 · Qwen4-35B-A3B Ora 3.5bpw · GPU de 16 núcleos

## Perfil de uso diario

Arranca desde el menú Qwen4 o con `bash ~/models/splash/servir-splash.sh`. Splash 1.9.2 usa un presupuesto de 15 GiB para Metal, una solicitud a la vez (`CONCURRENCIA=2` admite dos) y 262.144 tokens de contexto (desde el 20 de diciembre de 2026; antes, 98.304 con la 1.8.2). Conserva la visión, DFlash2, KV nvfp4, los pesos originales de Ora y el puerto local 8091. El arranque utiliza la copia local del modelo y del borrador. El presupuesto de Metal excluye el resto de procesos del Mac.

El perfil de uso diario cambia el razonamiento de Xhigh a High. El [banco nocturno](benchmark-nocturno.md) del 11 de diciembre mostró que Xhigh tardaba más en las tareas con agentes sin mejorar los aciertos en esa muestra. Las seis pruebas cortas por perfil no bastan para generalizar esa diferencia. Cada cliente conserva su propia elección si envía el nivel explícitamente. Sigue disponible Xhigh en el menú.

## Mediciones en este Mac

[Mediciones por petición](../benchmarks/datos/2026-12-18/perfiles.json). Comparativa específica del ajuste de memoria, independiente de la batería canónica. Una pasada por perfil, en serie, con la app de escritorio de Codex abierta. Cachés de prefijos independientes. Misma entrada de 2.506 tokens en frío y 2.514 en el segundo turno, con 2.496 reutilizados. Se midió el tiempo hasta el primer token, incluido el razonamiento. Las dos solicitudes de lectura se limitaron a 200 tokens y terminaron por ese límite. La velocidad de generación es la mediana de seis respuestas completas de cálculo, Python y CSS con temperatura cero, tres en High y tres en Xhigh. La prueba mide velocidad, sin evaluar la calidad del código.

| Splash | Metal | Solicitudes simultáneas permitidas | Arranque | Lectura en frío | Primer token con caché | Generación | Pico de memoria GPU del sistema |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.8.0 | 16 GiB | 4 | Interrumpido | — | — | — | 15,68 GiB |
| 1.8.0 | 14 GiB | 4 | 8,61 s | 703 tok/s | 0,14 s | 89,9 tok/s | 13,93 GiB |
| 1.8.2 | 13 GiB | 2 | 9,84 s | 724 tok/s | 0,18 s | 81,5 tok/s | 12,82 GiB |
| 1.8.2 | 14 GiB | 2 | 8,85 s | 726 tok/s | 0,13 s | 97,9 tok/s | 13,63 GiB |
| 1.8.2 | 14 GiB | 4 | 9,09 s | 706 tok/s | 0,13 s | 100,7 tok/s | 13,71 GiB |
| **1.8.2** | **15 GiB** | **2** | **9,10 s** | **696 tok/s** | **0,10 s** | **113,3 tok/s** | **14,54 GiB** |

El perfil anterior de 16 GiB repitió el calentamiento durante más de 40 s. Se interrumpió al observar presión de memoria y un aumento del intercambio de 0,93 a 2,07 GiB. Por ello no hay una comparación directa de velocidad frente a la configuración anterior.

El perfil de 15 GiB generó más rápido en esta muestra y leyó el primer mensaje algo más despacio que el de 14 GiB. El tiempo de las ocho solicitudes sumó 20,23 s. El intercambio se mantuvo en 1,86 GiB en las muestras del perfil de 15 GiB. Las solicitudes se enviaron de una en una. Con más de dos solicitudes pendientes, las adicionales tendrán que esperar. La carga de otras aplicaciones puede cambiar los resultados.

## Comprobación en el puerto 8091

- La app detectó el servidor y los clientes ya estaban configurados a 96K. El arranque tardó 8,85 s.
- La sesión con documentación técnica hizo cuatro llamadas válidas a la herramienta de lectura, con las rutas solicitadas. Comenzó con 9.609 tokens y terminó con 12.777. El primer token tardó 13,84 s en frío y la mediana de las siete peticiones siguientes fue de 1,08 s. La generación promedió 84,7 tok/s. No se probó una conversación de 96K completa.
- La lectura de una captura de referencia tardó 4,9 s. Identificó el titular, los cinco elementos de navegación y el botón principal.
- Al reiniciar se recuperaron 11 puntos de restauración. Splash creó una caché distinta a la anterior, que sigue conservada en disco y ocupa unos 30 GiB. Las conversaciones antiguas pueden requerir una primera lectura completa.
- El servidor confirmó 300 s de inactividad. Con un plazo temporal de 8 s, liberó los pesos y el indicador de memoria libre de macOS pasó del 15 % al 73 %. Recargar los pesos tardó 1,01 s. La respuesta completa de cálculo tardó 2,94 s. El servidor quedó parado al terminar.

## Reparto de la memoria a 15 GiB

Segunda pasada del 18 de diciembre, con Splash 1.8.2, que sigue siendo la última versión publicada. La velocidad de generación depende de cuántos expertos caben en memoria. Splash lo indica al arrancar, en la línea `Routed experts stream from their files`. Cada variante se arrancó en el puerto 8094 con 15 GiB, 96K y caché vacía.

| Variante | Expertos en memoria | Resultado |
|---|---:|---|
| Perfil de uso diario | 60 % | Referencia |
| `--max-concurrent-requests 1` | 61 % | Descartada: pierde la segunda solicitud |
| `--state-format bf16` | 61 % | Descartada: cambia los cálculos |
| `--ple-memory 128M` | 61 % | Descartada |
| `--weights auto` | 60 % | Descartada: con Ora no ahorra memoria |
| `--expert-memory 8400M` | 65 % | Descartada: apaga la caché en SSD y atiende una sola solicitud |
| `--expert-memory 8700M` | — | No arranca a 96K |
| `--max-context 65536` | 60 % | Igual que a 96K |
| `VISION=0` | 67 % | Opcional: sin imágenes |

El reparto automático ya está en el límite y el perfil de uso diario no cambia.

[Batería canónica](../benchmarks/README.md) sin el banco de 12 tareas, tres pasadas seguidas. [Datos por pasada](../benchmarks/datos/2026-12-18/).

| Perfil | Lectura de 4.360 tokens | Lectura de 43.700 tokens | Generación, mediana de 60 | Generación en la sesión de 25 turnos | Intercambio máximo |
|---|---:|---:|---:|---:|---:|
| Uso diario | 745 tok/s | 717 tok/s | 106,1 tok/s | 81,0 tok/s | 5,64 GiB |
| Uso diario, repetición | 741 tok/s | 711 tok/s | 107,7 tok/s | 89,3 tok/s | 2,00 GiB |
| `VISION=0` | 682 tok/s | 700 tok/s | 118,3 tok/s | 101,2 tok/s | 6,68 GiB |

- Sin visión la mediana de las 60 respuestas cortas sube un 11 %. Las dos pasadas del perfil de uso diario difieren un 1,5 % en esa medida. La cifra sin visión es de una sola pasada.
- En la sesión de 25 turnos las dos pasadas del perfil de uso diario ya difieren un 10 %: 81,0 y 89,3 tok/s, 162 s y 108 s. Los 101,2 tok/s sin visión quedan por encima de ambas, sin margen para cuantificar la mejora.
- La pasada sin visión coincidió a las 23:17 con un intento de arrancar el servidor de uso diario en el puerto 8091, que falló por falta de memoria. El intento cayó durante las 60 respuestas cortas, después de las lecturas. Explica la mínima de generación, 14,9 tok/s, y el intercambio máximo. Las lecturas salieron entre un 2 % y un 8 % más lentas sin causa identificada.
- En la primera pasada el intercambio llegó a 5,64 GiB y la memoria de GPU del sistema a 16,7 GiB, frente a 2,00 y 14,87 GiB en la repetición. No se identificó la causa.
- Solo cabe un servidor: mientras la batería ocupa el puerto 8094, el de uso diario no arranca.
- Las tres sesiones de agente terminaron sin llamadas inválidas ni relecturas. La mediana del primer token fue de 0,9 a 1,0 s.
- El intento con 16 GiB empezó 5 s después de parar un servidor de 15 GiB, con 2,1 GiB de intercambio, y se abortó en el calentamiento por presión de memoria. No es una prueba limpia. Mantener 15 GiB se apoya en la prueba anterior.
- No se pasó el banco de 12 tareas ni una conversación cercana a 96K.
- Las dos primeras pasadas se hicieron con batería y la tercera enchufado.

## Splash 1.9.0 y contextos grandes (20 de diciembre de 2026)

El diario pasó a Splash 1.9.0 manteniendo su perfil (15 GiB, dos solicitudes, KV nvfp4, esfuerzo high), y la
1.8.2 quedó intacta como vuelta atrás. En la prueba aislada (16 GiB, 64K, xhigh, caché fría la primera vez
por el nuevo emparejamiento de frecuencias RoPE), la lectura subió un 6–7 % frente a la referencia de la
1.8.0 (777,6 / 773,2 / 760,7 tok/s a 2,6K / 17,5K / 42,7K tokens, y 761,7 tok/s a 61.755), el banco resolvió
12/12 sin truncar y la sesión de agente de 25 turnos tardó 99,6 s con 29 llamadas válidas y ninguna
relectura. El pero fue la presión de memoria a 16 GiB con las aplicaciones abiertas: el swap llegó a
21,8 GiB durante la fase de lecturas y no volvió a crecer después; por eso el diario se quedó en 15 GiB.

Con 15 GiB, las ventanas de 131.072, 196.608 y 262.144 arrancaron en unos 8 s (expertos al 61, 60 y 60 %)
y llenaron prompts del 88 % de la ventana:

| Ventana | Prompt largo | Lectura | Generación | Turno siguiente |
|---|---|---|---|---|
| 131.072 | 111.963 tokens | 745 tok/s | 63 tok/s | 111.936 en caché, primer token en 0,43 s |
| 196.608 | 170.580 tokens | 735 tok/s | 64 tok/s | 170.560 en caché, 0,41 s |
| 262.144 | 232.069 tokens | 723 tok/s | 56 tok/s | 232.064 en caché, 0,59 s |

El swap no creció en ninguna (1,34 GiB antes y después): el KV que no cabe residente vive en la caché de
SSD. La de 524.288 también arrancó (59 % de expertos) con un control de 45K a 757 tok/s, sin llenarla.
Por eso el perfil diario quedó a 262.144 tokens: el tamaño de ventana no penaliza el mismo prompt, y las
conversaciones largas continúan desde la caché sin releer.

## Splash 1.9.1 (21 de diciembre de 2026)

Misma lectura que la 1.9.0 y unos 6 % más de generación en este Mac. `--expert-file-cache` se queda apagado: no
mejoró nada medible y gasta memoria libre. El diario atiende una solicitud a la vez, porque dos sesiones largas en
paralelo se quitaban la memoria.

## Splash 1.9.2 (26 de diciembre de 2026)

Dos pasadas de la batería canónica con el perfil de uso diario (15 GiB, 262.144, KV nvfp4, high, una solicitud,
visión) y caché vacía, frente a la pasada de la 1.9.1 del 21 de diciembre:

| Medida | 1.9.1 | 1.9.2 (dos pasadas) |
|---|---:|---:|
| Expertos en memoria | 62 % | 71 % |
| Lectura, 2.606 / 43.704 tokens | 766 / 761 tok/s | 804–806 / 798 tok/s |
| Generación, mediana de 60 | 102,9 tok/s | 138,2 / 142,4 tok/s |
| Banco de 12 tareas | 12/12, 284 s | 12/12, 247 / 258 s |
| Sesión de 25 turnos sin el primer turno | 87,4 s | 77,4 / 75,4 s |
| Pico de memoria GPU del sistema | 14,41 GiB | 14,57 / 14,07 GiB |

- La 1.9.2 dedica a expertos la memoria del codificador de visión mientras no llega una imagen, y la reserva para
  peticiones largas mientras ninguna la usa. De ahí el 71 % y la generación más rápida, sin más memoria.
- En las dos pasadas, el primer turno de la sesión de 25 turnos releyó en frío su prompt (21,8 y 22,1 s) tras las
  12 tareas del banco; en la 1.9.1 venía de la caché. Una prueba aparte con caché vacía dio la misma reutilización
  en las dos versiones: una conversación nueva con el mismo prompt de sistema reutilizó 16.448 tokens en 0,1 s.
- La caché persistente arranca en frío una vez al pasar a la 1.9.2. Las sesiones de Codex compactadas por la 1.9.2
  necesitan la 1.9.2 o posterior para retomarse.
- La batería guarda desde esta versión los picos de memoria por fase (`memoria_fases`).

## Ajustes opcionales

Con el servidor parado, elige una de estas órdenes para una sesión. El menú conserva los valores habituales.

```sh
# Más margen para las demás aplicaciones
MEM=13G bash ~/models/splash/servir-splash.sh

# Mantener el modelo en memoria durante pausas más largas
INACTIVIDAD=15m bash ~/models/splash/servir-splash.sh

# Sin imágenes: un 11 % más de generación (118 frente a 107 tok/s)
VISION=0 bash ~/models/splash/servir-splash.sh

# Recortar la caché de prefijos si pasa de 20 GiB (primero en seco; con el servidor parado)
bash ~/models/limpiar-cache-splash.sh --dry-run
bash ~/models/limpiar-cache-splash.sh

# Parar Splash
bash ~/models/splash/servir-splash.sh parar
```
