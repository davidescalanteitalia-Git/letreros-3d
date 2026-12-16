# Primer generador STL gratuito — experimento local

La rama `feat/stl-cad-gratis` introduce un generador CAD CLI independiente de la web. Usa [CadQuery](https://cadquery.readthedocs.io/en/stable/) (software libre), Python y una fuente instalada. **No se ha desplegado en producción y está pendiente de una ejecución con CadQuery y de prueba en Bambu Studio.**

## Requisitos
- Python compatible con la versión vigente de CadQuery.
- Fuente «DejaVu Sans» instalada o indicar otra fuente disponible.
- CadQuery instalado siguiendo su documentación.

## Instrucciones
En PowerShell, desde la raíz del repositorio:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install cadquery
python prototipos/cad/generar_letra.py --letra A --alto 120 --profundidad 35 --salida salida/A.stl
```

En Linux/macOS, sustituir activación por `source .venv/bin/activate` y `python3` según instalación.

Se exporta el archivo `A.stl` y un `A.json` con las medidas obtenidas. Abre el STL en Bambu Studio, verifica dimensiones en mm y prepara una prueba física con PETG y boquilla 0.4 mm. Si hay errores de tipografía, instala DejaVu Sans o selecciona una fuente instalada con `--fuente`.

## Alcance y limitaciones
- Acepta una letra, no palabras completas.
- Genera una extrusión sólida. La elección del porcentaje de relleno se realiza en Bambu Studio.
- No genera cuerpo hueco, tapas, LED ni despiece por cama.
- No convierte fuentes de Google Fonts a contornos, ni se ha probado automáticamente en la impresora.
- La altura se ajusta usando la bounding box calculada por el motor CAD; la anchura depende de la fuente.
- El usuario debe revisar STL en un laminador y confirmar que cabe en la A2L.
- Valores iniciales PETG: la boquilla es 0.4 mm; otros parámetros se deben ajustar en Bambu Studio.

## Costes
CadQuery, Python, Git y Bambu Studio no requieren suscripciones para este prototipo. El servidor Hetzner y cualquier otro servicio alojado pueden seguir teniendo costes de infraestructura. Ningún programa comercial de letreros es necesario.
