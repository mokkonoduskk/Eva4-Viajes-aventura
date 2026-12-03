import unittest
import tempfile
import sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from database import BaseDatos
from modelos import Cliente, Destino, PaqueteTuristico, SinCuposError
from repositorios.usuario_repositorio import UsuarioRepositorio
from repositorios.destino_repositorio import DestinoRepositorio
from repositorios.paquete_repositorio import PaqueteRepositorio
from repositorios.reserva_repositorio import ReservaRepositorio, ReservaNoEncontradaError
import validaciones as v

class TestReservas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta = str(Path(self.tmp.name) / 'test.db')
        self.bd = BaseDatos(self.ruta)
        self.addCleanup(self.bd.cerrar)
        self.bd.crear_esquema()
        self.p = PaqueteRepositorio(self.bd)
        self.r = ReservaRepositorio(self.bd, self.p)
        u = UsuarioRepositorio(self.bd)
        self.a = u.crear(Cliente('Ana','ana@mail.cl','hash'))
        self.b = u.crear(Cliente('Beto','beto@mail.cl','hash'))
        for c in (self.a,self.b):
            c.conectar_repositorios(self.p,self.r)
        d = DestinoRepositorio(self.bd).crear(Destino('Atacama','Chile','',100))
        self.id = self.p.crear(PaqueteTuristico('Viaje','','2027-01-01','2027-01-02',0,1,[d])).id

    def test_reserva_cancelacion_historial(self):
        r = self.a.reservar(self.p.obtener(self.id))
        self.assertEqual(self.p.obtener(self.id).cupos,0)
        self.assertEqual(len(self.a.ver_historial()),1)
        self.assertEqual(len(self.b.ver_historial()),0)
        with self.assertRaises(ReservaNoEncontradaError):
            self.b.obtener_reserva(r.id)
        with self.assertRaises(PermissionError):
            self.b.cancelar_reserva(r)
        self.a.cancelar_reserva(self.a.obtener_reserva(r.id))
        self.assertEqual(self.p.obtener(self.id).cupos,1)
        self.assertEqual(self.a.ver_historial()[0].estado,'Cancelada')
        with self.assertRaises(v.ValidacionError):
            self.a.cancelar_reserva(self.a.obtener_reserva(r.id))
        self.assertEqual(self.p.obtener(self.id).cupos,1)

    def test_rollback(self):
        p = self.p.obtener(self.id)
        self.bd.conectar().execute("CREATE TRIGGER fallo BEFORE INSERT ON reserva BEGIN SELECT RAISE(ABORT, 'fallo'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.a.reservar(p)
        self.assertEqual(p.cupos,1)
        self.assertEqual(self.p.obtener(self.id).cupos,1)
        self.assertEqual(self.a.ver_historial(),())

    def test_cancelacion_fallida(self):
        r = self.a.reservar(self.p.obtener(self.id))
        self.bd.conectar().execute("CREATE TRIGGER fallo BEFORE UPDATE ON reserva BEGIN SELECT RAISE(ABORT, 'fallo'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.a.cancelar_reserva(r)
        self.assertEqual(r.estado,'Confirmada')
        self.assertEqual(r.paquete.cupos,0)
        self.assertEqual(self.p.obtener(self.id).cupos,0)

    def test_ultimo_cupo_simultaneo(self):
        barrera = Barrier(2)
        def reservar(correo):
            with BaseDatos(self.ruta) as bd:
                p = PaqueteRepositorio(bd)
                c = UsuarioRepositorio(bd).obtener_por_correo(correo)
                c.conectar_repositorios(p,ReservaRepositorio(bd,p))
                paquete = p.obtener(self.id)
                barrera.wait(timeout=5)
                try:
                    c.reservar(paquete)
                    return True
                except SinCuposError:
                    return False
        with ThreadPoolExecutor(2) as pool:
            resultados = list(pool.map(reservar,['ana@mail.cl','beto@mail.cl']))
        self.assertEqual(sum(resultados),1)
        self.assertEqual(self.p.obtener(self.id).cupos,0)
        self.assertEqual(len(self.a.ver_historial())+len(self.b.ver_historial()),1)

    def test_edicion_obsoleta_no_restaura_cupos(self):
        viejo = self.p.obtener(self.id)
        self.a.reservar(self.p.obtener(self.id))
        viejo.nombre = 'Editado'
        with self.assertRaises(v.ValidacionError):
            self.p.actualizar(viejo)
        self.assertEqual(self.p.obtener(self.id).cupos, 0)

