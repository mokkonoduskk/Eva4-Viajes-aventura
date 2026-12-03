import seguridad
import validaciones as v
from modelos.usuario import Administrador, Cliente
from repositorios.usuario_repositorio import CorreoDuplicadoError

MENSAJE_GENERICO = "Correo o contraseña incorrectos."
MENSAJE_BLOQUEO = MENSAJE_GENERICO


class ErrorAutenticacion(Exception):
    """Credenciales inválidas. El mensaje nunca dice qué dato falló (RNF-03)."""

class CuentaBloqueadaError(ErrorAutenticacion):
    """La cuenta está bloqueada por exceso de intentos fallidos."""

class Autenticador:
    def __init__(self, repo_usuarios):
        self._repo = repo_usuarios

    def _validar_registro(self, nombre, correo, password):
        nombre = v.texto_obligatorio(nombre, "El nombre", 100)
        correo = v.correo(correo)
        v.politica_password(password)
        if self._repo.existe_correo(correo):
            raise CorreoDuplicadoError("El correo ya está registrado.")
        return nombre, correo

    def registrar(self, nombre, correo, password):
        nombre, correo = self._validar_registro(nombre, correo, password)
        cliente = Cliente(nombre, correo, seguridad.hashear_password(password))
        return self._repo.crear(cliente)

    def registrar_administrador(self, nombre, correo, password):
        nombre, correo = self._validar_registro(nombre, correo, password)
        admin = Administrador(nombre, correo, seguridad.hashear_password(password))
        return self._repo.crear(admin)

    def iniciar_sesion(self, correo, password, ahora=None):
        try:
            correo = v.correo(correo)
        except v.ValidacionError:
            raise ErrorAutenticacion(MENSAJE_GENERICO) from None
        if not isinstance(password, str) or not password:
            raise ErrorAutenticacion(MENSAJE_GENERICO)

        with self._repo.bloquear_intentos():
            usuario = self._repo.obtener_por_correo(correo)
            if usuario is None:
                raise ErrorAutenticacion(MENSAJE_GENERICO)
            if usuario.esta_bloqueado(ahora):
                raise CuentaBloqueadaError(MENSAJE_BLOQUEO)

            if not usuario.verificar_password(password):
                usuario.registrar_fallo(ahora)
                self._repo.guardar_intentos(usuario)
                if usuario.esta_bloqueado(ahora):
                    raise CuentaBloqueadaError(MENSAJE_BLOQUEO)
                raise ErrorAutenticacion(MENSAJE_GENERICO)

            usuario.reiniciar_intentos()
            self._repo.guardar_intentos(usuario)
            return usuario