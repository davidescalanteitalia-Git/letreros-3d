import io
import json
import zipfile

import numpy as np
import pytest
import trimesh

from letreros_motor.camas import leer_3mf
from test_app import PROYECTO, cliente


@pytest.mark.parametrize("cambios, roles", [
    ({"letters": "O", "height": "80"}, {"cuerpo", "frente"}),
    ({"letters": "I", "height": "450"}, {"cuerpo", "frente", "empalme"}),
    ({"letters": "aperto", "font": "Pacifico", "height": "100", "layout": "connected",
      "letras_por_pieza": "2", "salida_cable": "inicio"}, {"cuerpo", "frente", "empalme"}),
])
def test_flujo_de_fabricacion(cliente, cambios, roles):
    datos = {**PROYECTO, **cambios}
    comprobar = cliente.post("/api/comprobar", json=datos)
    assert comprobar.status_code == 200
    informe = comprobar.json()
    assert informe["ancho_linea_mm"] == pytest.approx(0.42)
    piezas = {p["archivo"]: p for p in informe["piezas"]}
    assert {p["rol"] for p in piezas.values()} == roles
    assert all(p["fabricacion"]["cabe"] for p in piezas.values())

    descarga = cliente.post("/api/letrero", json=datos)
    assert descarga.status_code == 200
    with zipfile.ZipFile(io.BytesIO(descarga.content)) as paquete:
        fichas = [n for n in paquete.namelist() if n.endswith("/ficha.json")]
        ficha = json.loads(paquete.read(fichas[0]))
        objetos = {}
        for ruta in paquete.namelist():
            if ruta.endswith(".3mf"):
                for nombre, vertices, caras in leer_3mf(paquete.read(ruta)):
                    archivo = nombre + ".stl"
                    assert archivo not in objetos
                    assert trimesh.Trimesh(vertices, caras, process=False).is_volume
                    np.testing.assert_allclose(np.ptp(vertices, axis=0),
                                               piezas[archivo]["fabricacion"]["medidas_cama_mm"], atol=0.01)
                    objetos[archivo] = vertices
        assert objetos.keys() == piezas.keys()
        assert {p["archivo"]: p["fabricacion"] for p in ficha["piezas"]} == {
            n: p["fabricacion"] for n, p in piezas.items()
        }
        if cambios["letters"] == "aperto":
            assert sum(len(m["cable"]) for m in ficha["montaje"]) == 1


def test_avisa_si_el_canal_de_neon_limita_el_paso_del_cable(cliente):
    r = cliente.post("/api/comprobar", json={
        **PROYECTO, "letters": "O", "style": "neon", "depth": "10", "cable": "10", "neon_ancho": "6",
    })
    assert r.status_code == 200, r.text
    fabricacion = r.json()["piezas"][0]["fabricacion"]
    assert any("Ø6 mm" in a and "Ø10 mm" in a for a in fabricacion["avisos"])
