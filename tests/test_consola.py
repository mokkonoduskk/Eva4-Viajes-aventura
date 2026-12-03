import unittest
from unittest import mock

import seguridad
from autenticador import Autenticador
from consola import AppConsola
from database import BaseDatos
from modelos import Cliente
from repositorios.destino_repositorio import DestinoRepositorio
from repositorios.usuario_repositorio import UsuarioRepositorio

CLAVE = "Clave#2026"


class TestConsola(unittest.TestCase):
    def setUp(self):
        for nombre, falso in (("hashear_password", lambda p: "hash:" + p[::-1]),
                              ("verificar_password", lambda p, h: h == "hash:" + p[::-1])):
            parche = mock.patch.object(seguridad, nombre, falso)
            parche.start()
            self.addCleanup(parche.stop)
        self.bd = BaseDatos(":memory:")
        self.bd.crear_esquema()
        self.addCleanup(self.bd.cerrar)
        self.auth = Autenticador(UsuarioRepositorio(self.bd))

    def sesion(self, entradas, secretos=()):
        salida = []
        respuestas, claves = iter(entradas), iter(secretos)

        def siguiente(it):
            try:
                return next(it)
            except StopIteration:
                raise EOFError from None

        app = AppConsola(self.bd,
                         entrada=lambda _prompt="": siguiente(respuestas),
                         entrada_secreta=lambda _prompt="": siguiente(claves),
                         salida=lambda *a: salida.append(" ".join(map(str, a))))
        app.ejecutar()
        return "\n".join(salida)

    def test_registro_login_y_menu_de_cliente(self):
        texto = self.sesion(
            ["1", "Ana", "ana@mail.cl", "2", "ana@mail.cl", "0", "0"],
            [CLAVE, CLAVE, CLAVE])
        self.assertIn("Cuenta creada", texto)
        self.assertIn("Bienvenido/a, Ana", texto)
        self.assertIn("Menú del cliente", texto)
        self.assertNotIn("Menú del administrador", texto)
        self.assertIn("Sesión cerrada", texto)

    def test_registro_con_contrasenas_distintas(self):
        texto = self.sesion(["1", "Ana", "ana@mail.cl", "0"], [CLAVE, "otra"])
        self.assertIn("no coinciden", texto)
        self.assertFalse(UsuarioRepositorio(self.bd).existe_correo("ana@mail.cl"))

    def test_registro_con_clave_debil_y_correo_repetido(self):
        texto = self.sesion(["1", "Ana", "ana@mail.cl", "1", "Ana", "ana@mail.cl", "1", "Ana", "ana@mail.cl", "0"],
                            ["debil", "debil", CLAVE, CLAVE, CLAVE, CLAVE])
        self.assertIn("La contraseña debe tener", texto)
        self.assertIn("El correo ya está registrado", texto)

    def test_crud_completo_de_destinos_como_administrador(self):
        self.auth.registrar_administrador("Root", "root@mail.cl", CLAVE)
        texto = self.sesion(
            ["2", "root@mail.cl",
             "1",                                                    # ver (vacío)
             "2", "Torres del Paine", "Chile", "Parque", "300000",   # registrar
             "1",                                                    # ver
             "3", "1", "", "", "", "350000",                         # modificar solo el precio
             "1",
             "4", "1", "n",                                          # eliminar y cancelar
             "4", "1", "s",                                          # eliminar y confirmar
             "1", "0", "0"],
            [CLAVE])
        self.assertIn("No hay destinos registrados", texto)
        self.assertIn("Destino registrado con ID 1", texto)
        self.assertIn("$300.000", texto)
        self.assertIn("Destino actualizado", texto)
        self.assertIn("$350.000", texto)
        self.assertIn("Operación cancelada", texto)
        self.assertIn("Destino eliminado", texto)
        self.assertEqual(DestinoRepositorio(self.bd).listar(), [])

    def test_entradas_invalidas_muestran_mensajes_claros(self):
        self.auth.registrar_administrador("Root", "root@mail.cl", CLAVE)
        texto = self.sesion(
            ["2", "root@mail.cl",
             "9",
             "3", "abc",
             "3", "77",
             "2", "", "Chile", "", "100",
             "2", "X", "Chile", "", "300.000",
             "2", "X", "Chile", "", "0",
             "0", "0"], [CLAVE])
        self.assertIn("Opción no válida", texto)
        self.assertIn("El ID debe ser un número entero", texto)
        self.assertIn("No existe un destino con ese ID", texto)
        self.assertIn("El nombre del destino es obligatorio", texto)
        self.assertIn("sin puntos ni comas", texto)
        self.assertIn("mayor que 0", texto)

    def test_login_fallido_usa_mensaje_generico_y_bloquea_al_tercero(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        texto = self.sesion(["2", "ana@mail.cl", "2", "ana@mail.cl", "2", "ana@mail.cl", "0"],
                            ["x", "y", "z"])
        self.assertEqual(texto.count("Correo o contraseña incorrectos."), 3)
        self.assertEqual(self.auth._repo.obtener_por_correo("ana@mail.cl").intentos_fallidos, 3)
        self.assertNotIn("Bienvenido", texto)

    def test_un_cliente_no_tiene_metodos_de_gestion(self):
        self.assertFalse(hasattr(Cliente, "crear_destino"))
        self.assertFalse(hasattr(Cliente, "eliminar_destino"))

    def test_error_inesperado_no_muestra_detalles_tecnicos(self):
        self.auth.registrar_administrador("Root", "root@mail.cl", CLAVE)
        with mock.patch.object(DestinoRepositorio, "listar", side_effect=RuntimeError("detalle-secreto")):
            with self.assertLogs("consola", level="ERROR"):
                texto = self.sesion(["2", "root@mail.cl", "1", "0", "0"], [CLAVE])
        self.assertIn("Ocurrió un error inesperado", texto)
        self.assertNotIn("detalle-secreto", texto)

    def test_ctrl_c_o_fin_de_entrada_cierra_con_gracia(self):
        texto = self.sesion(["1"], [])
        self.assertIn("¡Hasta pronto!", texto)


if __name__ == "__main__":
    unittest.main()
