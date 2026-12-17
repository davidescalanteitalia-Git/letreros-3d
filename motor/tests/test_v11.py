"""Pruebas v0.11: corte escalonado por línea de texto y medida exterior objetivo."""


def test_renglones_de_agrupa_por_linea():
    from letreros_motor.conjunto import renglones_de
    from letreros_motor.texto import Letra
    from shapely.geometry import MultiPolygon, box
    arriba = Letra(1, "A", MultiPolygon([box(0, 100, 20, 140)]), 0, linea=0)
    abajo = Letra(2, "B", MultiPolygon([box(0, 0, 20, 40)]), 0, linea=1)
    rengs = renglones_de([arriba, abajo])
    assert len(rengs) == 2
    assert rengs[0][0] > rengs[1][1]  # el renglón de arriba va primero y no se solapa con el de abajo
    assert rengs[0][2].equals(arriba.forma)  # tercer elemento: unión de las formas de esa línea
    assert rengs[1][2].equals(abajo.forma)


def test_planificar_escalonado_no_corta_letras():
    """Una forma con dos renglones cuyos huecos entre letras caen en x
    distintos: el corte de cada renglón debe caer en SU hueco, no en material."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar

    # Renglón de arriba: dos bloques (letras) con un hueco en x=71..73.
    arriba = [box(0, 100, 71, 140), box(73, 100, 150, 140)]
    # Renglón de abajo: hueco en x=77..79 (desplazado respecto al de arriba).
    abajo = [box(0, 0, 77, 40), box(79, 0, 150, 40)]
    # La placa en sí es un contorno sólido (como contorno_placa produce en la
    # app real): no tiene huecos entre letras, por eso el corte tiene que
    # buscarse contra las formas reales de cada renglón, no contra la placa.
    forma = MultiPolygon([box(0, 0, 150, 140)])
    renglones = ((100.0, 140.0, MultiPolygon(arriba)), (0.0, 40.0, MultiPolygon(abajo)))

    # cama=(90,400,325) con macizo=False (hueca, sin cola de milano: el corte
    # recto no tiene el bulto de la cola que podría pisar la letra vecina) →
    # lim = 90 - 2 (margen) = 88 mm; ancho total 150 mm → un corte, con
    # margen de búsqueda donde caen los dos huecos (en x distintos).
    plan = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25,
                       puntos=[], renglones=renglones)

    for region in plan.regiones:
        for bloque in [*arriba, *abajo]:
            trozo = region.intersection(bloque)
            # trozo.area ~0 es solo un borde que se toca (sin solapar área real);
            # lo que no puede pasar es un área intermedia (letra partida a la mitad).
            assert trozo.area < 1.0 or trozo.area > bloque.area - 1.0


def test_letrero_dos_lineas_no_corta_letras_reales():
    """Letrero de dos líneas real (tipo APERTO/BENVENUTO, caja de luz — el
    caso real del reporte original: "placa luminosa") dividido para la cama
    de la A2L: ninguna pieza debe partir una letra por la mitad.

    Se usa `estructura="caja_luz"` (cuerpo hueco, corte recto + empalme
    interior, sin cola de milano) porque ahí el corte en sí no lleva ningún
    bulto que pueda pisar la letra vecina — es la prueba limpia de que el
    corte cae en el hueco. Con `conjunto="placa"` (maciza, cola de milano)
    la mejora también elige mejor la x de cada línea, pero la cola de
    milano en sí (pensada para trabar piezas, no para esquivar letras)
    puede sobresalir unos mm sobre una letra vecina según lo apretado que
    esté el hueco; es una limitación física de ese sistema de unión, no
    algo que esta mejora pueda evitar del todo."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.proyecto import generar_letrero
    d, _ = validar(Diseno(texto="APERTO\nBENVENUTO", altura=110, estructura="caja_luz", fuente="bebas-neue"))
    proyecto = generar_letrero(d)
    caja = next(r for r in proyecto.letras if r.letra.caracter == "caja")
    piezas_cuerpo = [p for p in caja.piezas if p.rol == "cuerpo"]
    assert len(piezas_cuerpo) > 1  # confirma que de verdad se dividió en varias piezas
    for y0, y1, letras in caja.letra.renglones:
        for letra in letras.geoms:
            trozos_con_material = [p for p in piezas_cuerpo if p.huella.intersection(letra).area > 1.0]
            # la letra entera debe caer dentro de UNA sola pieza, nunca repartida entre dos
            assert len(trozos_con_material) == 1
            trozo = trozos_con_material[0].huella.intersection(letra)
            assert trozo.area > letra.area - 1.0


def test_medida_objetivo_requiere_los_dos_campos():
    from letreros_motor.diseno import Diseno, validar
    d, avisos = validar(Diseno(texto="HOLA", ancho_objetivo_mm=600.0))
    assert d.ancho_objetivo_mm == 0.0 and d.alto_objetivo_mm == 0.0
    assert any("ancho Y alto objetivo" in a for a in avisos)


def test_resolver_medida_objetivo_ancho_alto_exactos():
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    from letreros_motor.conjunto import contorno_placa
    from letreros_motor.texto import maquetar
    d, _ = validar(Diseno(texto="HOLA", estructura="caja", conjunto="placa",
                          placa_forma="rect", ancho_objetivo_mm=400.0, alto_objetivo_mm=120.0))
    resuelto, avisos = resolver(d)
    letras = maquetar(resuelto.texto, resuelto.fuente, resuelto.altura, resuelto.espaciado,
                      resuelto.tolerancia, resuelto.interlineado, resuelto.alineacion)
    from shapely.ops import unary_union
    contorno = contorno_placa(unary_union([l.forma for l in letras]), resuelto)
    minx, miny, maxx, maxy = contorno.bounds
    assert abs((maxx - minx) - 400.0) < 1.0
    assert abs((maxy - miny) - 120.0) < 1.0


def test_resolver_medida_objetivo_ondulada_converge_o_avisa():
    """placa_forma='ondulada' no es perfectamente lineal con el margen: debe
    quedar dentro de ~1 mm tras el refinamiento, o avisar en vez de fallar."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    from letreros_motor.conjunto import contorno_placa
    from letreros_motor.texto import maquetar
    from shapely.ops import unary_union
    d, _ = validar(Diseno(texto="HOLA", estructura="caja", conjunto="placa",
                          placa_forma="ondulada", ancho_objetivo_mm=400.0, alto_objetivo_mm=120.0))
    resuelto, avisos = resolver(d)
    letras = maquetar(resuelto.texto, resuelto.fuente, resuelto.altura, resuelto.espaciado,
                      resuelto.tolerancia, resuelto.interlineado, resuelto.alineacion)
    contorno = contorno_placa(unary_union([l.forma for l in letras]), resuelto)
    minx, miny, maxx, maxy = contorno.bounds
    dentro_de_tolerancia = abs((maxx - minx) - 400.0) < 1.0 and abs((maxy - miny) - 120.0) < 1.0
    assert dentro_de_tolerancia or any("No se alcanza la medida exacta" in a for a in avisos)
