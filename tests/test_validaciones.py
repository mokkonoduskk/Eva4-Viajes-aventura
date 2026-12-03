import unittest
import validaciones as v


class TestValidaciones(unittest.TestCase):
    def test_correo_valido_se_normaliza(self):
        self.assertEqual(v.correo("  Ana@Correo.CL "), "ana@correo.cl")

    def test_correo_invalido(self):
        for malo in ("", "sin-arroba", "a@b", "a b@c.cl", None):
            with self.assertRaises(v.ValidacionError):
                v.correo(malo)

    def test_politica_password(self):
        self.assertEqual(v.politica_password("Clave#2026"), "Clave#2026")
        for mala in ("corta1!", "sinmayuscula1!", "SinNumero!!", "SinSimbolo12", "A1!" + "x" * 70):
            with self.assertRaises(v.ValidacionError):
                v.politica_password(mala)

    def test_numero_rechaza_texto_negativo_y_cero(self):
        for malo in ("abc", -5, 0, float("nan"), float("inf"), True, None):
            with self.assertRaises(v.ValidacionError):
                v.numero(malo, "Precio")
        self.assertEqual(v.numero("150.5", "Precio"), 150.5)
        self.assertEqual(v.numero(0, "Costo", permitir_cero=True), 0.0)

    def test_fechas(self):
        self.assertEqual(v.fecha("2026-12-24", "F").isoformat(), "2026-12-24")
        with self.assertRaises(v.ValidacionError):
            v.fecha("24/12/2026", "F")
        with self.assertRaises(v.ValidacionError):
            v.rango_fechas(v.fecha("2026-12-24", "F"), v.fecha("2026-12-20", "F"))

    def test_entero_no_negativo(self):
        for malo in (-1, 2.5, "3", True):
            with self.assertRaises(v.ValidacionError):
                v.entero_no_negativo(malo, "Cupos")


if __name__ == "__main__":
    unittest.main()
