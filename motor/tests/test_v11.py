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
    ancho, alto = maxx - minx, maxy - miny
    dentro_de_tolerancia = abs(ancho - 400.0) < 1.0 and abs(alto - 120.0) < 1.0
    if not dentro_de_tolerancia:
        # Para esta forma no lineal, con este texto y este objetivo, el
        # algoritmo puede quedarse a unos mm del objetivo exacto tras las dos
        # pasadas de refinamiento: eso en sí no es un fallo. Lo que SÍ sería
        # un fallo es un aviso que no corresponda con lo medido de verdad
        # (una implementación que avisara siempre, con cualquier número, no
        # debe poder colar esta prueba) o un error grande sin avisar de nada.
        aviso = next((a for a in avisos if "No se alcanza la medida exacta" in a), None)
        assert aviso is not None
        assert f"{ancho:.1f}mm" in aviso and f"{alto:.1f}mm" in aviso
        assert abs(ancho - 400.0) < 15.0 and abs(alto - 120.0) < 15.0


def test_planificar_una_linea_no_cambia_con_renglones():
    """Con `renglones` vacío o de un solo elemento, el plan debe ser idéntico
    al camino de siempre (sin escalonado): revisión del caso de una sola línea."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar
    forma = MultiPolygon([box(0, 0, 150, 40)])
    sin = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25, puntos=[])
    con_vacio = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25, puntos=[], renglones=())
    con_uno = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25, puntos=[],
                         renglones=((0.0, 40.0, forma),))
    assert sin.cortes == con_vacio.cortes == con_uno.cortes


def test_planificar_escalonado_piezas_caben_en_la_cama():
    """Con 3 o más columnas, la pieza resultante de unir las dos líneas en
    cada columna no debe medir más que el límite de la cama, aunque cada
    línea elija un x distinto para su propio hueco (regresión: antes cada
    línea respetaba el límite POR SU CUENTA pero la unión de las dos podía
    pasarse)."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar
    # ancho total 240 mm, cama 90 mm hueca → lim = 88 mm: hacen falta 3 columnas.
    arriba = MultiPolygon([box(0, 100, 60, 140), box(68, 100, 140, 140), box(148, 100, 240, 140)])
    abajo = MultiPolygon([box(0, 0, 84, 40), box(92, 0, 164, 40), box(172, 0, 240, 40)])
    forma = MultiPolygon([box(0, 0, 240, 140)])
    renglones = ((100.0, 140.0, arriba), (0.0, 40.0, abajo))
    plan = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25, puntos=[], renglones=renglones)
    for region in plan.regiones:
        # las regiones se extienden ±60 mm fuera de la pieza real en los bordes
        # (como en `_plan_1d`); lo que importa es el trozo que de verdad lleva
        # material, igual que lo usa el código que arma la pieza final.
        pieza = region.intersection(forma)
        minx, _, maxx, _ = pieza.bounds
        assert maxx - minx <= 88.0 + 1e-6


def test_planificar_escalonado_margen_grande_no_pierde_material():
    """Con un margen de placa grande (> 60 mm), la franja de cada renglón debe
    llegar hasta el borde real de la placa/caja, no quedarse en los 60 mm
    fijos de antes (que perdían parte del contorno en silencio)."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.proyecto import generar_letrero
    from shapely.ops import unary_union
    d, _ = validar(Diseno(texto="APERTO\nBENVENUTO", altura=50, estructura="caja_luz",
                          fuente="bebas-neue", placa_margen=70.0))
    proyecto = generar_letrero(d)
    caja = next(r for r in proyecto.letras if r.letra.caracter == "caja")
    piezas = [p for p in caja.piezas if p.rol == "cuerpo"]
    cubierto = unary_union([p.huella for p in piezas])
    assert cubierto.area > caja.letra.forma.area - 1.0


def test_resolver_medida_objetivo_demasiado_pequena_avisa_y_margen_valido():
    """Objetivo menor que el texto con el margen mínimo: debe avisar y nunca
    dejar `placa_margen` por debajo de su mínimo válido (3 mm; el 0.0 de la
    letra del plan no es un valor válido de Diseno)."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    d, _ = validar(Diseno(texto="HOLA", estructura="caja", conjunto="placa",
                          placa_forma="rect", ancho_objetivo_mm=500.0, alto_objetivo_mm=120.0))
    resuelto, avisos = resolver(d)
    assert resuelto.placa_margen >= 3.0
    assert resuelto.altura >= 20.0
    assert any("menor que el texto" in a for a in avisos)


def test_resolver_medida_objetivo_texto_cuadrado_no_se_dispara():
    """Con un texto casi cuadrado (p. ej. una sola letra redonda) el sistema
    2×2 puede salir mal condicionado; el resultado debe quedarse dentro de
    los rangos válidos de Diseno y no pasarse mucho del objetivo pedido."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    from letreros_motor.conjunto import contorno_placa
    from letreros_motor.texto import maquetar
    from shapely.ops import unary_union
    d, _ = validar(Diseno(texto="O", estructura="caja", conjunto="placa",
                          placa_forma="rect", ancho_objetivo_mm=300.0, alto_objetivo_mm=200.0))
    resuelto, avisos = resolver(d)
    assert 20.0 <= resuelto.altura <= 1000.0
    assert 3.0 <= resuelto.placa_margen <= 100.0
    letras = maquetar(resuelto.texto, resuelto.fuente, resuelto.altura, resuelto.espaciado,
                      resuelto.tolerancia, resuelto.interlineado, resuelto.alineacion)
    contorno = contorno_placa(unary_union([l.forma for l in letras]), resuelto)
    minx, miny, maxx, maxy = contorno.bounds
    assert maxx - minx <= 300.0 + 1.0
    assert maxy - miny <= 200.0 + 1.0


def test_planificar_escalonado_junta_sigue_el_corte_real_de_cada_linea():
    """La junta (y la placa de empalme que se construye sobre ella) debe
    seguir el borde escalonado real: un tramo vertical en la x de CADA
    renglón, no solo la x de la línea con más cortes (eso dejaba la placa de
    empalme sin cruzar el corte de la otra línea cuando los x eran distintos)."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar
    arriba = MultiPolygon([box(0, 100, 71, 140), box(73, 100, 150, 140)])
    abajo = MultiPolygon([box(0, 0, 77, 40), box(79, 0, 150, 40)])
    forma = MultiPolygon([box(0, 0, 150, 140)])
    renglones = ((100.0, 140.0, arriba), (0.0, 40.0, abajo))
    plan = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=False, holgura=0.25, puntos=[], renglones=renglones)
    assert len(plan.juntas) == 1
    _, seg = plan.juntas[0]
    xs = {round(x, 1) for x, _ in seg.coords}
    # las dos líneas cortaron en huecos distintos (71..73 arriba, 77..79
    # abajo): la junta debe pasar por los dos x, no solo por uno.
    assert len(xs) == 2


def test_resolver_medida_objetivo_sin_placa_avisa_y_no_cambia():
    """Sin placa común ni caja de luz no hay nada que medir por fuera: debe
    avisar y dejar el diseño sin tocar."""
    from letreros_motor.diseno import Diseno, validar
    from letreros_motor.medida_objetivo import resolver
    d, _ = validar(Diseno(texto="HOLA", estructura="frontal", conjunto="individual",
                          ancho_objetivo_mm=400.0, alto_objetivo_mm=200.0))
    resuelto, avisos = resolver(d)
    assert resuelto.altura == d.altura
    assert resuelto.placa_margen == d.placa_margen
    assert any("placa" in a.lower() for a in avisos)
