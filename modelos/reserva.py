from datetime import date

import validaciones as v

ESTADO_PENDIENTE = "Pendiente"
ESTADO_CONFIRMADA = "Confirmada"
ESTADO_CANCELADA = "Cancelada"


class Reserva:

    def __init__(self, cliente, paquete, fecha_reserva=None,
                 estado=ESTADO_PENDIENTE, id=None):
        self._id = id
        self._cliente = cliente
        self._paquete = paquete
        self._fecha_reserva = v.fecha(fecha_reserva or date.today(), "La fecha de reserva")
        self._estado = estado

    @property
    def id(self):
        return self._id

    @id.setter
    def id(self, valor):
        self._id = valor

    @property
    def cliente(self):
        return self._cliente

    @property
    def paquete(self):
        return self._paquete

    @property
    def fecha_reserva(self):
        return self._fecha_reserva

    @property
    def estado(self):
        return self._estado

    def confirmar(self):
        if self._estado != ESTADO_PENDIENTE:
            raise v.ValidacionError("Solo se puede confirmar una reserva pendiente.")
        self._paquete.descontar_cupo()
        self._estado = ESTADO_CONFIRMADA

    def cancelar(self):
        if self._estado != ESTADO_CONFIRMADA:
            raise v.ValidacionError("Solo se puede cancelar una reserva confirmada.")
        self._paquete.liberar_cupo()
        self._estado = ESTADO_CANCELADA

    def __repr__(self):
        return f"Reserva(id={self._id}, estado={self._estado!r})"
