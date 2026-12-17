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
ALTURA_MIN, ALTURA_MAX = 20.0, 1000.0
MARGEN_MIN, MARGEN_MAX = 3.0, 100.0
AVISO_MENOR = ("La medida exterior pedida es menor que el texto con el margen mínimo "
               f"({MARGEN_MIN:g} mm); sube el objetivo o acorta el texto.")


def _medir(d: Diseno, altura: float, margen: float) -> tuple[float, float]:
    from .conjunto import contorno_placa
    from shapely.ops import unary_union

    letras = maquetar(d.texto, d.fuente, altura, d.espaciado, d.tolerancia, d.interlineado, d.alineacion)
    d_medida = replace(d, altura=altura, placa_margen=margen)
    contorno = contorno_placa(unary_union([l.forma for l in letras]), d_medida)
    minx, miny, maxx, maxy = contorno.bounds
    return maxx - minx, maxy - miny


def _paso(d: Diseno, a0: float, m0: float, avisos: list[str]) -> tuple[float, float, float, float]:
    """Una vuelta del sistema lineal 2×2. El resultado siempre se acota a los
    rangos válidos de `altura`/`placa_margen` (los únicos valores que
    `validar()` acepta) y, si el sistema sale mal condicionado o el margen
    tuvo que acotarse y el resultado se pasa del objetivo, se encoge la
    altura para que el letrero quede DENTRO de lo pedido en vez de construir
    algo mucho más grande (p. ej. un texto casi cuadrado puede dejar casi
    singular la matriz, y un delta de altura enorme pasaría de largo).
    Devuelve (altura, margen, ancho, alto) ya medidos."""
    w0, h0 = _medir(d, a0, m0)
    w1, h1 = _medir(d, a0 + DELTA, m0)
    w2, h2 = _medir(d, a0, m0 + DELTA)
    jac = np.array([[(w1 - w0) / DELTA, (w2 - w0) / DELTA],
                    [(h1 - h0) / DELTA, (h2 - h0) / DELTA]])
    objetivo = np.array([d.ancho_objetivo_mm - w0, d.alto_objetivo_mm - h0])
    try:
        delta_a, delta_m = np.linalg.solve(jac, objetivo)
    except np.linalg.LinAlgError:
        delta_a, delta_m = 0.0, 0.0

    altura = a0 + delta_a
    margen = m0 + delta_m
    acotado = False
    if margen < MARGEN_MIN:
        if AVISO_MENOR not in avisos:
            avisos.append(AVISO_MENOR)
        margen = MARGEN_MIN
        acotado = True
    if margen > MARGEN_MAX:
        margen = MARGEN_MAX
        acotado = True
    altura_acotada = max(ALTURA_MIN, min(ALTURA_MAX, altura))
    if altura_acotada != altura:
        acotado = True
    altura = altura_acotada

    ancho, alto = _medir(d, altura, margen)
    # Si hizo falta acotar margen o altura, el resultado puede haberse pasado
    # mucho del objetivo (p. ej. altura al suelo con el margen que el sistema
    # pedía); en ese caso se encoge la altura para que quepa dentro de lo
    # pedido. El margen no escala con la altura (es un término aparte), así
    # que un solo paso proporcional no basta siempre: se repite unas pocas
    # veces hasta que quepa. Sin acotar nada, el pequeño margen de error de
    # una forma no lineal (p. ej. «ondulada») se deja para la segunda pasada
    # de `resolver()`, que lo corrige con una solución lineal nueva en vez de
    # con esta aproximación más basta.
    if acotado:
        for _ in range(5):
            factor = min(d.ancho_objetivo_mm / ancho if ancho > 0 else 1.0,
                         d.alto_objetivo_mm / alto if alto > 0 else 1.0, 1.0)
            if factor >= 1.0 - 1e-6:
                break
            nueva_altura = max(ALTURA_MIN, altura * factor)
            if abs(nueva_altura - altura) < 1e-6:
                break
            altura = nueva_altura
            ancho, alto = _medir(d, altura, margen)

    return altura, margen, ancho, alto


def resolver(d: Diseno) -> tuple[Diseno, list[str]]:
    """Si `ancho_objetivo_mm`/`alto_objetivo_mm` están activos, devuelve una
    copia de `d` con `altura` y `placa_margen` ajustados para alcanzar esa
    medida exterior; si no, devuelve `d` sin tocar. Solo tiene sentido cuando
    hay una placa o caja que medir por fuera (sobre placa común, o caja de
    luz); en cualquier otra configuración se avisa y se deja `d` igual."""
    if d.ancho_objetivo_mm <= 0 or d.alto_objetivo_mm <= 0:
        return d, []
    if d.conjunto != "placa" and d.estructura != "caja_luz":
        return d, ["La medida exterior objetivo solo se aplica con letras sobre placa común "
                   "o con estructura «caja de luz»; se ignora con esta configuración."]

    avisos: list[str] = []
    a0 = d.altura
    m0 = d.placa_margen
    altura, margen, ancho, alto = _paso(d, a0, m0, avisos)

    error = max(abs(ancho - d.ancho_objetivo_mm), abs(alto - d.alto_objetivo_mm))
    if error > TOLERANCIA_MM:
        altura, margen, ancho, alto = _paso(d, altura, margen, avisos)
        error = max(abs(ancho - d.ancho_objetivo_mm), abs(alto - d.alto_objetivo_mm))
        if error > TOLERANCIA_MM:
            avisos.append(f"No se alcanza la medida exacta con esta forma de placa; "
                          f"queda a {ancho:.1f}mm × {alto:.1f}mm.")

    return replace(d, altura=altura, placa_margen=margen), avisos
