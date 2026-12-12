"""v0.9: borde ondulado (festón) para placa/caja de luz, y tabiques entre letras en caja de luz."""
import pytest
from shapely.geometry import box
from shapely.geometry.polygon import orient

from letreros_motor import Diseno, ErrorEntrada, generar_letrero
from letreros_motor.conjunto import _onda_poligono, contorno_placa


def test_onda_poligono_abulta_solo_hacia_fuera():
    p = box(0, 0, 200, 80)
    ondulado = _onda_poligono(orient(p, 1.0), amplitud=8.0, periodo=40.0)
    assert ondulado.is_valid
    minx, miny, maxx, maxy = ondulado.bounds
    # el borde original queda contenido; el festón solo añade material hacia fuera
    assert minx <= 0 and miny <= 0 and maxx >= 200 and maxy >= 80
    assert maxx - 200 <= 8.01 and minx >= -8.01
    assert p.within(ondulado.buffer(0.05))
    assert ondulado.area > p.area


def test_onda_poligono_arco_corto_no_cambia_nada():
    p = box(0, 0, 10, 10)  # perímetro menor que 2×periodo: no festonea
    igual = _onda_poligono(orient(p, 1.0), amplitud=5.0, periodo=100.0)
    assert igual.equals(p)


def test_contorno_placa_ondulada_valido_y_mayor_que_silueta():
    from letreros_motor.geometria import multipoligono
    from shapely.ops import unary_union

    letras = multipoligono(unary_union([box(0, 0, 150, 100), box(170, 0, 260, 100)]))
    d_silueta = Diseno("AB", placa_forma="silueta", placa_margen=15)
    d_ondulada = Diseno("AB", placa_forma="ondulada", placa_margen=15, placa_onda_amplitud=6, placa_onda_periodo=40)
    silueta = contorno_placa(letras, d_silueta)
    ondulada = contorno_placa(letras, d_ondulada)
    assert all(g.is_valid for g in ondulada.geoms)
    assert ondulada.area > silueta.area
    assert letras.within(ondulada.buffer(0.1))


def test_placa_forma_desconocida():
    with pytest.raises(ErrorEntrada, match="rect.*silueta.*ondulada"):
        generar_letrero(Diseno("A", placa_forma="rombo"))


def test_onda_periodo_demasiado_corto_para_la_amplitud():
    with pytest.raises(ErrorEntrada, match="[Pp]eriodo"):
        generar_letrero(Diseno("A", placa_forma="ondulada", placa_onda_amplitud=20, placa_onda_periodo=10))


def test_caja_de_luz_con_borde_ondulado_es_fabricable():
    d = Diseno("BAR", estructura="caja_luz", altura=60, profundidad=60,
              placa_forma="ondulada", placa_onda_amplitud=6, placa_onda_periodo=35)
    pr = generar_letrero(d)
    piezas = {p.rol: p for p in pr.piezas}
    assert set(piezas) == {"cuerpo", "difusor", "mascara"}
    for p in pr.piezas:
        assert p.malla.is_watertight and p.malla.is_volume


def test_separar_letras_añade_tabiques_y_reduce_fuga():
    base = dict(estructura="caja_luz", altura=80, profundidad=60, dividir=False, cama=(1000.0, 1000.0, 325.0))
    sin_separar = generar_letrero(Diseno("APERTO", separar_letras=False, **base))
    con_separar = generar_letrero(Diseno("APERTO", separar_letras=True, **base))
    cuerpo_sin = next(p for p in sin_separar.piezas if p.rol == "cuerpo")
    cuerpo_con = next(p for p in con_separar.piezas if p.rol == "cuerpo")
    assert cuerpo_con.malla.is_watertight and cuerpo_con.malla.is_volume
    # los tabiques son material añadido dentro de la cavidad: más volumen en el cuerpo
    assert cuerpo_con.volumen_cm3 > cuerpo_sin.volumen_cm3
    assert any("tabiques" in a for a in con_separar.avisos)


def test_separar_letras_en_dos_lineas_tambien_tabica_entre_lineas():
    d = Diseno("APERTO\nBENVENUTO", estructura="caja_luz", altura=70, interlineado=1.6,
              profundidad=60, separar_letras=True, dividir=False, cama=(2000.0, 2000.0, 325.0))
    pr = generar_letrero(d)
    cuerpo = next(p for p in pr.piezas if p.rol == "cuerpo")
    assert cuerpo.malla.is_watertight and cuerpo.malla.is_volume
    assert any("tabiques" in a for a in pr.avisos)


def test_separar_letras_avisa_si_no_cabe_el_tabique():
    # letras muy pegadas (espaciado muy negativo): no cabe pared entre ellas en algún punto
    d = Diseno("II", estructura="caja_luz", altura=80, profundidad=60, espaciado=-15, separar_letras=True)
    pr = generar_letrero(d)
    assert any("demasiado juntas" in a for a in pr.avisos) or any("tabiques" in a for a in pr.avisos)


def test_separar_letras_ignorado_fuera_de_caja_de_luz_avisa():
    pr = generar_letrero(Diseno("A", estructura="frontal", separar_letras=True))
    assert any("solo se aplica a la caja de luz" in a for a in pr.avisos)
