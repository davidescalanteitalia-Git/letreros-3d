import io
import json
import zipfile

import ezdxf
import numpy as np
import pytest
import trimesh

from letreros_motor import Diseno, exportar, generar_letrero
from letreros_motor.camas import contornos_dxf, leer_3mf, modelo_3mf


def test_reexportar_incluye_solo_las_camas_de_la_ficha(tmp_path):
    carpeta = tmp_path / "LUCY"
    anterior = generar_letrero(Diseno("LUCY", estructura="frontal", altura=120, cama=(165, 165, 325)))
    actual = generar_letrero(Diseno("LUCY", estructura="frontal", altura=120))
    assert len(anterior.camas()) > len(actual.camas())
    exportar(anterior, carpeta)
    with zipfile.ZipFile(exportar(actual, carpeta, comprimir=True)) as paquete:
        ficha = json.loads(paquete.read("LUCY/ficha.json"))
        assert {n for n in paquete.namelist() if n.endswith(".3mf")} == {
            f"LUCY/{c['archivo']}" for c in ficha["camas"]
        }


def test_3mf_conserva_vertices_cercanos_y_escapa_titulo():
    malla = trimesh.creation.box(extents=[1, 1, 0.00006])
    datos = modelo_3mf([("pieza", malla.vertices, malla.faces)], "Frente & tapa <A> ]]>")
    _, vertices, caras = leer_3mf(datos)[0]
    np.testing.assert_array_equal(vertices, malla.vertices)
    np.testing.assert_array_equal(caras, malla.faces)


@pytest.mark.parametrize("conjunto", ["individual", "placa"])
def test_dxf_neon_refleja_el_diametro_del_taladro(conjunto):
    proyecto = generar_letrero(Diseno(
        "O", estructura="neon", altura=80, profundidad=10, conjunto=conjunto, cable=12, neon_ancho=6,
    ))
    doc = ezdxf.read(io.StringIO(contornos_dxf(proyecto).decode("utf-8")))
    cable, = doc.modelspace().query('CIRCLE[layer=="CABLE"]')
    assert cable.dxf.radius == pytest.approx(3)


@pytest.mark.parametrize("texto, estructura, altura, profundidad", [
    ("O", "frontal", 80, 40),
    ("I", "frontal", 450, 40),
    ("W", "maciza", 550, 20),
    ("O", "doble", 80, 40),
])
def test_stl_exportado_conserva_solidos_y_medidas(tmp_path, texto, estructura, altura, profundidad):
    proyecto = generar_letrero(Diseno(texto, estructura=estructura, altura=altura, profundidad=profundidad))
    carpeta = exportar(proyecto, tmp_path / "letrero")
    for pieza in proyecto.piezas:
        malla = trimesh.load_mesh(carpeta / pieza.archivo)
        assert malla.is_volume, pieza.archivo
        assert malla.volume == pytest.approx(pieza.malla.volume, rel=1e-5)
        np.testing.assert_allclose(malla.extents, pieza.malla.extents, atol=1e-4)
