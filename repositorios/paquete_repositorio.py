import sqlite3

import validaciones as v
from modelos.destino import Destino
from modelos.paquete import PaqueteTuristico


class PaqueteNoEncontradoError(LookupError):
    """No existe un paquete con ese id."""


class PaqueteConReservasError(v.ValidacionError):
    """El paquete tiene reservas y no puede eliminarse."""


_SQL_DESTINOS = (
    "SELECT pd.id_paquete AS id_paquete, d.id AS id, d.nombre AS nombre, d.pais AS pais, "
    "d.descripcion AS descripcion, d.precio_base AS precio_base "
    "FROM paquete_destino pd JOIN destino d ON d.id = pd.id_destino "
)


class PaqueteRepositorio:
    def __init__(self, bd):
        self._bd = bd

    @staticmethod
    def _a_destino(fila):
        return Destino(fila["nombre"], fila["pais"], fila["descripcion"],
                       fila["precio_base"], id=fila["id"])

    @staticmethod
    def _a_paquete(fila, destinos):
        return PaqueteTuristico(fila["nombre"], fila["descripcion"], fila["fecha_inicio"],
                                fila["fecha_termino"], fila["costo"], fila["cupos"],
                                destinos, id=fila["id"])

    @staticmethod
    def _ids_destinos(paquete):
        ids = [d.id for d in paquete.destinos]
        if any(i is None for i in ids):
            raise v.ValidacionError("Todos los destinos del paquete deben estar guardados.")
        return ids

    @staticmethod
    def _guardar_destinos(con, id_paquete, ids):
        for id_destino in ids:
            con.execute("INSERT INTO paquete_destino (id_paquete, id_destino) VALUES (?, ?)",
                        (id_paquete, id_destino))

    def crear(self, paquete):
        paquete.validar()
        ids = self._ids_destinos(paquete)
        try:
            with self._bd.transaccion() as con:
                cur = con.execute(
                    "INSERT INTO paquete (nombre, descripcion, fecha_inicio, fecha_termino, "
                    "costo, cupos) VALUES (?, ?, ?, ?, ?, ?)",
                    (paquete.nombre, paquete.descripcion, paquete.fecha_inicio.isoformat(),
                     paquete.fecha_termino.isoformat(), paquete.costo, paquete.cupos))
                self._guardar_destinos(con, cur.lastrowid, ids)
        except sqlite3.IntegrityError:
            raise v.ValidacionError(
                "No se pudo guardar el paquete: verifica que los destinos existan.") from None
        paquete.id = cur.lastrowid
        paquete._cupos_leidos = paquete.cupos
        return paquete

    def obtener(self, id_paquete):
        con = self._bd.conectar()
        fila = con.execute("SELECT * FROM paquete WHERE id = ?", (id_paquete,)).fetchone()
        if fila is None:
            return None
        filas = con.execute(_SQL_DESTINOS + "WHERE pd.id_paquete = ? "
                            "ORDER BY d.nombre COLLATE NOCASE", (id_paquete,)).fetchall()
        paquete = self._a_paquete(fila, [self._a_destino(f) for f in filas])
        paquete._cupos_leidos = paquete.cupos
        return paquete

    def listar(self):
        con = self._bd.conectar()
        por_paquete = {}
        for f in con.execute(_SQL_DESTINOS + "ORDER BY d.nombre COLLATE NOCASE").fetchall():
            por_paquete.setdefault(f["id_paquete"], []).append(self._a_destino(f))
        filas = con.execute("SELECT * FROM paquete ORDER BY fecha_inicio, id").fetchall()
        paquetes = [self._a_paquete(f, por_paquete.get(f["id"], [])) for f in filas]
        for paquete in paquetes:
            paquete._cupos_leidos = paquete.cupos
        return paquetes

    def actualizar(self, paquete):
        paquete.validar()
        if paquete.id is None:
            raise PaqueteNoEncontradoError("El paquete no ha sido guardado.")
        ids = self._ids_destinos(paquete)
        try:
            with self._bd.transaccion() as con:
                cur = con.execute(
                    "UPDATE paquete SET nombre = ?, descripcion = ?, fecha_inicio = ?, "
                    "fecha_termino = ?, costo = ?, cupos = ? WHERE id = ? AND cupos = ?",
                    (paquete.nombre, paquete.descripcion, paquete.fecha_inicio.isoformat(),
                     paquete.fecha_termino.isoformat(), paquete.costo, paquete.cupos,
                     paquete.id, getattr(paquete, "_cupos_leidos", paquete.cupos)))
                if cur.rowcount == 0:
                    if con.execute("SELECT 1 FROM paquete WHERE id = ?", (paquete.id,)).fetchone():
                        raise v.ValidacionError("Los cupos cambiaron. Vuelve a consultar el paquete antes de editarlo.")
                    raise PaqueteNoEncontradoError("No existe un paquete con ese ID.")
                con.execute("DELETE FROM paquete_destino WHERE id_paquete = ?", (paquete.id,))
                self._guardar_destinos(con, paquete.id, ids)
        except sqlite3.IntegrityError:
            raise v.ValidacionError(
                "No se pudo guardar el paquete: verifica que los destinos existan.") from None
        paquete._cupos_leidos = paquete.cupos
        return paquete

    def eliminar(self, id_paquete):
        try:
            with self._bd.transaccion() as con:
                cur = con.execute("DELETE FROM paquete WHERE id = ?", (id_paquete,))
        except sqlite3.IntegrityError:
            raise PaqueteConReservasError(
                "No se puede eliminar: el paquete tiene reservas.") from None
        if cur.rowcount == 0:
            raise PaqueteNoEncontradoError("No existe un paquete con ese ID.")
