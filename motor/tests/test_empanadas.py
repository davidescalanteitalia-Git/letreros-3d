import io
import json
import zipfile

import numpy as np
import manifold3d as m3d
import pytest
import trimesh

from letreros_motor.camas import leer_3mf
from letreros_motor.empanadas import EJE_Y, EJE_Z, exportar_molde, solidos_molde
from letreros_motor.errores import ErrorEntrada


@pytest.mark.parametrize("diametro", [100, 130, 160])
def test_molde_cierra_sin_colisiones_y_sello_encaja(diametro):
    solidos = solidos_molde(diametro, ("CARNE",))
    base, tapa = solidos["base"], solidos["tapa"]
    sello = solidos["sello-01"]
    # La tapa se gira 180° sobre el eje común al pasar de su posición de impresión a la cerrada.
    cerrada = tapa.rotate([0, 180, 0]).translate([0, 0, 2 * EJE_Z])
    assert (base ^ cerrada).volume() < 1e-5
    assert (base ^ sello).volume() < 1e-5
    assert (cerrada ^ sello).volume() < 1e-5
    assert all(len(s.decompose()) == 1 for s in solidos.values())
    eje = m3d.Manifold.cylinder(80, 2, 2, 48).rotate([0, 90, 0]).translate([-40, EJE_Y, EJE_Z])
    assert (base ^ eje).volume() < 1e-5 and (cerrada ^ eje).volume() < 1e-5
    pared_tubo = (m3d.Manifold.cylinder(80, 3.2, 3.2, 48).rotate([0, 90, 0])
                  .translate([-40, EJE_Y, EJE_Z]) - eje)
    assert (base ^ pared_tubo).volume() > 700
    assert (cerrada ^ pared_tubo).volume() > 350
    for angulo in range(15, 181, 15):
        posicion = (cerrada.translate([0, -EJE_Y, -EJE_Z]).rotate([angulo, 0, 0])
                    .translate([0, EJE_Y, EJE_Z]))
        assert (base ^ posicion).volume() < 1e-5


def test_exporta_mallas_y_sellos_separados(tmp_path):
    ruta = exportar_molde(tmp_path / "molde.zip", 130, ("CARNE", "QUESO"))
    with zipfile.ZipFile(ruta) as paquete:
        ficha = json.loads(paquete.read("ficha.json"))
        assert ficha["diametro_masa_mm"] == 130
        assert ficha["sellos"] == {"sello-00": "", "sello-01": "CARNE", "sello-02": "QUESO"}
        for nombre in ("base", "tapa", *ficha["sellos"]):
            stl = trimesh.load_mesh(io.BytesIO(paquete.read(f"{nombre}.stl")), file_type="stl")
            _, vertices, caras = leer_3mf(paquete.read(f"{nombre}.3mf"))[0]
            assert stl.is_volume
            assert trimesh.Trimesh(vertices, caras, process=False).is_volume
            assert np.ptp(vertices, axis=0).tolist() == pytest.approx(stl.extents, abs=1e-4)
            assert vertices.min(axis=0).tolist() == pytest.approx([5, 5, 0], abs=1e-4)


@pytest.mark.parametrize("diametro,textos", [(float("nan"), ()), (90, ()), (130, ("A\nB",)),
                                            (130, ("X" * 17,)), (130, ("",))])
def test_rechaza_parametros_fuera_de_rango(diametro, textos):
    with pytest.raises(ErrorEntrada):
        solidos_molde(diametro, textos)
