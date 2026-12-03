import validaciones as v
from modelos.paquete import SinCuposError
from modelos.reserva import ESTADO_CANCELADA, ESTADO_CONFIRMADA, Reserva


class ReservaNoEncontradaError(LookupError):
    """No existe una reserva con ese id para ese cliente."""


class ReservaRepositorio:
    def __init__(self, bd, repo_paquetes):
        self._bd = bd
        self._paquetes = repo_paquetes

    def guardar(self, reserva):
        if reserva.estado != ESTADO_CONFIRMADA:
            raise v.ValidacionError("Solo se guardan reservas confirmadas.")
        if reserva.cliente.id is None or reserva.paquete.id is None:
            raise v.ValidacionError("El cliente y el paquete deben estar guardados.")
        with self._bd.transaccion() as con:
            cur = con.execute(
                "UPDATE paquete SET cupos = cupos - 1 WHERE id = ? AND cupos > 0",
                (reserva.paquete.id,))
            if cur.rowcount == 0:
                raise SinCuposError("El paquete no tiene cupos disponibles.")
            cur = con.execute(
                "INSERT INTO reserva (id_usuario, id_paquete, fecha_reserva, estado) "
                "VALUES (?, ?, ?, ?)",
                (reserva.cliente.id, reserva.paquete.id,
                 reserva.fecha_reserva.isoformat(), reserva.estado))
        reserva.id = cur.lastrowid
        return reserva

    def cancelar(self, reserva):
        if reserva.estado != ESTADO_CANCELADA or reserva.id is None:
            raise v.ValidacionError("La reserva debe estar cancelada y guardada.")
        with self._bd.transaccion() as con:
            cur = con.execute(
                "UPDATE reserva SET estado = ? WHERE id = ? AND estado = ? AND id_usuario = ? AND id_paquete = ?",
                (ESTADO_CANCELADA, reserva.id, ESTADO_CONFIRMADA,
                 reserva.cliente.id, reserva.paquete.id))
            if cur.rowcount == 0:
                raise v.ValidacionError("La reserva ya estaba cancelada.")
            con.execute("UPDATE paquete SET cupos = cupos + 1 WHERE id = ?",
                        (reserva.paquete.id,))

    def _a_reserva(self, fila, cliente, paquete):
        return Reserva(cliente, paquete, fecha_reserva=fila["fecha_reserva"],
                       estado=fila["estado"], id=fila["id"])

    def obtener(self, id_reserva, cliente):
        fila = self._bd.conectar().execute(
            "SELECT * FROM reserva WHERE id = ? AND id_usuario = ?",
            (id_reserva, cliente.id)).fetchone()
        if fila is None:
            raise ReservaNoEncontradaError("No existe una reserva tuya con ese ID.")
        return self._a_reserva(fila, cliente, self._paquetes.obtener(fila["id_paquete"]))

    def listar_de(self, cliente):
        filas = self._bd.conectar().execute(
            "SELECT * FROM reserva WHERE id_usuario = ? ORDER BY fecha_reserva DESC, id DESC",
            (cliente.id,)).fetchall()
        paquetes = {}
        reservas = []
        for f in filas:
            if f["id_paquete"] not in paquetes:
                paquetes[f["id_paquete"]] = self._paquetes.obtener(f["id_paquete"])
            reservas.append(self._a_reserva(f, cliente, paquetes[f["id_paquete"]]))
        return reservas
