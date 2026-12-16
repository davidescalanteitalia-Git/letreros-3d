"""Pruebas iniciales. Ejecutar python -m unittest discover -s prototipos/cad -p 'test_*.py'."""
import unittest
from generar_letra import generar_letra


class PruebasGenerador(unittest.TestCase):
    def test_letra_A_medidas(self):
        modelo, bbox = generar_letra("A", 120, 35)
        self.assertAlmostEqual(bbox.ylen, 120, delta=0.05)
        self.assertAlmostEqual(bbox.zlen, 35, delta=0.05)
        self.assertGreater(bbox.xlen, 0)
        self.assertTrue(modelo.val().isValid())

    def test_no_acepta_palabra(self):
        with self.assertRaises(ValueError):
            generar_letra("HOLA", 120, 35)

    def test_no_acepta_altura_invalida(self):
        with self.assertRaises(ValueError):
            generar_letra("A", -1, 35)

    def test_no_acepta_nan(self):
        with self.assertRaises(ValueError):
            generar_letra("A", float("nan"), 35)


if __name__ == "__main__":
    unittest.main()
