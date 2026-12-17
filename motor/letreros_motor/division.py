"""División de una pieza que no cabe en la cama.

Diseño propio de Letreros 3D Studio:
- Cortes verticales (perpendiculares al texto) situados donde la sección de
  material es más corta, evitando astillas (< 6 mm) y los puntos donde van el
  agujero de cable o los separadores.
- Si la pieza es más alta que la cama, primero se corta en franjas horizontales
  (filas 1, 2… de abajo arriba) con el mismo criterio, y cada franja se corta en
  vertical si hace falta (columnas A, B…). Una rejilla da partes A1, B1, A2…
- Macizas y placas: cola de milano en cada tramo cortado (macho hacia la
  derecha o hacia arriba; la hembra se agranda con la holgura).
- Huecas: corte recto + placa de empalme interior que se pega cruzando la junta
  (no se ve desde fuera y alinea las dos partes). Cada empalme se nombra con las
  dos partes que une (AB, 12, A1A2…).
"""
from __future__ import annotations

import math
import string
from dataclasses import dataclass, field

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

from .errores import ErrorEntrada
from .geometria import multipoligono, poligonos

MARGEN_CAMA = 2.0
ASTILLA = 6.0
EVITAR = 10.0  # mm alrededor de cable/separadores
COLA_PROF = 8.0  # profundidad de la cola de milano
EMPALME_ANCHO = 40.0  # ancho total de la placa de empalme (20 mm a cada lado)


@dataclass
class Plan:
    cortes: list[float]  # x de los cortes verticales (todas las filas)
    regiones: list[Polygon]  # una por parte
    regiones_hembra: list[Polygon]  # misma región con la holgura aplicada a las colas ajenas
    nombres: list[str]
    cortes_y: list[float] = field(default_factory=list)  # y de los cortes horizontales
    juntas: list[tuple[str, LineString]] = field(default_factory=list)  # (partes unidas, tramo del corte)
    avisos: list[str] = field(default_factory=list)  # avisos del corte escalonado (p. ej. astilla forzada)


def _cruces(forma: MultiPolygon, x: float) -> list[float]:
    miny, maxy = forma.bounds[1] - 1, forma.bounds[3] + 1
    inter = forma.intersection(LineString([(x, miny), (x, maxy)]))
    return [g.length for g in getattr(inter, "geoms", [inter]) if not g.is_empty and g.length > 1e-6]


def _intervalos(forma: MultiPolygon, x: float) -> list[tuple[float, float]]:
    miny, maxy = forma.bounds[1] - 1, forma.bounds[3] + 1
    inter = forma.intersection(LineString([(x, miny), (x, maxy)]))
    res = []
    for g in getattr(inter, "geoms", [inter]):
        if g.is_empty or g.length < 1e-6:
            continue
        ys = [c[1] for c in g.coords]
        res.append((min(ys), max(ys)))
    return res


def _espejo(g):
    """Intercambia x e y: así los cortes horizontales se calculan como verticales."""
    return affinity.affine_transform(g, [0, 1, 1, 0, 0, 0])


def limite_ancho(forma: MultiPolygon, cama, macizo: bool) -> float:
    """Ancho máximo de cada parte cuando solo se corta en vertical."""
    cx, cy, _ = cama
    alto = forma.bounds[3] - forma.bounds[1]
    extra = COLA_PROF if macizo else 0.0
    if alto <= cy - MARGEN_CAMA:
        return cx - MARGEN_CAMA - extra
    if alto <= cx - MARGEN_CAMA:
        return cy - MARGEN_CAMA - extra
    return 0.0  # hace falta cortar también en horizontal


def _plan_1d(forma, lim, macizo, holgura, evitar):
    """Cortes verticales de `forma` en partes de ancho ≤ lim. Devuelve (cortes, regiones, hembras)."""
    minx, _, maxx, _ = forma.bounds
    if maxx - minx <= lim:
        franja = box(minx - 60, forma.bounds[1] - 60, maxx + 60, forma.bounds[3] + 60)
        return [], [franja], [franja]
    n = max(2, math.ceil((maxx - minx) / lim))
    for _ in range(6):
        cortes = _elegir_cortes(forma, minx, maxx, lim, n, evitar)
        if cortes is not None:
            break
        n += 1
    else:
        raise ErrorEntrada("No se encontró una forma de dividir la pieza; reduce la altura.")
    regiones, hembras = _regiones(forma, cortes, macizo, holgura)
    return cortes, regiones, hembras


def _plan_1d_escalonado(forma, lim, macizo, holgura, puntos, renglones):
    """Como `_plan_1d`, pero con cada renglón de texto cortado por su cuenta
    (mismo número de piezas en todos) y unido en franjas de borde escalonado.

    `renglones` = [(y0, y1, letras)] de arriba hacia abajo; el corte de cada
    renglón se busca contra `letras` (las formas reales de esa línea, que sí
    tienen huecos entre caracteres), y la franja que de verdad se recorta de
    `forma` (el contorno de la placa/caja, sin huecos) se usa solo para
    construir las regiones. `puntos` = [(x, y)] de cable/separadores a evitar;
    cada renglón solo tiene en cuenta los puntos de SU propia línea (por y más
    cercano), para que un punto de una línea no estorbe el hueco de la otra.
    Los cortes de cada renglón se buscan con `_elegir_cortes_renglones`, que
    los ata todos a la MISMA ventana en cada columna: así la pieza que sale
    de unir las líneas en esa columna nunca mide más que `lim`, aunque cada
    línea elija un x distinto para su propio hueco.
    Devuelve (cortes, regiones, hembras, avisos, juntas) — `juntas` es una
    lista de LineString, una por cada corte, con el borde escalonado real
    (vertical en la x de cada renglón, con el salto horizontal en el límite
    entre líneas)."""
    minx, _, maxx, _ = forma.bounds
    if maxx - minx <= lim:
        franja = box(minx - 60, forma.bounds[1] - 60, maxx + 60, forma.bounds[3] + 60)
        return [], [franja], [franja], [], []

    rengs = list(renglones)
    centros = [(y0 + y1) / 2 for y0, y1, _ in rengs]
    # Límites de franja compartidos EXACTAMENTE entre renglones vecinos (en vez
    # de calcular el margen por separado en cada uno, lo que dejaba un hueco de
    # redondeo de punto flotante en el borde); el de arriba y el de abajo
    # llegan hasta el borde real de la placa, no a un margen fijo de 60 mm que
    # perdía en silencio lo que hubiera más allá (p. ej. con placa_margen > 60).
    limites = [forma.bounds[3]] + [(rengs[i][0] + rengs[i + 1][1]) / 2 for i in range(len(rengs) - 1)] + [forma.bounds[1]]

    def evitar_de(i):
        seleccionados = []
        for x, y in puntos:
            if y is None or min(range(len(rengs)), key=lambda j: abs(y - centros[j])) == i:
                seleccionados.append(x)
        return seleccionados

    def franja_de(i):
        caja = box(minx - 60, limites[i + 1], maxx + 60, limites[i])
        return multipoligono(forma.intersection(caja))

    franjas_renglon = [franja_de(i) for i in range(len(rengs))]
    letras_renglon = [r[2] for r in rengs]
    evitar_renglon = [evitar_de(i) for i in range(len(rengs))]

    n = max(2, math.ceil((maxx - minx) / lim))
    cortes_por_renglon = None
    for _ in range(6):
        intento = _elegir_cortes_renglones(letras_renglon, minx, maxx, lim, n, evitar_renglon)
        if intento is not None:
            cortes_por_renglon = intento
            break
        n += 1

    avisos = []
    if cortes_por_renglon is None:
        # No se encontró una ventana común para tantas columnas: se reparte el
        # ancho en partes iguales y se usa el MISMO corte en todas las líneas
        # (sin escalonado en este tramo) — así la unión de cada columna mide
        # exactamente ese ancho, nunca más que `lim`, aunque se pierda la
        # ventaja de buscar el hueco de cada línea por separado.
        n -= 1
        paso = (maxx - minx) / n
        cortes_iguales = [round(minx + paso * k, 2) for k in range(1, n)]
        cortes_por_renglon = [cortes_iguales for _ in rengs]
        avisos.append("Una línea del texto no tiene sitio para tantas piezas sin dejar "
                      "astillas; se forzó el mismo corte en todas las líneas.")

    columnas_por_renglon, hembras_por_renglon = [], []
    for fr, cortes in zip(franjas_renglon, cortes_por_renglon):
        reg, hem = _regiones(fr, cortes, macizo, holgura)
        # `_regiones` extiende cada franja ±60 mm en y (pensado para una sola
        # fila); aquí hay que recortarla de vuelta a la banda propia de este
        # renglón, o se cuela en la banda del renglón vecino al unir columnas.
        banda = box(-1e6, fr.bounds[1], 1e6, fr.bounds[3])
        columnas_por_renglon.append([multipoligono(r.intersection(banda)) for r in reg])
        hembras_por_renglon.append([multipoligono(h.intersection(banda)) for h in hem])

    regiones = [unary_union([columnas_por_renglon[i][k] for i in range(len(rengs))]) for k in range(n)]
    hembras = [unary_union([hembras_por_renglon[i][k] for i in range(len(rengs))]) for k in range(n)]
    cortes_repr = sorted({x for cortes in cortes_por_renglon for x in cortes})
    juntas = [_junta_escalonada([cortes[k] for cortes in cortes_por_renglon], limites) for k in range(n - 1)]
    return cortes_repr, regiones, hembras, avisos, juntas


def _junta_escalonada(xs: list[float], limites: list[float]) -> LineString:
    """LineString del borde escalonado de una junta entre dos columnas: baja
    en vertical por la x de cada renglón y salta en horizontal al límite
    entre líneas, para que la placa de empalme siga el corte real de cada
    línea en vez de una sola x global."""
    m = len(xs)
    puntos = [(xs[0], limites[0] + 1)]
    for i in range(m):
        puntos.append((xs[i], limites[i + 1] - (1 if i == m - 1 else 0)))
        if i < m - 1:
            puntos.append((xs[i + 1], limites[i + 1]))
    return LineString(puntos)


def _regiones(forma, cortes, macizo, holgura):
    """Franjas entre cortes verticales; en macizas, con cola de milano en cada tramo cortado."""
    minx, _, maxx, _ = forma.bounds
    bordes = [minx - 60, *cortes, maxx + 60]
    franjas = [box(bordes[i], forma.bounds[1] - 60, bordes[i + 1], forma.bounds[3] + 60) for i in range(len(bordes) - 1)]
    if not macizo:
        return franjas, franjas
    colas = [_colas(forma, x) for x in cortes]
    regiones, hembras = [], []
    for i, franja in enumerate(franjas):
        propia = colas[i] if i < len(colas) else Polygon()  # macho hacia la derecha
        ajena = colas[i - 1] if i > 0 else Polygon()  # hembra en el lado izquierdo
        regiones.append(unary_union([franja, propia]).difference(ajena))
        hembras.append(unary_union([franja, propia]).difference(ajena.buffer(holgura, join_style=2)))
    return regiones, hembras


def plan_forzado(forma: MultiPolygon, cortes: list[float], nombres: list[str], macizo: bool, holgura: float) -> Plan:
    """Plan con los cortes que elige el usuario (p. ej. una pieza cada 2 letras)."""
    regiones, hembras = _regiones(forma, cortes, macizo, holgura)
    miny, maxy = forma.bounds[1], forma.bounds[3]
    juntas = [(f"{nombres[k]}+{nombres[k + 1]}", LineString([(x, miny - 1), (x, maxy + 1)])) for k, x in enumerate(cortes)]
    return Plan(list(cortes), [multipoligono(r) for r in regiones], [multipoligono(h) for h in hembras], list(nombres),
                [], juntas)


def corte_estrecho(forma: MultiPolygon, x0: float, x1: float, evitar=()) -> float:
    """x entre x0 y x1 donde la pieza es más estrecha (sin astillas ni puntos a evitar)."""
    mejor, puntos = None, None
    x = x0
    while x <= x1 + 1e-9:
        longitudes = _cruces(forma, x)
        if longitudes:
            p = sum(longitudes) + 60 * sum(1 for L in longitudes if L < ASTILLA)
            p += sum(80 for e in evitar if abs(e - x) < EVITAR)
            if puntos is None or p < puntos:
                mejor, puntos = x, p
        x += 0.5
    return round(mejor if mejor is not None else (x0 + x1) / 2, 2)


def planificar(forma: MultiPolygon, cama, macizo: bool, holgura: float, puntos, renglones: tuple = ()) -> Plan:
    """Plan de corte. `puntos` = [(x, y)] de cable/separadores que no deben cortarse
    (por compatibilidad también acepta una lista de x). `renglones` = [(y0, y1, letras)]
    de cada línea de texto (y0/y1 el rango en y, letras la unión de sus formas reales);
    con más de uno Y la pieza cabiendo en una sola fila por ancho, cada línea se corta
    por su cuenta (ver `_plan_1d_escalonado`). Si hace falta más de una fila (la pieza
    no cabe ni por ancho ni por alto), esta mejora no se aplica — ver aviso más abajo."""
    puntos = [(p, None) if isinstance(p, (int, float)) else tuple(p) for p in puntos]
    evitar_x = [x for x, _ in puntos]
    evitar_y = [y for _, y in puntos if y is not None]
    cx, cy, _ = cama
    extra = COLA_PROF if macizo else 0.0
    minx, miny, maxx, maxy = forma.bounds
    lim = limite_ancho(forma, cama, macizo)

    if lim > 0:  # una sola fila: partes A, B, C…
        if len(renglones) > 1:
            cortes, regiones, hembras, avisos, segmentos = _plan_1d_escalonado(forma, lim, macizo, holgura, puntos, renglones)
            nombres = list(string.ascii_uppercase[: len(regiones)])
            juntas = [(nombres[k] + nombres[k + 1], seg) for k, seg in enumerate(segmentos)]
        else:
            cortes, regiones, hembras = _plan_1d(forma, lim, macizo, holgura, evitar_x)
            avisos = []
            nombres = list(string.ascii_uppercase[: len(regiones)])
            juntas = [(nombres[k] + nombres[k + 1], LineString([(x, miny - 1), (x, maxy + 1)])) for k, x in enumerate(cortes)]
        return Plan(cortes, [multipoligono(r) for r in regiones], [multipoligono(h) for h in hembras], nombres,
                    [], juntas, avisos)

    # Varias filas: franjas horizontales de alto ≤ lado corto de la cama, y cada franja en vertical.
    avisos_grid = []
    if len(renglones) > 1:
        avisos_grid.append("El letrero es demasiado alto para una sola fila en la cama: el corte "
                           "escalonado por línea de texto no se aplica aquí (solo cubre el caso de "
                           "una fila); puede que alguna letra quede partida entre piezas.")
    lim_alto = min(cx, cy) - MARGEN_CAMA - extra - 1.0
    lim_ancho = max(cx, cy) - MARGEN_CAMA - extra
    espejada = multipoligono(_espejo(forma))
    cortes_y, filas, filas_h = _plan_1d(espejada, lim_alto, macizo, holgura, evitar_y)
    filas = [_espejo(f) for f in filas]
    filas_h = [_espejo(f) for f in filas_h]

    regiones, hembras, nombres, por_fila = [], [], [], []
    for n, (fila, fila_h) in enumerate(zip(filas, filas_h), start=1):
        trozo = multipoligono(forma.intersection(fila))
        if trozo.is_empty:
            por_fila.append([])
            continue
        cortes_x, cols, cols_h = _plan_1d(trozo, lim_ancho, macizo, holgura, evitar_x)
        una = len(cols) == 1
        propios = []
        for k, (col, col_h) in enumerate(zip(cols, cols_h)):
            nombre = str(n) if una else f"{string.ascii_uppercase[k]}{n}"
            regiones.append(multipoligono(fila.intersection(col)))
            hembras.append(multipoligono(fila_h.intersection(col_h)))
            nombres.append(nombre)
            propios.append(nombre)
        por_fila.append(cortes_x)
    juntas: list[tuple[str, LineString]] = []
    # juntas verticales dentro de cada fila
    for n, cortes_x in enumerate(por_fila, start=1):
        y0 = cortes_y[n - 2] if n > 1 else miny - 1
        y1 = cortes_y[n - 1] if n - 1 < len(cortes_y) else maxy + 1
        for x in cortes_x:
            juntas.append((_nombre_junta(regiones, nombres, (x - 1, (y0 + y1) / 2), (x + 1, (y0 + y1) / 2)),
                           LineString([(x, y0), (x, y1)])))
    # juntas horizontales, troceadas por los cortes verticales de las dos filas vecinas
    for n, y in enumerate(cortes_y, start=1):
        xs = sorted({minx - 1, maxx + 1, *por_fila[n - 1], *(por_fila[n] if n < len(por_fila) else [])})
        for a, b in zip(xs, xs[1:]):
            m = (a + b) / 2
            juntas.append((_nombre_junta(regiones, nombres, (m, y - 1), (m, y + 1)), LineString([(a, y), (b, y)])))
    # Fuera las celdas sin material y los tramos de junta que no cruzan la pieza.
    vivas = [i for i, r in enumerate(regiones) if forma.intersection(r).area > 1.0]
    regiones, hembras, nombres = [regiones[i] for i in vivas], [hembras[i] for i in vivas], [nombres[i] for i in vivas]
    juntas = [(n, s) for n, s in juntas if s.intersection(forma).length > 1.0]
    todos_x = sorted({x for c in por_fila for x in c})
    return Plan(todos_x, regiones, hembras, nombres, list(cortes_y), juntas, avisos_grid)


def _nombre_junta(regiones, nombres, p1, p2) -> str:
    def parte(p):
        q = Point(p)
        for r, nom in zip(regiones, nombres):
            if r.contains(q):
                return nom
        return min(zip(regiones, nombres), key=lambda rn: rn[0].distance(q))[1]
    return parte(p1) + parte(p2)


def _mejor_x(forma, lo, hi, evitar_x):
    """Mejor x en [lo, hi] para `forma` (coste = ancho total cruzado + penalización
    por astilla/puntos a evitar). `lo <= hi` siempre produce un resultado: un
    cruce vacío (x cae en un hueco real, p.ej. entre dos letras sueltas) vale 0,
    el mejor coste posible, no queda fuera de la comparación."""
    mejor, puntos = None, None
    x = lo
    while x <= hi + 1e-9:
        longitudes = _cruces(forma, x)
        p = sum(longitudes) + 60 * sum(1 for L in longitudes if L < ASTILLA)
        p += sum(80 for e in evitar_x if abs(e - x) < EVITAR)
        if puntos is None or p < puntos:
            mejor, puntos = x, p
        x += 1.0
    return mejor


def _elegir_cortes(forma, minx, maxx, lim, n, evitar_x):
    cortes, inicio = [], minx
    for k in range(1, n):
        lo = max(inicio + 0.3 * lim, maxx - (n - k) * lim)
        hi = min(inicio + lim, maxx - 0.3 * lim)
        if lo > hi:
            return None
        mejor = _mejor_x(forma, lo, hi, evitar_x)
        cortes.append(round(mejor if mejor is not None else (lo + hi) / 2, 2))
        inicio = mejor if mejor is not None else (lo + hi) / 2
    if maxx - inicio > lim + 1e-6:
        return None
    return cortes


def _elegir_cortes_renglones(formas, minx, maxx, lim, n, evitar_por_forma):
    """Como `_elegir_cortes`, pero para varias formas (una por renglón) a la
    vez: cada una elige su propio mejor x, pero todas dentro de LA MISMA
    ventana en cada columna — así la pieza que resulta de unir todos los
    renglones en esa columna nunca mide más de `lim` de ancho, aunque cada
    renglón tenga su hueco en un x distinto (a diferencia de llamar a
    `_elegir_cortes` por separado para cada una, donde esa garantía solo vale
    DENTRO de cada renglón, no para la unión de todos). Devuelve una lista de
    listas de cortes (una por forma) o None si no es geométricamente posible."""
    cortes_por_forma = [[] for _ in formas]
    inicio = minx
    for k in range(1, n):
        lo = max(inicio + 0.3 * lim, maxx - (n - k) * lim)
        hi = min(inicio + lim, maxx - 0.3 * lim)
        if lo > hi:
            return None
        for forma, evitar_x, cortes in zip(formas, evitar_por_forma, cortes_por_forma):
            mejor = _mejor_x(forma, lo, hi, evitar_x)
            cortes.append(round(mejor if mejor is not None else (lo + hi) / 2, 2))
        inicio = lo
    if maxx - inicio > lim + 1e-6:
        return None
    return cortes_por_forma


def _colas(forma: MultiPolygon, x: float) -> Polygon:
    """Colas de milano macho que salen del corte x hacia la derecha, una por tramo cortado."""
    colas = []
    for y0, y1 in _intervalos(forma, x):
        largo = y1 - y0
        if largo < 12:
            continue
        cuello = min(largo * 0.35, 22.0)
        boca = cuello * 1.45
        prof = min(COLA_PROF, largo * 0.5)
        yc = (y0 + y1) / 2
        colas.append(Polygon([(x - 0.01, yc - cuello / 2), (x + prof, yc - boca / 2),
                              (x + prof, yc + boca / 2), (x - 0.01, yc + cuello / 2)]))
    return unary_union(colas) if colas else Polygon()


def empalmes(huecos: MultiPolygon, juntas, holgura: float) -> list[MultiPolygon]:
    """Placa interior por cada junta: la parte del hueco a ±20 mm del tramo de corte, encogida por la holgura.

    `juntas` = [(nombre, LineString)] del plan; por compatibilidad admite una lista de x (cortes verticales).
    """
    res = []
    for j in juntas:
        if isinstance(j, (int, float)):
            j = ("", LineString([(j, huecos.bounds[1] - 1), (j, huecos.bounds[3] + 1)]))
        _, seg = j
        r = EMPALME_ANCHO / 2
        zona_caja = seg.buffer(r, cap_style=2)
        zona = huecos.intersection(zona_caja)
        zona = multipoligono(zona.buffer(-max(holgura, 0.2), join_style=2))
        res.append(MultiPolygon([p for p in poligonos(zona) if p.area > 30]))
    return res
