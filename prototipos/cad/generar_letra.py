"""Generador CAD mínimo de una letra sólida, en milímetros.

Uso: python generar_letra.py --letra A --alto 120 --profundidad 35 --salida salida/A.stl
Requiere CadQuery y una fuente instalada (por defecto DejaVu Sans).
No modifica la aplicación web ni Coolify.
"""
import argparse
import json
import math
from pathlib import Path

import cadquery as cq


def generar_letra(letra: str, alto_mm: float, profundidad_mm: float, fuente: str = "DejaVu Sans"):
    if len(letra) != 1 or not letra.isprintable() or letra.isspace():
        raise ValueError("Se necesita exactamente una letra visible.")
    if not (math.isfinite(alto_mm) and 5 <= alto_mm <= 1500):
        raise ValueError("Altura fuera del rango 5-1500 mm.")
    if not (math.isfinite(profundidad_mm) and 1 <= profundidad_mm <= 250):
        raise ValueError("Profundidad fuera del rango 1-250 mm.")
    if not fuente or len(fuente) > 100:
        raise ValueError("Nombre de fuente inválido.")

    # Una letra se construye en el plano XY y se extruye en Z.
    # Calibramos fontsize usando el alto real de la geometría, no puntos tipográficos.
    referencia = cq.Workplane("XY").text(
        letra, 100, profundidad_mm, font=fuente, halign="center", valign="center"
    )
    caja = referencia.val().BoundingBox()
    if caja.ylen <= 0:
        raise ValueError("La fuente no produjo contornos con altura.")
    tamano = 100 * alto_mm / caja.ylen
    modelo = cq.Workplane("XY").text(
        letra, tamano, profundidad_mm, font=fuente, halign="center", valign="center"
    )
    bbox = modelo.val().BoundingBox()
    if abs(bbox.ylen - alto_mm) > 0.05:
        raise RuntimeError("La altura generada no coincide con la solicitada.")
    if abs(bbox.zlen - profundidad_mm) > 0.05:
        raise RuntimeError("La profundidad generada no coincide con la solicitada.")
    return modelo, bbox


def main():
    parser = argparse.ArgumentParser(description="Generador STL gratis para Bambu Lab A2L")
    parser.add_argument("--letra", default="A", help="Una sola letra, por ejemplo A")
    parser.add_argument("--alto", type=float, default=120, help="Altura real en mm")
    parser.add_argument("--profundidad", type=float, default=35, help="Profundidad en mm")
    parser.add_argument("--fuente", default="DejaVu Sans", help="Fuente instalada en el sistema")
    parser.add_argument("--salida", default="salida/A.stl", help="Ruta del archivo STL")
    args = parser.parse_args()
    modelo, bbox = generar_letra(args.letra, args.alto, args.profundidad, args.fuente)
    salida = Path(args.salida)
    if salida.suffix.lower() != ".stl":
        parser.error("--salida debe terminar en .stl")
    salida.parent.mkdir(parents=True, exist_ok=True)
    modelo.export(str(salida), "STL")
    metadatos = {
        "letra": args.letra, "fuente": args.fuente, "unidad": "mm",
        "alto_mm": bbox.ylen, "ancho_mm": bbox.xlen, "profundidad_mm": bbox.zlen,
        "impresora": "Bambu Lab A2L", "boquilla_mm": 0.4,
        "material_preferido": "PETG",
        "nota": "Pieza maciza geométricamente; Bambu Studio decide el relleno."
    }
    salida.with_suffix(".json").write_text(json.dumps(metadatos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STL generado: {salida}")
    print(json.dumps(metadatos, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
