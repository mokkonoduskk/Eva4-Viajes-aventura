import unittest
from consola import AppConsola
from validaciones import ValidacionError

class TestEntradas(unittest.TestCase):
    def test_entero_invalido(self):
        for valor in ('²', '9'*19, '-1', '1.5'):
            with self.subTest(valor=valor), self.assertRaises(ValidacionError):
                AppConsola._entero_de(valor, 'Cupos')
    def test_entero_valido(self):
        self.assertEqual(AppConsola._entero_de('0', 'Cupos'), 0)

    def test_ids_destinos_invalidos(self):
        from unittest.mock import Mock
        for valor in ('²', '9'*19, '0', '1,,2'):
            app = Mock()
            app._pedir.return_value = valor
            admin = Mock()
            with self.subTest(valor=valor), self.assertRaises(ValidacionError):
                AppConsola._pedir_destinos(app, admin, 'IDs: ')
            admin.obtener_destino.assert_not_called()
