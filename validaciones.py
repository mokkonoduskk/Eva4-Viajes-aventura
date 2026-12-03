import math
import re
from datetime import date, datetime

_PATRON_CORREO = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class ValidacionError(ValueError):
    """Un dato de entrada no cumple las reglas del sistema."""


def texto_obligatorio(valor, campo, max_largo=200):
    if not isinstance(valor, str) or not valor.strip():
        raise ValidacionError(f"{campo} es obligatorio.")
    valor = valor.strip()
    if len(valor) > max_largo:
        raise ValidacionError(f"{campo} no puede superar {max_largo} caracteres.")
    return valor


def texto_opcional(valor, campo, max_largo=500):
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ValidacionError(f"{campo} debe ser texto.")
    valor = valor.strip()
    if len(valor) > max_largo:
        raise ValidacionError(f"{campo} no puede superar {max_largo} caracteres.")
    return valor


def numero(valor, campo, permitir_cero=False):
    if isinstance(valor, bool):
        raise ValidacionError(f"{campo} debe ser un número.")
    try:
        n = float(valor)
    except (TypeError, ValueError, OverflowError):
        raise ValidacionError(f"{campo} debe ser un número.") from None
    if not math.isfinite(n):
        raise ValidacionError(f"{campo} debe ser un número válido.")
    if n < 0 or (n == 0 and not permitir_cero):
        limite = "mayor o igual a 0" if permitir_cero else "mayor que 0"
        raise ValidacionError(f"{campo} debe ser {limite}.")
    return n


def entero_no_negativo(valor, campo):
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValidacionError(f"{campo} debe ser un número entero.")
    if valor < 0:
        raise ValidacionError(f"{campo} no puede ser negativo.")
    return valor


def fecha(valor, campo):
    """Acepta un date o un texto AAAA-MM-DD."""
    if isinstance(valor, datetime):
        raise ValidacionError(f"{campo} debe ser una fecha sin hora.")
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor.strip())
        except ValueError:
            pass
    raise ValidacionError(f"{campo} debe ser una fecha válida (AAAA-MM-DD).")


def rango_fechas(inicio, termino):
    if termino < inicio:
        raise ValidacionError("La fecha de término no puede ser anterior a la de inicio.")


def correo(valor):
    valor = texto_obligatorio(valor, "El correo", max_largo=254).lower()
    if not _PATRON_CORREO.match(valor):
        raise ValidacionError("El correo no tiene un formato válido.")
    return valor


def politica_password(password):
    """Mínimo 8 caracteres, con mayúscula, número y símbolo"""
    if not isinstance(password, str):
        raise ValidacionError("La contraseña debe ser texto.")
    errores = []
    if len(password) < 8:
        errores.append("al menos 8 caracteres")
    if len(password) > 64:
        errores.append("como máximo 64 caracteres")
    if len(password.encode("utf-8")) > 72:
        errores.append("como máximo 72 bytes en UTF-8 (límite de bcrypt)")
    if not any(c.isupper() for c in password):
        errores.append("una mayúscula")
    if not any(c.isdigit() for c in password):
        errores.append("un número")
    if not any(not c.isalnum() and not c.isspace() for c in password):
        errores.append("un símbolo")
    if errores:
        raise ValidacionError("La contraseña debe tener " + ", ".join(errores) + ".")
    return password
