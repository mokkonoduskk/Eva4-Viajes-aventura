import getpass

import validaciones as v
from autenticador import Autenticador
from database import BaseDatos
from repositorios.usuario_repositorio import UsuarioRepositorio


def main():
    with BaseDatos() as bd:
        bd.crear_esquema()
        nombre = input("Nombre del administrador: ")
        correo = input("Correo: ")
        clave = getpass.getpass("Contraseña: ")
        if clave != getpass.getpass("Repite la contraseña: "):
            print("✖ Las contraseñas no coinciden.")
            return
        try:
            Autenticador(UsuarioRepositorio(bd)).registrar_administrador(nombre, correo, clave)
        except v.ValidacionError as error:
            print(f"✖ {error}")
            return
        print("✔ Administrador creado.")


if __name__ == "__main__":
    main()