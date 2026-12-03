import unittest
from datetime import datetime, timedelta

import validaciones as v
from modelos import (Administrador, Cliente, Destino, PaqueteTuristico,
                     SinCuposError, crear_usuario)

HASH = "$2b$12$hash-de-prueba"


def destino(nombre="Torres del Paine", precio=300000):
    return Destino(nombre, "Chile", "Parque nacional", precio)


def paquete(cupos=2, costo=50000, destinos=None):
    return PaqueteTuristico("Patagonia", "Viaje", "2027-01-10", "2027-01-17",
                            costo, cupos, destinos or [destino()])


class TestDestino(unittest.TestCase):
    def test_crea_destino_valido(self):
        d = destino()
        self.assertEqual(d.nombre, "Torres del Paine")
        self.assertTrue(d.validar())

    def test_rechaza_campos_vacios_y_precio_invalido(self):
        with self.assertRaises(v.ValidacionError):
            Destino("", "Chile", "", 100)
        with self.assertRaises(v.ValidacionError):
            Destino("X", "  ", "", 100)
        with self.assertRaises(v.ValidacionError):
            Destino("X", "Chile", "", 0)
        d = destino()
        with self.assertRaises(v.ValidacionError):
            d.precio_base = -10


class TestPaquete(unittest.TestCase):
    def test_fecha_termino_anterior_se_rechaza(self):
        with self.assertRaises(v.ValidacionError):
            PaqueteTuristico("P", "", "2027-01-10", "2027-01-05", 0, 5, [destino()])

    def test_costo_total_suma_destinos_y_costo_propio(self):
        p = paquete(costo=50000, destinos=[destino(precio=300000), destino("Atacama", 200000)])
        self.assertEqual(p.calcular_costo_total(), 550000.0)

    def test_no_duplica_destinos(self):
        d = destino()
        p = paquete(destinos=[d])
        with self.assertRaises(v.ValidacionError):
            p.agregar_destino(d)

    def test_solo_acepta_destinos(self):
        with self.assertRaises(v.ValidacionError):
            paquete().agregar_destino("no soy un destino")

    def test_paquete_sin_destinos_no_valida(self):
        p = PaqueteTuristico("P", "", "2027-01-10", "2027-01-12", 0, 3)
        with self.assertRaises(v.ValidacionError):
            p.validar()

    def test_cupos(self):
        p = paquete(cupos=1)
        self.assertTrue(p.hay_disponibilidad())
        p.descontar_cupo()
        self.assertFalse(p.hay_disponibilidad())
        with self.assertRaises(SinCuposError):
            p.descontar_cupo()
        p.liberar_cupo()
        self.assertEqual(p.cupos, 1)


class TestUsuario(unittest.TestCase):
    def test_correo_y_roles(self):
        c = Cliente("Ana", "ANA@mail.cl", HASH)
        self.assertEqual(c.correo, "ana@mail.cl")
        self.assertEqual(c.rol, "cliente")
        self.assertEqual(Administrador("Root", "root@mail.cl", HASH).rol, "administrador")

    def test_fabrica_segun_rol(self):
        self.assertIsInstance(crear_usuario("cliente", "A", "a@b.cl", HASH), Cliente)
        self.assertIsInstance(crear_usuario("administrador", "A", "a@b.cl", HASH), Administrador)
        with self.assertRaises(v.ValidacionError):
            crear_usuario("hacker", "A", "a@b.cl", HASH)

    def test_exige_hash_no_vacio(self):
        with self.assertRaises(v.ValidacionError):
            Cliente("Ana", "ana@mail.cl", "")

    def test_bloqueo_tras_tres_intentos(self):
        c = Cliente("Ana", "ana@mail.cl", HASH)
        t0 = datetime(2027, 1, 1, 10, 0)
        c.registrar_fallo(t0, max_intentos=3, minutos_bloqueo=15)
        c.registrar_fallo(t0, max_intentos=3, minutos_bloqueo=15)
        self.assertFalse(c.esta_bloqueado(t0))
        c.registrar_fallo(t0, max_intentos=3, minutos_bloqueo=15)
        self.assertTrue(c.esta_bloqueado(t0 + timedelta(minutes=5)))
        self.assertFalse(c.esta_bloqueado(t0 + timedelta(minutes=16)))
        self.assertEqual(c.intentos_fallidos, 0)

    def test_reiniciar_intentos(self):
        c = Cliente("Ana", "ana@mail.cl", HASH)
        c.registrar_fallo(max_intentos=3)
        c.reiniciar_intentos()
        self.assertEqual(c.intentos_fallidos, 0)


class TestReservas(unittest.TestCase):
    def test_reservar_descuenta_cupo(self):
        c, p = Cliente("Ana", "ana@mail.cl", HASH), paquete(cupos=2)
        r = c.reservar(p)
        self.assertEqual(r.estado, "Confirmada")
        self.assertEqual(p.cupos, 1)
        self.assertEqual(c.ver_historial(), (r,))

    def test_reservar_sin_cupos_falla_y_no_guarda(self):
        c, p = Cliente("Ana", "ana@mail.cl", HASH), paquete(cupos=0)
        with self.assertRaises(SinCuposError):
            c.reservar(p)
        self.assertEqual(c.ver_historial(), ())

    def test_cancelar_libera_cupo(self):
        c, p = Cliente("Ana", "ana@mail.cl", HASH), paquete(cupos=1)
        r = c.reservar(p)
        c.cancelar_reserva(r)
        self.assertEqual(r.estado, "Cancelada")
        self.assertEqual(p.cupos, 1)
        with self.assertRaises(v.ValidacionError):
            c.cancelar_reserva(r)  # ya cancelada

    def test_no_cancela_reservas_ajenas(self):
        ana, luis = Cliente("Ana", "ana@mail.cl", HASH), Cliente("Luis", "luis@mail.cl", HASH)
        r = ana.reservar(paquete())
        with self.assertRaises(PermissionError):
            luis.cancelar_reserva(r)


if __name__ == "__main__":
    unittest.main()
