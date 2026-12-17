# CLAUDE.md — Instrucciones para Claude Code

## Identidad del proyecto
Letreros 3D Studio, software independiente de rotulación y producción FDM. Usuario final de habla española. Repositorio: davidescalanteitalia-Git/letreros-3d, rama main. Sitio publicado: https://letreros.d4digitalstudio.it. Infraestructura: Coolify alojado en Hetzner; DNS mediante Cloudflare. No asumir que Claude tenga acceso a esos servicios o sus tokens.

## REALIDAD VERIFICADA (2026-10-25)
- `index.html` v0.8: editor en español + pestaña Fabricar STL conectada a la API (comprobar, visor 3D three.js con geometría real, ZIP de piezas, probeta). Vista SVG sigue siendo ilustrativa.
- `servidor/`: FastAPI que sirve index.html y la API (/api/salud, /api/opciones, /api/comprobar, /api/modelo, /api/letrero, /api/probeta); clave opcional LETREROS_CLAVE, límites de tamaño/tiempo/IP, CSP. three.js 0.170 local en servidor/estaticos/vendor (MIT).
- `Dockerfile`: python:3.13-slim, usuario no root, uvicorn en puerto 80, healthcheck /api/salud. Misma configuración de Coolify que antes.
- `docs/`: análisis comparativo y roadmaps; no equivale a código desarrollado.
- `config/PERFIL_A2L_PETG.md`: Bambu Lab A2L, boquilla 0.4 mm, PETG; medidas nominales 330×320×325 mm; corroborar antes de generar.
- `.github/workflows/verificar-coolify.yml`: prueba manual de conexión API solo lectura, con secreto COOLIFY_API_TOKEN; no despliega.
- Se observó despliegue de la v0.1 healthy en Coolify y una captura del sitio online; no afirmar que la v0.3 esté en producción sin comprobar versión publicada.
- `motor/` (M2, 2026-10-25): motor Python local (fontTools + shapely + manifold3d + trimesh). Texto de una línea con altura de mayúscula; estructuras maciza/caja/frontal (frente a presión)/halo (separadores); validaciones; probeta de holguras; STL por pieza + ficha.json + LEEME. 125 pruebas pytest + CI. M1 STL verificado abriendo en Bambu Studio (A 120×35 y 40×5).
- v0.5 (motor 0.3.0): 10 fuentes OFL en motor/fuentes (SHA-256, variables fijadas en memoria), HarfBuzz (uharfbuzz), conjunto individual/unidas/placa, división vertical automática (cola de milano en macizas, empalme interior en huecas), plantilla-montaje.svg 1:1, presupuesto. 192 pruebas.
- v0.6 (motor 0.4.0, rama feat/v06-lineas-3mf): varias líneas (alineación, interlineado), división en rejilla (horizontal + vertical), camas por material en 3MF (escrito a mano, 3MF Core) y contornos.dxf (ezdxf). Visor con «Ver camas de impresión». 3MF validado con lector propio y trimesh; falta abrirlo en Bambu Studio real.
- v0.7 (motor 0.5.0, rama feat/v07-estructuras-pro): estructuras lateral, doble, neon (base/placa con canal) y caja_luz (galce, guías, colgadores, difusor + máscara); plan de LED por filas, plan eléctrico desde W/m del usuario, fijaciones (insertos M4/pasantes). Cada Pieza lleva material y matriz de montaje (el visor usa esa pose). Sin verificar aún en pieza física.
- v0.8 (motor 0.6.0, rama feat/v08-piezas-unidas): letras_por_pieza (cortes forzados por grupos de letras, nombres ap/er/to, empalmes ap+er), tapas desplazadas que traban la junta, salida_cable inicio/fin (un solo agujero; puentes con hueco para cable).
- OJO despliegue: a 2026-10-30 la web publicada sigue en motor 0.2.0 (v0.4) aunque main tiene la v0.5: falta Redeploy en Coolify.
- v0.9 (motor 0.7.0, rama feat/borde-ondulado-y-separacion-luz): `placa_forma="ondulada"` añade un borde festoneado (lóbulos regulares, amplitud/periodo configurables) a la placa común, siempre abultando hacia fuera sobre el contorno de la silueta. `separar_letras` (solo en `caja_luz`) inserta tabiques internos entre letras contiguas y entre líneas de texto para compartimentar la tira LED y evitar fuga de luz entre caracteres; avisa si dos letras quedan demasiado juntas para el tabique. 224 pruebas motor (antes 214) + 31 pruebas servidor, sin regresiones. `index.html` actualizado con los controles correspondientes (selector de forma, amplitud/periodo, casilla «separar letras»). Sin verificar aún en pieza física; pendiente abrir PR (bloqueado por falta de acceso push en esta sesión a la hora de escribir esto).
- v0.11 (motor 0.8.0, rama feat/corte-escalonado): corte escalonado — un letrero de varias líneas (placa común o caja de luz) que cabe en una sola fila de la cama ya no se corta con una sola x global para toda la altura; cada renglón de texto busca su propio corte en SU hueco real entre letras (`Letra.renglones`, `conjunto.renglones_de`), con los cortes de todas las líneas atados a la misma ventana por columna (`division._elegir_cortes_renglones`) para que la pieza que sale de unir las líneas en esa columna nunca pase del límite de la cama, y las juntas/placas de empalme siguen el borde escalonado real (`division._junta_escalonada`), no solo la x de una línea. Si una línea no tiene sitio para tantas piezas sin astillas, se usa el mismo corte en todas en vez de partir una letra, y avisa. **No cubre el caso de varias filas** (letrero más alto que el lado corto de la cama, p. ej. el caso de ejemplo APERTO/BENVENUTO a partir de ~120mm de altura de letra): ahí sigue el corte en rejilla de siempre, y avisa de que esta mejora no se aplicó (puede partir una letra). Medida exterior objetivo: `Diseno.ancho_objetivo_mm`/`alto_objetivo_mm` (hay que poner los dos, o ninguno; solo con `conjunto="placa"` o `estructura="caja_luz"`, si no avisa y no hace nada) resuelven solos la altura de letra y el margen de la placa con un sistema lineal 2×2 (`medida_objetivo.resolver`), con refinamiento si la forma de placa no es lineal (p. ej. ondulada); el resultado siempre se acota a los rangos válidos de Diseno (altura 20–1000mm, margen 3–100mm) y se encoge si hace falta para no pasarse del objetivo pedido (importante con texto casi cuadrado, donde el sistema 2×2 puede salir mal condicionado), en vez de construir un letrero gigante sin avisar; si el objetivo pedido es menor que el texto con el margen mínimo, avisa y usa margen 3 (no 0, que no es un valor válido de placa_margen). Campos nuevos también en `index.html`/`web.py`. 267 pruebas (255 + 12 de `test_v11.py`), sin regresiones. Sin verificar aún en pieza física; pendiente abrir PR.
- No existe aún: logotipos SVG, base de datos ni cuentas.

## Trabajo esperado
1. Inspeccionar árbol, código y commits antes de cambiar nada; correr tests cuando existan.
2. Hacer auditoría de seguridad y arquitectura; priorizar prototipo real que cree STL verificable de UNA letra.
3. Separar vista previa decorativa de geometría CAD auténtica. Añadir controles de entradas y errores.
4. Implementar progresivamente: contornos tipográficos en mm → sólido extruido manifold → STL → caja hueca → tapa/fondo → pruebas PETG → conjuntos multi-letra/SVG → conectores y división → luz frontal/halo/doble/neón → costes y gestión.
5. Para cada función, definir pruebas automatizadas, muestras imprimibles, límites y documentación de uso. No declarar compatibilidad sin verificar en Bambu Studio.
6. Trabajar en rama nueva feat/*; hacer cambios pequeños, commits claros y PR. No sobrescribir main sin revisión del propietario.
7. Nunca activar despliegues automáticos, editar infraestructura, DNS, permisos o configuraciones de producción sin autorización explícita.
8. Nunca solicitar ni volcar claves API en chat, GitHub, logs, capturas o código. Usar secretos del proveedor con permisos mínimos. Claves expuestas anteriormente deben revocarse.

## Arquitectura futura propuesta, NO implementada
React + TypeScript + Three.js (editor real); FastAPI + Python + CadQuery/OpenCascade (motor sólido); generador STL, validación trimesh; modelos tipográficos vectorizados con licencias revisadas; backend separado en Coolify. Opcional: Supabase para cuentas e histórico, Cloudflare Access para privacidad, GitHub Actions CI. Diseñar antes de añadir servicios.

## Modalidades deseadas
Frontal iluminada; halo posterior; doble frontal + posterior; neonflex; caja hueca sin luz; corpórea maciza; frente opaco con cuerpo iluminado; conjuntos unidos; placa común; logotipos SVG. Deben parametrizarse sin prometer fabricación hasta tener motor CAD.

## Fuentes UI actuales
Montserrat, Poppins, Roboto, Oswald, Bebas Neue, Playfair Display, Lobster, Pacifico, Dancing Script, Great Vibes. La carga de Google Fonts en el navegador no suministra contornos deterministas para CAD. Revisar OFL/licencia y capacidad de trazos mínimos antes de implementar exportación.

## Impresora y prototipado
Bambu Lab A2L; boquilla 0.4 mm; PETG; cama nominal 330×320×325 mm. Margen XY 5 mm/lado y 0.25 mm holgura son HIPÓTESIS a calibrar. Probar una letra y diferentes holguras; evitar ajustes eléctricos y cálculos LED no fundamentados.

## Criterios mínimos de calidad
- Dimensiones reales, coherencia mm, STL manifold, contornos interiores preservados, pruebas unitarias, tests de extracción y slicer.
- Para letras largas: orientación, segmentación, uniones, mapa de montaje y cada pieza dentro del volumen real.
- Para exterior/LED: temperatura, UV, agua, disipación, fuente/alimentación y fijaciones verificadas.
- No copiar código, diseño UI exacto ni algoritmos de LetraMaker/otros productos propietarios.

## Documentación de referencia en el repo
Leer: `docs/GUIA_TRASPASO_CLAUDE_CODE.md`, `docs/01_ANALISIS_COMPETITIVO.md`, `docs/02_ESPECIFICACION_PROFESIONAL.md`, `docs/03_HOJA_DE_RUTA.md`, `docs/04_CATALOGO_FUNCIONAL.md`, `config/PERFIL_A2L_PETG.md`.

## Primera solicitud sugerida al agente
“Examina el repositorio completo y presenta un informe de discrepancias entre lo implementado y lo planificado. Propón arquitectura mínima y un PR pequeño para generar STL auténtico de una letra con pruebas. No despliegues en producción ni modifiques secrets, DNS o infraestructura.”
