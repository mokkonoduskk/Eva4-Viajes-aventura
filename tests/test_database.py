import os
import sqlite3
import tempfile
import unittest

import config
from database import BaseDatos


class TestBaseDatos(unittest.TestCase):
    def setUp(self):
        self.bd = BaseDatos(":memory:")
        self.bd.crear_esquema()
        self.con = self.bd.conectar()

    def tearDown(self):
        self.bd.cerrar()

    def _usuario(self, correo="ana@mail.cl"):
        self.con.execute(
            "INSERT INTO usuario (nombre, correo, password_hash) VALUES (?, ?, ?)",
            ("Ana", correo, "hash"))

    def test_crea_las_cinco_tablas(self):
        filas = self.con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        self.assertEqual({f["name"] for f in filas},
                         {"usuario", "destino", "paquete", "paquete_destino", "reserva"})

    def test_correo_unico(self):
        self._usuario()
        with self.assertRaises(sqlite3.IntegrityError):
            self._usuario()

    def test_rol_por_defecto_cliente_y_rol_invalido(self):
        self._usuario()
        self.assertEqual(self.con.execute("SELECT rol FROM usuario").fetchone()["rol"], "cliente")
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute(
                "INSERT INTO usuario (nombre, correo, password_hash, rol) VALUES (?,?,?,?)",
                ("X", "x@mail.cl", "h", "superadmin"))

    def test_claves_foraneas_activas(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute(
                "INSERT INTO reserva (id_usuario, id_paquete, fecha_reserva) VALUES (999, 999, '2027-01-01')")

    def test_restricciones_de_destino_y_paquete(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO destino (nombre, pais, precio_base) VALUES ('X','Y',0)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute(
                "INSERT INTO paquete (nombre, fecha_inicio, fecha_termino, cupos) "
                "VALUES ('P','2027-01-10','2027-01-05',3)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute(
                "INSERT INTO paquete (nombre, fecha_inicio, fecha_termino, cupos) "
                "VALUES ('P','2027-01-10','2027-01-12',-1)")

    def test_consulta_parametrizada_neutraliza_inyeccion(self):
        self._usuario()
        self.con.commit()
        malicioso = "' OR '1'='1"
        fila = self.con.execute("SELECT * FROM usuario WHERE correo = ?", (malicioso,)).fetchone()
        self.assertIsNone(fila)

    def test_transaccion_revierte_si_hay_error(self):
        with self.assertRaises(RuntimeError):
            with self.bd.transaccion() as con:
                con.execute("INSERT INTO destino (nombre, pais, precio_base) VALUES ('A','B',10)")
                raise RuntimeError("falla a mitad de la operación")
        self.assertEqual(self.con.execute("SELECT COUNT(*) c FROM destino").fetchone()["c"], 0)

    def test_transaccion_confirma_si_todo_sale_bien(self):
        with self.bd.transaccion() as con:
            con.execute("INSERT INTO destino (nombre, pais, precio_base) VALUES ('A','B',10)")
        self.assertEqual(self.con.execute("SELECT COUNT(*) c FROM destino").fetchone()["c"], 1)


class TestConfig(unittest.TestCase):
    def test_lee_variables_de_entorno(self):
        antes = os.environ.get("MAX_INTENTOS_LOGIN")
        os.environ["MAX_INTENTOS_LOGIN"] = "5"
        try:
            self.assertEqual(config.max_intentos(), 3)
        finally:
            if antes is None:
                del os.environ["MAX_INTENTOS_LOGIN"]
            else:
                os.environ["MAX_INTENTOS_LOGIN"] = antes

    def test_cargar_env_no_pisa_variables_existentes(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False, encoding="utf-8") as f:
            f.write("# comentario\nPRUEBA_VIAJES=desde_archivo\nPRUEBA_YA_DEFINIDA=archivo\n")
            ruta = f.name
        os.environ["PRUEBA_YA_DEFINIDA"] = "entorno"
        try:
            config.cargar_env(ruta)
            self.assertEqual(os.environ["PRUEBA_VIAJES"], "desde_archivo")
            self.assertEqual(os.environ["PRUEBA_YA_DEFINIDA"], "entorno")
        finally:
            os.remove(ruta)
            os.environ.pop("PRUEBA_VIAJES", None)
            os.environ.pop("PRUEBA_YA_DEFINIDA", None)


if __name__ == "__main__":
    unittest.main()
