import unittest
from datetime import datetime

import validaciones as v
from database import BaseDatos
from modelos import Administrador, Cliente, Destino
from repositorios.destino_repositorio import (DestinoEnUsoError, DestinoNoEncontradoError,
                                              DestinoRepositorio)
from repositorios.usuario_repositorio import CorreoDuplicadoError, UsuarioRepositorio


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.bd = BaseDatos(":memory:")
        self.bd.crear_esquema()

    def tearDown(self):
        self.bd.cerrar()


class TestDestinoRepositorio(BaseTest):
    def setUp(self):
        super().setUp()
        self.repo = DestinoRepositorio(self.bd)

    def test_crear_asigna_id_y_persiste(self):
        d = self.repo.crear(Destino("Atacama", "Chile", "Desierto", 200000))
        self.assertIsNotNone(d.id)
        leido = self.repo.obtener(d.id)
        self.assertEqual((leido.nombre, leido.pais, leido.precio_base), ("Atacama", "Chile", 200000.0))

    def test_listar_ordenado_por_nombre(self):
        self.repo.crear(Destino("zorro", "X", "", 10))
        self.repo.crear(Destino("Atacama", "Chile", "", 20))
        self.assertEqual([d.nombre for d in self.repo.listar()], ["Atacama", "zorro"])

    def test_actualizar(self):
        d = self.repo.crear(Destino("Atacama", "Chile", "", 200000))
        d.precio_base = 250000
        self.repo.actualizar(d)
        self.assertEqual(self.repo.obtener(d.id).precio_base, 250000.0)

    def test_actualizar_inexistente(self):
        d = Destino("X", "Y", "", 10, id=999)
        with self.assertRaises(DestinoNoEncontradoError):
            self.repo.actualizar(d)

    def test_eliminar(self):
        d = self.repo.crear(Destino("Atacama", "Chile", "", 200000))
        self.repo.eliminar(d.id)
        self.assertIsNone(self.repo.obtener(d.id))
        with self.assertRaises(DestinoNoEncontradoError):
            self.repo.eliminar(d.id)

    def test_no_elimina_destino_usado_en_un_paquete(self):
        d = self.repo.crear(Destino("Atacama", "Chile", "", 200000))
        with self.bd.transaccion() as con:
            con.execute("INSERT INTO paquete (nombre, fecha_inicio, fecha_termino, cupos) "
                        "VALUES ('P','2027-01-01','2027-01-05',3)")
            con.execute("INSERT INTO paquete_destino VALUES (1, ?)", (d.id,))
        with self.assertRaises(DestinoEnUsoError):
            self.repo.eliminar(d.id)
        self.assertIsNotNone(self.repo.obtener(d.id))

    def test_texto_malicioso_se_guarda_como_texto(self):
        d = self.repo.crear(Destino("x'); DROP TABLE destino;--", "Chile", "", 10))
        self.assertEqual(self.repo.obtener(d.id).nombre, "x'); DROP TABLE destino;--")
        self.assertEqual(len(self.repo.listar()), 1)


class TestUsuarioRepositorio(BaseTest):
    def setUp(self):
        super().setUp()
        self.repo = UsuarioRepositorio(self.bd)

    def test_crear_y_leer_cliente_y_administrador(self):
        self.repo.crear(Cliente("Ana", "ana@mail.cl", "h1"))
        self.repo.crear(Administrador("Root", "root@mail.cl", "h2"))
        self.assertIsInstance(self.repo.obtener_por_correo("ANA@mail.cl"), Cliente)
        self.assertIsInstance(self.repo.obtener_por_correo("root@mail.cl"), Administrador)
        self.assertIsNone(self.repo.obtener_por_correo("nadie@mail.cl"))

    def test_correo_duplicado(self):
        self.repo.crear(Cliente("Ana", "ana@mail.cl", "h1"))
        with self.assertRaises(CorreoDuplicadoError):
            self.repo.crear(Cliente("Otra", "ana@mail.cl", "h2"))
        self.assertTrue(self.repo.existe_correo("ana@mail.cl"))

    def test_guardar_intentos_y_bloqueo(self):
        u = self.repo.crear(Cliente("Ana", "ana@mail.cl", "h1"))
        t0 = datetime(2027, 1, 1, 10, 0)
        for _ in range(3):
            u.registrar_fallo(t0, max_intentos=3, minutos_bloqueo=15)
        self.repo.guardar_intentos(u)
        leido = self.repo.obtener_por_correo("ana@mail.cl")
        self.assertEqual(leido.intentos_fallidos, 3)
        self.assertTrue(leido.esta_bloqueado(datetime(2027, 1, 1, 10, 5)))


if __name__ == "__main__":
    unittest.main()
