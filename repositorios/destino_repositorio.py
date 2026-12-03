import sqlite3

import validaciones as v
from modelos.destino import Destino


class DestinoNoEncontradoError(LookupError):
    """No existe un destino con ese id."""


class DestinoEnUsoError(v.ValidacionError):
    """El destino pertenece a un paquete y no puede eliminarse."""


class DestinoRepositorio:
    def __init__(self, bd):
        self._bd = bd

    @staticmethod
    def _a_destino(fila):
        return Destino(fila["nombre"], fila["pais"], fila["descripcion"],
                       fila["precio_base"], id=fila["id"])

    def crear(self, destino):
        destino.validar()
        with self._bd.transaccion() as con:
            cur = con.execute(
                "INSERT INTO destino (nombre, pais, descripcion, precio_base) "
                "VALUES (?, ?, ?, ?)",
                (destino.nombre, destino.pais, destino.descripcion, destino.precio_base))
        destino.id = cur.lastrowid
        return destino

    def obtener(self, id_destino):
        fila = self._bd.conectar().execute(
            "SELECT * FROM destino WHERE id = ?", (id_destino,)).fetchone()
        return self._a_destino(fila) if fila else None

    def listar(self):
        filas = self._bd.conectar().execute(
            "SELECT * FROM destino ORDER BY nombre COLLATE NOCASE, id").fetchall()
        return [self._a_destino(f) for f in filas]

    def actualizar(self, destino):
        destino.validar()
        if destino.id is None:
            raise DestinoNoEncontradoError("El destino no ha sido guardado.")
        with self._bd.transaccion() as con:
            cur = con.execute(
                "UPDATE destino SET nombre = ?, pais = ?, descripcion = ?, "
                "precio_base = ? WHERE id = ?",
                (destino.nombre, destino.pais, destino.descripcion,
                 destino.precio_base, destino.id))
        if cur.rowcount == 0:
            raise DestinoNoEncontradoError("No existe un destino con ese ID.")
        return destino

    def eliminar(self, id_destino):
        try:
            with self._bd.transaccion() as con:
                cur = con.execute("DELETE FROM destino WHERE id = ?", (id_destino,))
        except sqlite3.IntegrityError:
            raise DestinoEnUsoError(
                "No se puede eliminar: el destino pertenece a uno o más paquetes.") from None
        if cur.rowcount == 0:
            raise DestinoNoEncontradoError("No existe un destino con ese ID.")
