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


def test_planificar_escalonado_no_corta_letras():
    """Una forma con dos renglones cuyos huecos entre letras caen en x
    distintos: el corte de cada renglón debe caer en SU hueco, no en material."""
    from shapely.geometry import MultiPolygon, box
    from letreros_motor.division import planificar

    # Renglón de arriba: dos bloques (letras) con un hueco en x=71..73.
    arriba = [box(0, 100, 71, 140), box(73, 100, 150, 140)]
    # Renglón de abajo: hueco en x=77..79 (desplazado respecto al de arriba).
    abajo = [box(0, 0, 77, 40), box(79, 0, 150, 40)]
    forma = MultiPolygon([*arriba, *abajo])
    renglones = ((100.0, 140.0), (0.0, 40.0))

    # cama=(90,400,325) con macizo=True → lim = 90 - 2 (margen) - 8 (cola) = 80 mm;
    # ancho total 150 mm → un corte, con 10 mm de margen de búsqueda [70, 80]
    # donde caen los dos huecos (en x distintos).
    plan = planificar(forma, cama=(90.0, 400.0, 325.0), macizo=True, holgura=0.25,
                       puntos=[], renglones=renglones)

    for region in plan.regiones:
        for bloque in [*arriba, *abajo]:
            trozo = region.intersection(bloque)
            # trozo.area ~0 es solo un borde que se toca (sin solapar área real);
            # lo que no puede pasar es un área intermedia (letra partida a la mitad).
            assert trozo.area < 1.0 or trozo.area > bloque.area - 1.0
