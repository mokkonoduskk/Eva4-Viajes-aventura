from datetime import datetime, timedelta

import config
import seguridad
import validaciones as v
from modelos.reserva import Reserva, ESTADO_CONFIRMADA

ROL_CLIENTE = "cliente"
ROL_ADMINISTRADOR = "administrador"


class Usuario:
    def __init__(self, nombre, correo, password_hash, rol=ROL_CLIENTE, id=None,
                 intentos_fallidos=0, bloqueado_hasta=None):
        if rol not in (ROL_CLIENTE, ROL_ADMINISTRADOR):
            raise v.ValidacionError("Rol no válido.")
        if not isinstance(password_hash, str) or not password_hash:
            raise v.ValidacionError("Falta el hash de la contraseña.")
        self._id = id
        self.nombre = nombre
        self.correo = correo
        self._password_hash = password_hash
        self._rol = rol
        self._intentos_fallidos = v.entero_no_negativo(intentos_fallidos, "Los intentos")
        self._bloqueado_hasta = bloqueado_hasta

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
        self._nombre = v.texto_obligatorio(valor, "El nombre", 100)

    @property
    def correo(self):
        return self._correo

    @correo.setter
    def correo(self, valor):
        self._correo = v.correo(valor)

    @property
    def password_hash(self):
        return self._password_hash

    @property
    def rol(self):
        return self._rol

    @property
    def intentos_fallidos(self):
        return self._intentos_fallidos

    @property
    def bloqueado_hasta(self):
        return self._bloqueado_hasta

    def verificar_password(self, password):
        return seguridad.verificar_password(password, self._password_hash)

    def registrar_fallo(self, ahora=None, max_intentos=None, minutos_bloqueo=None):
        """Suma un intento fallido y bloquea al llegar al máximo (RNF-03)."""
        ahora = ahora or datetime.now()
        max_intentos = max_intentos or config.max_intentos()
        minutos = minutos_bloqueo or config.minutos_bloqueo()
        self._intentos_fallidos += 1
        if self._intentos_fallidos >= max_intentos:
            self._bloqueado_hasta = ahora + timedelta(minutes=minutos)

    def reiniciar_intentos(self):
        self._intentos_fallidos = 0
        self._bloqueado_hasta = None

    def esta_bloqueado(self, ahora=None):
        if self._bloqueado_hasta is None:
            return False
        ahora = ahora or datetime.now()
        if ahora >= self._bloqueado_hasta:
            self.reiniciar_intentos()
            return False
        return True

    def __repr__(self):
        return f"{type(self).__name__}(id={self._id}, correo={self._correo!r})"


class Cliente(Usuario):
    """Consulta paquetes, reserva, cancela y ve su historial (HU-03, HU-06, HU-07, HU-10).

    Los repositorios se conectan con conectar_repositorios() después de iniciar
    sesión. Los objetos en memoria se recargan en cada operación del menú.
    """

    def __init__(self, nombre, correo, password_hash, id=None,
                 intentos_fallidos=0, bloqueado_hasta=None):
        super().__init__(nombre, correo, password_hash, ROL_CLIENTE, id,
                         intentos_fallidos, bloqueado_hasta)
        self._reservas = []
        self._repo_paquetes = None
        self._repo_reservas = None

    def conectar_repositorios(self, paquetes=None, reservas=None):
        if paquetes is not None:
            self._repo_paquetes = paquetes
        if reservas is not None:
            self._repo_reservas = reservas

    def _paquetes(self):
        if self._repo_paquetes is None:
            raise RuntimeError("El cliente no tiene el repositorio de paquetes conectado.")
        return self._repo_paquetes

    def consultar_paquetes(self):
        return self._paquetes().listar()

    def obtener_paquete(self, id_paquete):
        return self._paquetes().obtener(id_paquete)

    def reservar(self, paquete):
        reserva = Reserva(self, paquete)
        reserva.confirmar()
        if self._repo_reservas is not None:
            try:
                self._repo_reservas.guardar(reserva)
            except Exception:
                paquete.liberar_cupo()
                raise
        self._reservas.append(reserva)
        return reserva

    def cancelar_reserva(self, reserva):
        propia = reserva.cliente is self or (
            self._id is not None and reserva.cliente.id == self._id)
        if not propia:
            raise PermissionError("Solo puedes cancelar tus propias reservas.")
        reserva.cancelar()
        if self._repo_reservas is not None:
            try:
                self._repo_reservas.cancelar(reserva)
            except Exception:
                reserva._estado = ESTADO_CONFIRMADA
                reserva.paquete.descontar_cupo()
                raise

    def obtener_reserva(self, id_reserva):
        if self._repo_reservas is None:
            raise RuntimeError("El cliente no tiene el repositorio de reservas conectado.")
        return self._repo_reservas.obtener(id_reserva, self)

    def ver_historial(self):
        if self._repo_reservas is not None:
            self._reservas = list(self._repo_reservas.listar_de(self))
        return tuple(self._reservas)

    def cargar_historial(self, reservas):
        self._reservas = list(reservas)


class Administrador(Usuario):
    def __init__(self, nombre, correo, password_hash, id=None,
                 intentos_fallidos=0, bloqueado_hasta=None):
        super().__init__(nombre, correo, password_hash, ROL_ADMINISTRADOR, id,
                         intentos_fallidos, bloqueado_hasta)
        self._repo_destinos = None
        self._repo_paquetes = None

    def conectar_repositorios(self, destinos=None, paquetes=None):
        if destinos is not None:
            self._repo_destinos = destinos
        if paquetes is not None:
            self._repo_paquetes = paquetes

    def _destinos(self):
        if self._repo_destinos is None:
            raise RuntimeError("El administrador no tiene el repositorio de destinos conectado.")
        return self._repo_destinos

    def _paquetes(self):
        if self._repo_paquetes is None:
            raise RuntimeError("El administrador no tiene el repositorio de paquetes conectado.")
        return self._repo_paquetes

    def crear_destino(self, destino):
        return self._destinos().crear(destino)

    def editar_destino(self, destino):
        return self._destinos().actualizar(destino)

    def eliminar_destino(self, id_destino):
        self._destinos().eliminar(id_destino)

    def obtener_destino(self, id_destino):
        return self._destinos().obtener(id_destino)

    def listar_destinos(self):
        return self._destinos().listar()

    def crear_paquete(self, paquete):
        return self._paquetes().crear(paquete)

    def editar_paquete(self, paquete):
        return self._paquetes().actualizar(paquete)

    def eliminar_paquete(self, id_paquete):
        self._paquetes().eliminar(id_paquete)

    def obtener_paquete(self, id_paquete):
        return self._paquetes().obtener(id_paquete)

    def listar_paquetes(self):
        return self._paquetes().listar()


def crear_usuario(rol, nombre, correo, password_hash, **datos):
    if rol == ROL_CLIENTE:
        return Cliente(nombre, correo, password_hash, **datos)
    if rol == ROL_ADMINISTRADOR:
        return Administrador(nombre, correo, password_hash, **datos)
    raise v.ValidacionError("Rol no válido.")
