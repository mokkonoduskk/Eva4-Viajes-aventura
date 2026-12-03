import logging

from consola import AppConsola
from database import BaseDatos


def main():
    try:
        import bcrypt
    except ImportError:
        print("Falta la librería bcrypt. Instálala con: pip install -r requirements.txt")
        return
    logging.basicConfig(filename="viajes_aventura.log", level=logging.ERROR,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with BaseDatos() as bd:
        bd.crear_esquema()
        AppConsola(bd).ejecutar()


if __name__ == "__main__":
    main()
