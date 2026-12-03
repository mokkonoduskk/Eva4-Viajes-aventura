import os
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent


def cargar_env(ruta=None):
    archivo = Path(ruta) if ruta else _RAIZ / ".env"
    if not archivo.is_file():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def ruta_base_datos():
    cargar_env()
    return os.environ.get("VIAJES_DB_PATH", str(_RAIZ / "viajes_aventura.db"))


def max_intentos():
    cargar_env()
    return 3


def minutos_bloqueo():
    cargar_env()
    return max(1, int(os.environ.get("MINUTOS_BLOQUEO", "15")))