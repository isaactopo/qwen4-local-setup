# Qwen4 en el M4 Pro de 24 GB

18 de diciembre de 2026 · Qwen4-35B-A3B Ora 3.5bpw · GPU de 16 núcleos

## Perfil de uso diario

Arranca desde el menú Qwen4 o con `bash ~/models/splash/servir-splash.sh`. Splash 1.8.2 usa un presupuesto de 15 GiB para Metal, dos solicitudes simultáneas y 98.304 tokens de contexto. Conserva la visión, DFlash2, KV nvfp4, los pesos originales de Ora y el puerto local 8091. El arranque utiliza la copia local del modelo y del borrador. El presupuesto de Metal excluye el resto de procesos del Mac.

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

## Ajustes opcionales

Con el servidor parado, elige una de estas órdenes para una sesión. El menú conserva los valores habituales.

```sh
# Más margen para las demás aplicaciones
MEM=13G bash ~/models/splash/servir-splash.sh

# Mantener el modelo en memoria durante pausas más largas
INACTIVIDAD=15m bash ~/models/splash/servir-splash.sh

# Parar Splash
bash ~/models/splash/servir-splash.sh parar
```
