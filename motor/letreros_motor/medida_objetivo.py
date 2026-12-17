"""Resuelve altura de letra y margen de placa a partir de una medida exterior
objetivo (ancho × alto), pedida por el usuario en vez de darlos directamente.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .diseno import Diseno
from .texto import maquetar

DELTA = 50.0
TOLERANCIA_MM = 1.0


def _medir(d: Diseno, altura: float, margen: float) -> tuple[float, float]:
    from .conjunto import contorno_placa
    from shapely.ops import unary_union

    letras = maquetar(d.texto, d.fuente, altura, d.espaciado, d.tolerancia, d.interlineado, d.alineacion)
    d_medida = replace(d, altura=altura, placa_margen=margen)
    contorno = contorno_placa(unary_union([l.forma for l in letras]), d_medida)
    minx, miny, maxx, maxy = contorno.bounds
    return maxx - minx, maxy - miny


def _resolver_paso(d: Diseno, a0: float, m0: float) -> tuple[float, float, float, float]:
    """Una vuelta del sistema lineal 2×2. Devuelve (altura, margen, ancho, alto)."""
    w0, h0 = _medir(d, a0, m0)
    w1, h1 = _medir(d, a0 + DELTA, m0)
    w2, h2 = _medir(d, a0, m0 + DELTA)
    jac = np.array([[(w1 - w0) / DELTA, (w2 - w0) / DELTA],
                    [(h1 - h0) / DELTA, (h2 - h0) / DELTA]])
    objetivo = np.array([d.ancho_objetivo_mm - w0, d.alto_objetivo_mm - h0])
    delta_a, delta_m = np.linalg.solve(jac, objetivo)
    altura = max(10.0, a0 + delta_a)
    margen = m0 + delta_m
    return altura, margen


def resolver(d: Diseno) -> tuple[Diseno, list[str]]:
    """Si `ancho_objetivo_mm`/`alto_objetivo_mm` están activos, devuelve una
    copia de `d` con `altura` y `placa_margen` ajustados para alcanzar esa
    medida exterior; si no, devuelve `d` sin tocar."""
    if d.ancho_objetivo_mm <= 0 or d.alto_objetivo_mm <= 0:
        return d, []

    avisos = []
    a0 = d.altura or 100.0
    m0 = d.placa_margen
    altura, margen = _resolver_paso(d, a0, m0)
    if margen < 0:
        avisos.append("La medida exterior pedida es menor que el texto sin margen; "
                      "sube el objetivo o acorta el texto.")
        margen = 0.0

    ancho, alto = _medir(d, altura, margen)
    error = max(abs(ancho - d.ancho_objetivo_mm), abs(alto - d.alto_objetivo_mm))
    if error > TOLERANCIA_MM:
        altura, margen = _resolver_paso(d, altura, margen)
        if margen < 0:
            avisos.append("La medida exterior pedida es menor que el texto sin margen; "
                          "sube el objetivo o acorta el texto.")
            margen = 0.0
        ancho, alto = _medir(d, altura, margen)
        error = max(abs(ancho - d.ancho_objetivo_mm), abs(alto - d.alto_objetivo_mm))
        if error > TOLERANCIA_MM:
            avisos.append(f"No se alcanza la medida exacta con esta forma de placa; "
                          f"queda a {ancho:.1f}mm × {alto:.1f}mm.")

    return replace(d, altura=altura, placa_margen=margen), avisos
