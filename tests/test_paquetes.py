import unittest
from unittest import mock

import seguridad
import validaciones as v
from autenticador import Autenticador
from consola import AppConsola
from database import BaseDatos
from modelos import Destino, PaqueteTuristico
from repositorios.destino_repositorio import DestinoRepositorio
from repositorios.paquete_repositorio import (PaqueteConReservasError,
                                              PaqueteNoEncontradoError, PaqueteRepositorio)
from repositorios.usuario_repositorio import UsuarioRepositorio

CLAVE = "Clave#2026"


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.bd = BaseDatos(":memory:")
        self.bd.crear_esquema()
        self.addCleanup(self.bd.cerrar)
        self.destinos = DestinoRepositorio(self.bd)
        self.paquetes = PaqueteRepositorio(self.bd)
        self.atacama = self.destinos.crear(Destino("Atacama", "Chile", "Desierto", 200000))
        self.torres = self.destinos.crear(Destino("Torres del Paine", "Chile", "Parque", 300000))

    def nuevo(self, destinos=None, cupos=5, costo=50000):
        return PaqueteTuristico("Patagonia", "Viaje", "2027-01-10", "2027-01-17", costo, cupos,
                                destinos if destinos is not None else [self.atacama, self.torres])


class TestPaqueteRepositorio(BaseTest):
    def test_crear_y_obtener_con_destinos(self):
        p = self.paquetes.crear(self.nuevo())
        leido = self.paquetes.obtener(p.id)
        self.assertEqual(sorted(d.nombre for d in leido.destinos), ["Atacama", "Torres del Paine"])
        self.assertEqual(leido.fecha_inicio.isoformat(), "2027-01-10")
        self.assertEqual(leido.cupos, 5)
        self.assertEqual(leido.calcular_costo_total(), 550000.0)

    def test_paquete_sin_destinos_no_se_guarda(self):
        with self.assertRaises(v.ValidacionError):
            self.paquetes.crear(self.nuevo(destinos=[]))
        self.assertEqual(self.paquetes.listar(), [])

    def test_destino_inexistente_no_deja_paquete_a_medias(self):
        fantasma = Destino("Fantasma", "X", "", 100, id=999)
        with self.assertRaises(v.ValidacionError):
            self.paquetes.crear(self.nuevo(destinos=[self.atacama, fantasma]))
        self.assertEqual(self.paquetes.listar(), [])  # la transacción revirtió todo

    def test_destino_sin_guardar_se_rechaza(self):
        with self.assertRaises(v.ValidacionError):
            self.paquetes.crear(self.nuevo(destinos=[Destino("Nuevo", "X", "", 100)]))

    def test_listar_ordenado_por_fecha_con_sus_destinos(self):
        tarde = PaqueteTuristico("Tarde", "", "2027-06-01", "2027-06-05", 0, 1, [self.atacama])
        self.paquetes.crear(tarde)
        self.paquetes.crear(self.nuevo())
        lista = self.paquetes.listar()
        self.assertEqual([p.nombre for p in lista], ["Patagonia", "Tarde"])
        self.assertEqual(len(lista[0].destinos), 2)
        self.assertEqual(len(lista[1].destinos), 1)

    def test_actualizar_reemplaza_destinos_y_datos(self):
        p = self.paquetes.crear(self.nuevo())
        p.reemplazar_destinos([self.torres])
        p.cupos = 2
        p.definir_fechas("2027-01-10", "2027-01-20")
        self.paquetes.actualizar(p)
        leido = self.paquetes.obtener(p.id)
        self.assertEqual([d.nombre for d in leido.destinos], ["Torres del Paine"])
        self.assertEqual(leido.cupos, 2)
        self.assertEqual(leido.fecha_termino.isoformat(), "2027-01-20")

    def test_actualizar_inexistente(self):
        p = self.nuevo()
        p.id = 999
        with self.assertRaises(PaqueteNoEncontradoError):
            self.paquetes.actualizar(p)

    def test_eliminar_borra_tambien_sus_relaciones(self):
        p = self.paquetes.crear(self.nuevo())
        self.paquetes.eliminar(p.id)
        self.assertIsNone(self.paquetes.obtener(p.id))
        n = self.bd.conectar().execute("SELECT COUNT(*) c FROM paquete_destino").fetchone()["c"]
        self.assertEqual(n, 0)
        self.assertEqual(len(self.destinos.listar()), 2)  # los destinos siguen existiendo
        with self.assertRaises(PaqueteNoEncontradoError):
            self.paquetes.eliminar(p.id)

    def test_no_elimina_paquete_con_reservas(self):
        p = self.paquetes.crear(self.nuevo())
        with self.bd.transaccion() as con:
            con.execute("INSERT INTO usuario (nombre, correo, password_hash) VALUES ('A','a@b.cl','h')")
            con.execute("INSERT INTO reserva (id_usuario, id_paquete, fecha_reserva) "
                        "VALUES (1, ?, '2027-01-01')", (p.id,))
        with self.assertRaises(PaqueteConReservasError):
            self.paquetes.eliminar(p.id)
        self.assertIsNotNone(self.paquetes.obtener(p.id))


class TestReemplazarDestinos(BaseTest):
    def test_error_conserva_los_destinos_anteriores(self):
        p = self.nuevo()
        with self.assertRaises(v.ValidacionError):
            p.reemplazar_destinos([self.torres, self.torres])  # duplicado
        self.assertEqual(len(p.destinos), 2)
        with self.assertRaises(v.ValidacionError):
            p.reemplazar_destinos([])
        self.assertEqual(len(p.destinos), 2)


class TestConsolaPaquetes(BaseTest):
    def setUp(self):
        super().setUp()
        for nombre, falso in (("hashear_password", lambda p: "hash:" + p[::-1]),
                              ("verificar_password", lambda p, h: h == "hash:" + p[::-1])):
            parche = mock.patch.object(seguridad, nombre, falso)
            parche.start()
            self.addCleanup(parche.stop)
        Autenticador(UsuarioRepositorio(self.bd)).registrar_administrador("Root", "root@mail.cl", CLAVE)

    def sesion(self, entradas):
        salida, it = [], iter(["2", "root@mail.cl"] + entradas + ["0", "0"])

        def siguiente(_p=""):
            try:
                return next(it)
            except StopIteration:
                raise EOFError from None

        AppConsola(self.bd, entrada=siguiente, entrada_secreta=lambda _p="": CLAVE,
                   salida=lambda *a: salida.append(" ".join(map(str, a)))).ejecutar()
        return "\n".join(salida)

    def test_crear_listar_modificar_y_eliminar_paquete(self):
        texto = self.sesion([
            "5",
            "6", "Patagonia", "", "2027-01-10", "2027-01-17", "50000", "5", "1,2",
            "5",
            "7", "1", "", "", "", "2027-01-20", "", "3", "2",
            "5",
            "8", "1", "n", "8", "1", "s",
            "5"])
        self.assertIn("No hay paquetes registrados", texto)
        self.assertIn("Paquete creado con ID 1. Costo total: $550.000", texto)
        self.assertIn("Destinos: Atacama, Torres del Paine", texto)
        self.assertIn("Paquete actualizado. Costo total: $350.000", texto)
        self.assertIn("2027-01-10 al 2027-01-20", texto)
        self.assertIn("Operación cancelada", texto)
        self.assertIn("Paquete eliminado", texto)
        self.assertEqual(PaqueteRepositorio(self.bd).listar(), [])

    def test_validaciones_al_crear(self):
        texto = self.sesion([
            "6", "X", "", "2027-01-10", "2027-01-05",
            "6", "X", "", "abc",
            "6", "X", "", "2027-01-10", "2027-01-12", "50.000",
            "6", "X", "", "2027-01-10", "2027-01-12", "0", "-3",
            "6", "X", "", "2027-01-10", "2027-01-12", "0", "5", "1,99",
            "6", "X", "", "2027-01-10", "2027-01-12", "0", "5", "",
            "6", "X", "", "2027-01-10", "2027-01-12", "0", "5", "1,1",
            "6", "", "", "2027-01-10", "2027-01-12", "0", "5", "1"])
        self.assertIn("no puede ser anterior", texto)
        self.assertIn("La fecha de inicio debe ser una fecha válida", texto)
        self.assertIn("El costo debe ser un número entero", texto)
        self.assertIn("Los cupos debe ser un número entero", texto)
        self.assertIn("No existe el destino con ID 99", texto)
        self.assertIn("separados por coma", texto)
        self.assertIn("El destino ya está en el paquete", texto)
        self.assertIn("El nombre del paquete es obligatorio", texto)
        self.assertEqual(PaqueteRepositorio(self.bd).listar(), [])

    def test_no_se_puede_crear_paquete_sin_destinos_registrados(self):
        with self.bd.transaccion() as con:
            con.execute("DELETE FROM destino")
        texto = self.sesion(["6"])
        self.assertIn("Primero debes registrar al menos un destino", texto)

    def test_modificar_con_error_no_cambia_nada(self):
        PaqueteRepositorio(self.bd).crear(self.nuevo())
        texto = self.sesion(["7", "1", "Otro nombre", "", "", "2020-01-01", "", "", ""])
        self.assertIn("no puede ser anterior", texto)
        p = PaqueteRepositorio(self.bd).obtener(1)
        self.assertEqual((p.nombre, p.fecha_termino.isoformat()), ("Patagonia", "2027-01-17"))

    def test_id_de_paquete_invalido_o_inexistente(self):
        texto = self.sesion(["7", "abc", "8", "77"])
        self.assertIn("El ID debe ser un número entero", texto)
        self.assertIn("No existe un paquete con ese ID", texto)

    def test_no_elimina_paquete_con_reservas_desde_el_menu(self):
        p = PaqueteRepositorio(self.bd).crear(self.nuevo())
        with self.bd.transaccion() as con:
            con.execute("INSERT INTO usuario (nombre, correo, password_hash) VALUES ('A','a@b.cl','h')")
            con.execute("INSERT INTO reserva (id_usuario, id_paquete, fecha_reserva) "
                        "VALUES (2, ?, '2027-01-01')", (p.id,))
        texto = self.sesion(["8", str(p.id), "s"])
        self.assertIn("el paquete tiene reservas", texto)
        self.assertIsNotNone(PaqueteRepositorio(self.bd).obtener(p.id))


if __name__ == "__main__":
    unittest.main()
