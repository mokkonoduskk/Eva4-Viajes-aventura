import unittest

import seguridad

try:
    import bcrypt
    HAY_BCRYPT = True
except ImportError:
    HAY_BCRYPT = False


@unittest.skipUnless(HAY_BCRYPT, "bcrypt no está instalado (pip install -r requirements.txt)")
class TestSeguridad(unittest.TestCase):
    def test_hash_no_es_la_clave_y_verifica(self):
        h = seguridad.hashear_password("Clave#2026")
        self.assertNotIn("Clave#2026", h)
        self.assertTrue(seguridad.verificar_password("Clave#2026", h))
        self.assertFalse(seguridad.verificar_password("otra", h))

    def test_mismo_texto_genera_hashes_distintos(self):
        self.assertNotEqual(seguridad.hashear_password("Clave#2026"),
                            seguridad.hashear_password("Clave#2026"))

    def test_hash_corrupto_devuelve_false(self):
        self.assertFalse(seguridad.verificar_password("x", "no-es-un-hash"))


if __name__ == "__main__":
    unittest.main()
