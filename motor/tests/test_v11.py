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
