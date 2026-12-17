# Letreros 3D Studio

Aplicación propia para diseño y futura fabricación de letreros corpóreos impresos en 3D.

## Estado actual (v0.11)
**Web + motor en un solo contenedor.** `letreros.d4digitalstudio.it` sirve el editor (`index.html`) y la API del motor (`servidor/app.py`, FastAPI):
- Diseñar: texto, fuente, medidas, estructura; guardar/abrir proyecto JSON; boceto SVG.
- **Fabricar STL**: comprobar el diseño (medidas reales, peso PETG, metros de LED, avisos por letra), **visor 3D de la geometría real** (vista explotada, corte, luz encendida), descargar todas las piezas en ZIP (STL por pieza + `LEEME.txt` con montaje + `ficha.json`) y la probeta de holguras.
- **10 fuentes fabricables** (OFL): Montserrat, Poppins, Roboto, Oswald, Bebas Neue, Playfair Display, Lobster, Pacifico, Dancing Script y Great Vibes. Composición con **HarfBuzz**: kerning, ligaduras y enlaces de las manuscritas.
- **Construcción del conjunto**: letras sueltas · **unidas** (una pieza por palabra con puentes automáticos y barra inferior opcional) · **sobre placa común** (rectangular o silueta, siluetas grabadas para pegar cada letra, agujeros de fijación y de cable).
- **División automática por cama**: lo que no cabe se corta en vertical por los puntos más estrechos; macizas con cola de milano, huecas con placa de empalme interior; partes A, B, C….
- **Varias líneas** (hasta 4, alineación izquierda/centro/derecha e interlineado).
- **División en rejilla**: también en horizontal cuando la pieza es más alta que la cama (partes A1, B1, A2…; empalmes A1A2…).
- **Camas listas para Bambu Studio**: el ZIP trae `camas/cama-NN-opaco.3mf` y `…-difusor.3mf` con las piezas ya colocadas y separadas por filamento; el visor 3D tiene «Ver camas de impresión».
- **Contornos DXF 1:1** (`contornos.dxf`, mm) para cortar a láser el frente de metacrilato de la caja, vinilo o plantillas.
- **Plantilla de montaje 1:1** (`plantilla-montaje.svg`) y **presupuesto** de filamento y LED.
- **Letras unidas por piezas** (v0.8): elige cuántas letras lleva cada pieza (p. ej. «aperto» → ap · er · to). Las piezas se unen con cola de milano (macizas) o placa de empalme interior + **tapas desplazadas** que cruzan la junta (huecas); el cable pasa por dentro de los puentes y sale por **un solo agujero** al principio o al final.
- **8 estructuras**: frontal (frente a presión), halo (separadores), caja, maciza, **lateral iluminado** (frente opaco, cuerpo translúcido), **doble luz** (frente y trasera translúcidos, separadores metálicos), **neón flex** (base o placa común con canal a la medida del neón) y **caja de luz** (caja con galce, guías de tira, colgadores; difusor con letras en relieve + máscara calada a ras).
- **Luz e instalación**: filas de LED según la distancia a la cara, metros por letra, consumo, amperios, fuente con 20 % de margen y puntos de alimentación (con los W/m de tu tira).
- **Fijaciones**: torretas para inserto roscado M4, agujeros pasantes avellanados o colgadores, marcados en la plantilla de taladro.
- **Placa: borde ondulado** (v0.9): además de rectangular y silueta, la placa común admite un contorno festoneado en lóbulos regulares (amplitud y periodo ajustables), siempre abultando hacia fuera sin tocar las letras.
- **Caja de luz: separar letras** (v0.9): tabiques internos entre letras contiguas (y entre líneas de texto) para que cada una tenga su propio compartimento de tira LED y no haya fuga de luz entre caracteres; avisa si dos letras están demasiado juntas para el tabique.
- **Corte escalonado** (v0.11): en un letrero de varias líneas (placa común o caja de luz) que cabe en una sola fila de la cama por ancho, cada renglón de texto busca su propio corte en su hueco real entre letras, en vez de una sola x global para toda la altura; las juntas y placas de empalme siguen ese borde escalonado real (no solo la x de una línea). Si una línea no tiene sitio para tantas piezas sin dejar astillas, se usa el mismo corte en todas las líneas en vez de partir una letra, y avisa. **No cubre el caso de varias filas** (letrero más alto que el lado corto de la cama): ahí sigue el corte en rejilla de siempre y avisa de que esta mejora no se aplicó.
- **Medida exterior objetivo** (v0.11): en lugar de fijar la altura de letra y el margen a mano, se puede pedir el ancho y el alto exteriores que debe medir la placa/caja (hay que poner los dos, o ninguno; solo tiene efecto con placa común o caja de luz) y el motor calcula solo la altura y el margen con un sistema 2×2, acotados siempre a los rangos válidos (altura 20–1000 mm, margen 3–100 mm) y sin pasarse del objetivo pedido aunque el texto sea casi cuadrado o el objetivo pedido sea menor que el texto; avisa cuando no alcanza la medida exacta.

El motor también se usa sin web desde PowerShell: ver `motor/README.md`.

## Usar en local
```powershell
cd motor; python -m venv .venv; .venv\Scripts\activate; cd ..
pip install -r motor/requirements.txt -r servidor/requirements.txt
$env:PYTHONPATH="motor"; uvicorn servidor.app:app --port 8000
```
Abre http://localhost:8000. Pruebas: `python -m pytest -q motor/tests servidor/tests`.

## Producción (Coolify)
La configuración de Coolify **no cambia**: build pack Dockerfile, `/Dockerfile`, rama `main`, puerto interno **80**. El nuevo `Dockerfile` (Python 3.13 slim, usuario sin privilegios, healthcheck contra `/api/salud`) sustituye al nginx anterior. Tras fusionar en `main`, pulsar **Redeploy** si el despliegue automático no está activo.

Variables de entorno opcionales (Coolify → Environment Variables):
| Variable | Def. | Uso |
|---|---|---|
| `LETREROS_CLAVE` | vacío | Si se define, la API pide esta clave (la web la solicita una vez por sesión). Recomendado mientras el sitio sea público. |
| `LETREROS_CONCURRENCIA` | 2 | Trabajos de geometría simultáneos. |
| `LETREROS_PETICIONES_MIN` | 30 | Peticiones de generación por IP y minuto. |

Seguridad incluida: cabeceras CSP/nosniff/frame-deny, límite de tamaño de petición (20 kB) y de tiempo (90 s), límite por IP, sin documentación de API pública, three.js servido localmente (sin CDN). Para que solo tú accedas, la opción más sólida sigue siendo Cloudflare Access delante del dominio.

## Arquitectura futura
React + TypeScript + Three.js en frontend; FastAPI + motor CAD para export STL, bajo pruebas de medidas y validación de malla. Véase `docs/02_ESPECIFICACION_PROFESIONAL.md`.

## Pendiente
- Imprimir la probeta de holguras en PETG y fijar el valor por defecto real.
- Verificar en Bambu Studio y en pieza física las estructuras frontal y halo.
- Probar en pieza física la cola de milano, la placa de empalme y la rejilla; abrir las camas 3MF en Bambu Studio.
- Probar en pieza física: neón en su canal, caja de luz (encaje máscara/difusor), torretas de inserto.
- Logotipos SVG.
