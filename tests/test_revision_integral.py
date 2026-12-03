import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from datetime import datetime
from autenticador import Autenticador, ErrorAutenticacion
from database import BaseDatos
from repositorios.usuario_repositorio import UsuarioRepositorio
import validaciones as v

class RevisionSeguridad(unittest.TestCase):
    def test_intentos_simultaneos(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = str(Path(tmp) / 'test.db')
            with patch('seguridad.hashear_password', return_value='hash'), patch('seguridad.verificar_password', return_value=False):
                with BaseDatos(ruta) as bd:
                    bd.crear_esquema()
                    Autenticador(UsuarioRepositorio(bd)).registrar('Ana','ana@mail.cl','Clave#2026')
                barrera = Barrier(3)
                def intento(_):
                    with BaseDatos(ruta) as bd:
                        barrera.wait(timeout=5)
                        with self.assertRaises(ErrorAutenticacion):
                            Autenticador(UsuarioRepositorio(bd)).iniciar_sesion('ana@mail.cl','mala')
                with ThreadPoolExecutor(3) as pool:
                    list(pool.map(intento, range(3)))
                with BaseDatos(ruta) as bd:
                    u = UsuarioRepositorio(bd).obtener_por_correo('ana@mail.cl')
                    self.assertEqual(u.intentos_fallidos, 3)
                    self.assertTrue(u.esta_bloqueado())
    def test_fecha_con_hora_rechazada(self):
        with self.assertRaises(v.ValidacionError):
            v.fecha(datetime.now(), 'Fecha')
