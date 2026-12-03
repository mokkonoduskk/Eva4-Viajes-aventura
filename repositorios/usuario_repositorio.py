import sqlite3
from contextlib import contextmanager
from datetime import datetime

import validaciones as v
from modelos.usuario import crear_usuario


class CorreoDuplicadoError(v.ValidacionError):
    """Ya existe una cuenta con ese correo."""


class UsuarioRepositorio:
    def __init__(self, bd):
        self._bd = bd

    @staticmethod
    def _a_usuario(fila):
        bloqueado = fila["bloqueado_hasta"]
        return crear_usuario(
            fila["rol"], fila["nombre"], fila["correo"], fila["password_hash"],
            id=fila["id"], intentos_fallidos=fila["intentos_fallidos"],
            bloqueado_hasta=datetime.fromisoformat(bloqueado) if bloqueado else None)

    def crear(self, usuario):
        bloqueado = usuario.bloqueado_hasta
        try:
            with self._bd.transaccion() as con:
                cur = con.execute(
                    "INSERT INTO usuario (nombre, correo, password_hash, rol, "
                    "intentos_fallidos, bloqueado_hasta) VALUES (?, ?, ?, ?, ?, ?)",
                    (usuario.nombre, usuario.correo, usuario.password_hash, usuario.rol,
                     usuario.intentos_fallidos, bloqueado.isoformat() if bloqueado else None))
        except sqlite3.IntegrityError:
            raise CorreoDuplicadoError("El correo ya está registrado.") from None
        usuario.id = cur.lastrowid
        return usuario

    def obtener_por_correo(self, correo):
        fila = self._bd.conectar().execute(
            "SELECT * FROM usuario WHERE correo = ?", (correo.strip().lower(),)).fetchone()
        return self._a_usuario(fila) if fila else None

    def existe_correo(self, correo):
        fila = self._bd.conectar().execute(
            "SELECT 1 FROM usuario WHERE correo = ?", (correo.strip().lower(),)).fetchone()
        return fila is not None

    @contextmanager
    def bloquear_intentos(self):
        con = self._bd.conectar()
        con.execute("BEGIN IMMEDIATE")
        try:
            yield
        finally:
            if con.in_transaction:
                con.rollback()

    def guardar_intentos(self, usuario):
        bloqueado = usuario.bloqueado_hasta
        with self._bd.transaccion() as con:
            con.execute(
                "UPDATE usuario SET intentos_fallidos = ?, bloqueado_hasta = ? WHERE id = ?",
                (usuario.intentos_fallidos,
                 bloqueado.isoformat() if bloqueado else None, usuario.id))
