import unittest
from datetime import datetime, timedelta
from unittest import mock

import seguridad
import validaciones as v
from autenticador import (MENSAJE_GENERICO, Autenticador, CuentaBloqueadaError,
                          ErrorAutenticacion)
from database import BaseDatos
from modelos import Administrador, Cliente
from repositorios.usuario_repositorio import CorreoDuplicadoError, UsuarioRepositorio

CLAVE = "Clave#2026"


def falso_hash(password):
    return "hash:" + password[::-1]


def falso_verificar(password, hash_guardado):
    return hash_guardado == falso_hash(password)


class TestAutenticador(unittest.TestCase):
    def setUp(self):
        for nombre, falso in (("hashear_password", falso_hash), ("verificar_password", falso_verificar)):
            parche = mock.patch.object(seguridad, nombre, falso)
            parche.start()
            self.addCleanup(parche.stop)
        self.bd = BaseDatos(":memory:")
        self.bd.crear_esquema()
        self.addCleanup(self.bd.cerrar)
        self.repo = UsuarioRepositorio(self.bd)
        self.auth = Autenticador(self.repo)

    def test_registro_guarda_hash_y_rol_cliente(self):
        u = self.auth.registrar("Ana", "ANA@mail.cl", CLAVE)
        self.assertIsInstance(u, Cliente)
        guardado = self.repo.obtener_por_correo("ana@mail.cl")
        self.assertNotEqual(guardado.password_hash, CLAVE)
        self.assertNotIn(CLAVE, guardado.password_hash)

    def test_registro_rechaza_datos_invalidos(self):
        for nombre, correo, clave in (("", "a@b.cl", CLAVE), ("Ana", "malo", CLAVE),
                                      ("Ana", "a@b.cl", "debil")):
            with self.assertRaises(v.ValidacionError):
                self.auth.registrar(nombre, correo, clave)
        self.assertFalse(self.repo.existe_correo("a@b.cl"))

    def test_registro_correo_duplicado(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        with self.assertRaises(CorreoDuplicadoError):
            self.auth.registrar("Otra", "ana@mail.cl", CLAVE)

    def test_registrar_administrador(self):
        self.assertIsInstance(self.auth.registrar_administrador("Root", "root@mail.cl", CLAVE), Administrador)

    def test_login_correcto(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        self.assertEqual(self.auth.iniciar_sesion("ana@mail.cl", CLAVE).nombre, "Ana")

    def test_mensaje_generico_igual_para_correo_inexistente_y_clave_mala(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        mensajes = set()
        for correo, clave in (("nadie@mail.cl", CLAVE), ("ana@mail.cl", "otraClave"),
                              ("correo-malo", CLAVE), ("ana@mail.cl", "")):
            with self.assertRaises(ErrorAutenticacion) as ctx:
                self.auth.iniciar_sesion(correo, clave)
            mensajes.add(str(ctx.exception))
        self.assertEqual(mensajes, {MENSAJE_GENERICO})

    def test_bloqueo_al_tercer_intento_y_se_persiste(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        t0 = datetime(2027, 1, 1, 10, 0)
        for _ in range(2):
            with self.assertRaises(ErrorAutenticacion) as ctx:
                self.auth.iniciar_sesion("ana@mail.cl", "mala", ahora=t0)
            self.assertNotIsInstance(ctx.exception, CuentaBloqueadaError)
        with self.assertRaises(CuentaBloqueadaError):
            self.auth.iniciar_sesion("ana@mail.cl", "mala", ahora=t0)
        self.assertEqual(self.repo.obtener_por_correo("ana@mail.cl").intentos_fallidos, 3)

    def test_cuenta_bloqueada_rechaza_incluso_la_clave_correcta(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        t0 = datetime(2027, 1, 1, 10, 0)
        for _ in range(3):
            with self.assertRaises(ErrorAutenticacion):
                self.auth.iniciar_sesion("ana@mail.cl", "mala", ahora=t0)
        with self.assertRaises(CuentaBloqueadaError):
            self.auth.iniciar_sesion("ana@mail.cl", CLAVE, ahora=t0 + timedelta(minutes=5))

    def test_se_desbloquea_pasado_el_tiempo(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        t0 = datetime(2027, 1, 1, 10, 0)
        for _ in range(3):
            with self.assertRaises(ErrorAutenticacion):
                self.auth.iniciar_sesion("ana@mail.cl", "mala", ahora=t0)
        u = self.auth.iniciar_sesion("ana@mail.cl", CLAVE, ahora=t0 + timedelta(minutes=16))
        self.assertEqual(u.intentos_fallidos, 0)

    def test_login_exitoso_reinicia_los_intentos(self):
        self.auth.registrar("Ana", "ana@mail.cl", CLAVE)
        with self.assertRaises(ErrorAutenticacion):
            self.auth.iniciar_sesion("ana@mail.cl", "mala")
        self.auth.iniciar_sesion("ana@mail.cl", CLAVE)
        self.assertEqual(self.repo.obtener_por_correo("ana@mail.cl").intentos_fallidos, 0)


if __name__ == "__main__":
    unittest.main()
