import unittest
import validaciones as v
from autenticador import MENSAJE_GENERICO, MENSAJE_BLOQUEO

class TestAuditoriaSeguridad(unittest.TestCase):
    def test_limite_bytes_bcrypt(self):
        with self.assertRaises(v.ValidacionError):
            v.politica_password('A1#' + 'á'*40)

    def test_espacio_no_es_simbolo(self):
        with self.assertRaises(v.ValidacionError):
            v.politica_password('Clave123 ')

    def test_mensaje_bloqueo_no_revela_cuenta(self):
        self.assertEqual(MENSAJE_GENERICO, MENSAJE_BLOQUEO)
