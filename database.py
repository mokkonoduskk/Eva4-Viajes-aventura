import sqlite3
from contextlib import contextmanager

import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL DEFAULT 'cliente'
        CHECK (rol IN ('administrador', 'cliente')),
    intentos_fallidos INTEGER NOT NULL DEFAULT 0 CHECK (intentos_fallidos >= 0),
    bloqueado_hasta TEXT
);

CREATE TABLE IF NOT EXISTS destino (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    pais TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    precio_base REAL NOT NULL CHECK (precio_base > 0)
);

CREATE TABLE IF NOT EXISTS paquete (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    fecha_inicio TEXT NOT NULL,
    fecha_termino TEXT NOT NULL,
    costo REAL NOT NULL DEFAULT 0 CHECK (costo >= 0),
    cupos INTEGER NOT NULL CHECK (cupos >= 0),
    CHECK (fecha_termino >= fecha_inicio)
);

CREATE TABLE IF NOT EXISTS paquete_destino (
    id_paquete INTEGER NOT NULL
        REFERENCES paquete(id) ON DELETE CASCADE,
    id_destino INTEGER NOT NULL
        REFERENCES destino(id) ON DELETE RESTRICT,
    PRIMARY KEY (id_paquete, id_destino)
);

CREATE TABLE IF NOT EXISTS reserva (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario INTEGER NOT NULL REFERENCES usuario(id),
    id_paquete INTEGER NOT NULL REFERENCES paquete(id),
    fecha_reserva TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'Confirmada'
        CHECK (estado IN ('Confirmada', 'Cancelada'))
);
"""


class BaseDatos:

    def __init__(self, ruta=None):
        self._ruta = ruta or config.ruta_base_datos()
        self._conexion = None

    def conectar(self):
        if self._conexion is None:
            con = sqlite3.connect(self._ruta)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            self._conexion = con
        return self._conexion

    def cerrar(self):
        if self._conexion is not None:
            self._conexion.close()
            self._conexion = None

    @contextmanager
    def transaccion(self):

        con = self.conectar()
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise

    def crear_esquema(self):
        con = self.conectar()
        con.executescript(ESQUEMA)
        con.commit()

    def __enter__(self):
        self.conectar()
        return self

    def __exit__(self, *_):
        self.cerrar()
