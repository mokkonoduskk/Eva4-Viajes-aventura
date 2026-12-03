import validaciones as v
from modelos.destino import Destino


class SinCuposError(v.ValidacionError):
    """El paquete no tiene cupos disponibles."""


class PaqueteTuristico:
    def __init__(self, nombre, descripcion, fecha_inicio, fecha_termino,
                 costo, cupos, destinos=None, id=None):
        self._id = id
        self._destinos = []
        self.nombre = nombre
        self.descripcion = descripcion
        self.definir_fechas(fecha_inicio, fecha_termino)
        self.costo = costo
        self.cupos = cupos
        for destino in destinos or []:
            self.agregar_destino(destino)

    @property
    def id(self):
        return self._id

    @id.setter
    def id(self, valor):
        self._id = valor

    @property
    def nombre(self):
        return self._nombre

    @nombre.setter
    def nombre(self, valor):
        self._nombre = v.texto_obligatorio(valor, "El nombre del paquete", 100)

    @property
    def descripcion(self):
        return self._descripcion

    @descripcion.setter
    def descripcion(self, valor):
        self._descripcion = v.texto_opcional(valor, "La descripción", 500)

    @property
    def fecha_inicio(self):
        return self._fecha_inicio

    @property
    def fecha_termino(self):
        return self._fecha_termino

    def definir_fechas(self, inicio, termino):
        """Las dos fechas se validan juntas (RF-06)."""
        inicio = v.fecha(inicio, "La fecha de inicio")
        termino = v.fecha(termino, "La fecha de término")
        v.rango_fechas(inicio, termino)
        self._fecha_inicio = inicio
        self._fecha_termino = termino

    @property
    def costo(self):
        return self._costo

    @costo.setter
    def costo(self, valor):
        self._costo = v.numero(valor, "El costo", permitir_cero=True)

    @property
    def cupos(self):
        return self._cupos

    @cupos.setter
    def cupos(self, valor):
        self._cupos = v.entero_no_negativo(valor, "Los cupos")

    @property
    def destinos(self):
        return tuple(self._destinos)

    def agregar_destino(self, destino):
        if not isinstance(destino, Destino):
            raise v.ValidacionError("Solo se pueden agregar objetos Destino.")
        if any(d is destino or (d.id is not None and d.id == destino.id)
               for d in self._destinos):
            raise v.ValidacionError("El destino ya está en el paquete.")
        self._destinos.append(destino)

    def reemplazar_destinos(self, destinos):
        anteriores = self._destinos
        self._destinos = []
        try:
            for destino in destinos:
                self.agregar_destino(destino)
            if not self._destinos:
                raise v.ValidacionError("El paquete debe incluir al menos un destino.")
        except Exception:
            self._destinos = anteriores
            raise

    def calcular_costo_total(self):
        total = sum(d.precio_base for d in self._destinos) + self._costo
        return round(total, 2)

    def hay_disponibilidad(self):
        return self._cupos > 0

    def descontar_cupo(self):
        if not self.hay_disponibilidad():
            raise SinCuposError("El paquete no tiene cupos disponibles.")
        self._cupos -= 1

    def liberar_cupo(self):
        self._cupos += 1

    def validar(self):
        if not self._destinos:
            raise v.ValidacionError("El paquete debe incluir al menos un destino.")
        v.rango_fechas(self._fecha_inicio, self._fecha_termino)
        return True

    def __repr__(self):
        return (f"PaqueteTuristico(id={self._id}, nombre={self._nombre!r}, "
                f"cupos={self._cupos})")
