"""Prensa de empanadas paramétrica y sellos de relleno intercambiables."""
from __future__ import annotations

import argparse
import json
import math
import zipfile
from pathlib import Path

import manifold3d as m3d
import trimesh
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .camas import modelo_3mf
from .errores import ErrorEntrada, ErrorGeometria
from .geometria import a_trimesh, cilindro, prisma, unir
from .texto import maquetar

CARA = 18.0
EJE_Y = -8.0
EJE_Z = 19.2
RADIO_AGUJERO = 2.2


def _bisagra(segmentos):
    exteriores, agujeros = [], []
    for izq, der in segmentos:
        exteriores.extend((
            prisma(box(izq, EJE_Y - 4.5, der, 7), 0, EJE_Z),
            m3d.Manifold.cylinder(der - izq, 4.5, 4.5, 48)
            .rotate([0, 90, 0]).translate([izq, EJE_Y, EJE_Z]),
        ))
        agujeros.append(m3d.Manifold.cylinder(der - izq + 2, RADIO_AGUJERO, RADIO_AGUJERO, 48)
                        .rotate([0, 90, 0]).translate([izq - 1, EJE_Y, EJE_Z]))
    return unir(exteriores), unir(agujeros)


def _relieve(texto, ancho, centro):
    letras = maquetar(texto, "montserrat-bold", 10)
    forma = unary_union([letra.forma for letra in letras])
    x0, y0, x1, y1 = forma.bounds
    escala = min(ancho / (x1 - x0), 9 / (y1 - y0), 1)
    forma = affinity.translate(forma, -(x0 + x1) / 2, -(y0 + y1) / 2)
    # La impresión sobre la masa invierte la imagen.
    return affinity.translate(affinity.scale(forma, -escala, escala, origin=(0, 0)), yoff=centro)


def solidos_molde(diametro: float, textos: tuple[str, ...] = ()):
    """Devuelve los sólidos en posición de montaje abierto, con la cara hacia arriba."""
    if not math.isfinite(diametro) or not 100 <= diametro <= 160:
        raise ErrorEntrada("El diámetro del disco de masa debe estar entre 100 y 160 mm.")
    if len(textos) > 8:
        raise ErrorEntrada("Se pueden generar hasta ocho sellos con texto.")
    textos = tuple(t.strip(" ") for t in textos)
    if any(not t or len(t) > 16 or not t.isprintable() for t in textos):
        raise ErrorEntrada("Cada sello debe tener de 1 a 16 caracteres imprimibles en una línea.")

    radio = diametro / 2
    disco = Point(0, 0).buffer(radio + 2, quad_segs=48).intersection(box(-radio - 3, 0, radio + 3, radio + 3))
    cavidad = m3d.Manifold.sphere(1, 80).scale([radio - 8, radio - 8, 11]).translate([0, 0, CARA])
    cavidad = cavidad ^ prisma(box(-radio, -0.5, radio, radio), 0, CARA + 12)
    centro = radio * 0.39
    semiancho = min(26, radio * 0.40)
    asiento = Polygon([(-semiancho, centro - 9), (semiancho, centro - 9), (semiancho, centro + 5),
                         (semiancho - 4, centro + 9), (-semiancho, centro + 9)])
    base_bisagra, base_agujeros = _bisagra(((-34, -12), (12, 34)))
    tapa_bisagra, tapa_agujeros = _bisagra(((-11, 11),))

    # El tornillo de fijación queda fuera del disco de masa.
    tornillos = (-(radio + 4), radio + 4)
    orejas = unary_union([Point(x, 7).buffer(6, quad_segs=12) for x in tornillos])
    base = unir([prisma(disco.union(orejas), 0, CARA), base_bisagra])
    fijaciones = unir([cilindro(x, 7, 2.3, -1, CARA + 1) for x in tornillos])
    base = base - cavidad - base_agujeros - fijaciones
    base = base - prisma(asiento, 3.2, CARA + 1) - cilindro(0, centro, 2.8, -1, 4)

    mango = LineString([(0, radio - 5), (0, radio + 20)]).buffer(16, quad_segs=16)
    tapa = unir([prisma(disco.union(mango), 0, CARA), tapa_bisagra]) - cavidad - tapa_agujeros
    nervios = []
    radio_sello = radio - 4.5
    for i in range(1, 32):
        a = i * math.pi / 32
        extremos = [(r * math.cos(a), r * math.sin(a)) for r in (radio_sello - 2, radio_sello + 2)]
        nervios.append(prisma(LineString(extremos).buffer(0.65, quad_segs=6), CARA - 0.3, CARA + 0.8))
    tapa = unir([tapa, *nervios])

    encaje = asiento.buffer(-0.25, join_style=2)
    inserto = prisma(encaje, 3.2, CARA) - cavidad
    solidos = {"base": base, "tapa": tapa, "sello-00": inserto}
    for i, texto in enumerate(textos, 1):
        letras = prisma(_relieve(texto, 2 * semiancho - 9, centro), 3.2, CARA)
        letras = letras - cavidad.translate([0, 0, 0.8])
        solidos[f"sello-{i:02}"] = unir([inserto, letras])
    return solidos


def exportar_molde(ruta: str | Path, diametro: float, textos: tuple[str, ...] = ()) -> Path:
    """Escribe el prototipo en un ZIP nuevo, con una pieza por STL y por 3MF."""
    ruta = Path(ruta)
    solidos = solidos_molde(diametro, textos)
    mallas = {}
    for nombre, solido in solidos.items():
        malla = a_trimesh(solido)
        if not malla.is_volume or len(solido.decompose()) != 1:
            raise ErrorGeometria(f"{nombre}: se esperaba un sólido cerrado de una sola pieza.")
        malla.apply_translation(-malla.bounds[0])
        mallas[nombre] = malla
    ficha = {
        "diametro_masa_mm": diametro,
        "agujero_bisagra_mm": 2 * RADIO_AGUJERO,
        "sellos": {f"sello-{i:02}": texto.strip(" ") for i, texto in enumerate(("", *textos))},
        "dimensiones_mm": {n: [round(float(v), 2) for v in m.extents] for n, m in mallas.items()},
    }
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ruta, "x", zipfile.ZIP_DEFLATED) as paquete:
        for nombre, malla in mallas.items():
            paquete.writestr(f"{nombre}.stl", trimesh.exchange.stl.export_stl(malla))
            paquete.writestr(f"{nombre}.3mf", modelo_3mf([
                (nombre, malla.vertices + [5, 5, 0], malla.faces),
            ]))
        paquete.writestr("ficha.json", json.dumps(ficha, ensure_ascii=False, indent=2))
        paquete.writestr("LEEME.txt", GUIA)
    return ruta


GUIA = """MOLDE DE EMPANADAS · PROTOTIPO MECÁNICO

1. Importa los 3MF en Bambu Studio como modelos con el perfil A2L de 0,4 mm.
   Imprime una base, una tapa y los sellos que quieras ensayar, con las caras hacia arriba.
2. Pon ambas mitades con las caras enfrentadas y alinea los tres tramos de
   bisagra. Introduce un pasador liso de 4 mm y longitud útil de al menos
   68 mm. Retén ambos extremos por fuera sin apretar las mitades entre sí.
   Abre y cierra en vacío. Verifica los agujeros de fijación si montas la base.
3. Coloca un sello en el hueco de la base con la cara grabada hacia arriba.
   La esquina recortada señala la orientación. Para cambiar el sello, empújalo
   hacia arriba por el orificio inferior. El sello-00 no tiene texto.
4. Comprueba con material de ensayo el plegado, el repulgue y la lectura de la
   marca. El modelo sella el borde. Usa masa precortada si validas una versión alimentaria.

El PETG impreso se usa aquí para pruebas mecánicas. Para contacto con masa de
consumo, valida la aptitud alimentaria de la pieza terminada y su fabricación.
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genera un molde de empanadas y sellos en STL y 3MF.")
    parser.add_argument("--diametro", type=float, default=130, help="diámetro del disco de masa en mm")
    parser.add_argument("--sello", action="append", default=[], help="texto del sello; repetir para añadir otro")
    parser.add_argument("-o", "--salida", required=True, help="ruta de un ZIP nuevo")
    args = parser.parse_args(argv)
    try:
        destino = exportar_molde(args.salida, args.diametro, tuple(args.sello))
    except (ErrorEntrada, ErrorGeometria, OSError, ValueError) as error:
        parser.exit(2, f"Error: {error}\n")
    print(f"Molde y sellos en {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
