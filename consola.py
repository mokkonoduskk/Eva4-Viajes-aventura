import getpass
import logging

import validaciones as v
from autenticador import Autenticador, ErrorAutenticacion
from modelos.destino import Destino
from modelos.paquete import PaqueteTuristico
from modelos.usuario import ROL_ADMINISTRADOR
from repositorios.destino_repositorio import DestinoNoEncontradoError, DestinoRepositorio
from repositorios.paquete_repositorio import PaqueteNoEncontradoError, PaqueteRepositorio
from repositorios.usuario_repositorio import UsuarioRepositorio
from repositorios.reserva_repositorio import ReservaRepositorio, ReservaNoEncontradaError

log = logging.getLogger(__name__)


def formato_precio(valor):
    return "$" + f"{valor:,.0f}".replace(",", ".")


class AppConsola:
    def __init__(self, bd, entrada=input, entrada_secreta=getpass.getpass, salida=print):
        self._in = entrada
        self._secreto = entrada_secreta
        self._out = salida
        self._repo_destinos = DestinoRepositorio(bd)
        self._repo_paquetes = PaqueteRepositorio(bd)
        self._repo_reservas = ReservaRepositorio(bd, self._repo_paquetes)
        self._auth = Autenticador(UsuarioRepositorio(bd))

    # utilidades de entrada
    def _pedir(self, texto):
        return self._in(texto).strip()

    def _pedir_id(self, texto="ID del destino: "):
        valor = self._pedir(texto)
        if not (valor.isascii() and valor.isdecimal() and len(valor) <= 18):
            raise v.ValidacionError("El ID debe ser un número entero.")
        if int(valor) == 0:
            raise v.ValidacionError("El ID debe ser positivo.")
        return int(valor)

    def _pedir_entero(self, texto, campo):
        return self._entero_de(self._pedir(texto), campo)

    @staticmethod
    def _entero_de(valor, campo):
        if not (valor.isascii() and valor.isdecimal() and len(valor) <= 18):
            raise v.ValidacionError(f"{campo} debe ser un número entero sin puntos ni comas.")
        return int(valor)

    def _pedir_fecha(self, texto, campo):
        return v.fecha(self._pedir(texto), campo)

    def _pedir_precio(self, texto="Precio base (solo números, sin puntos ni comas, ej. 300000): "):
        valor = self._pedir(texto)
        if not (valor.isascii() and valor.isdecimal() and len(valor) <= 18):
            raise v.ValidacionError("El precio debe ser un número entero sin puntos ni comas.")
        return int(valor)

    def _menu(self, titulo, opciones):
        while True:
            self._out(f"\n--- {titulo} ---")
            for clave, texto in opciones:
                self._out(f"  {clave}. {texto}")
            eleccion = self._pedir("Elige una opción: ")
            if eleccion in {c for c, _ in opciones}:
                return eleccion
            self._out("Opción no válida. Intenta de nuevo.")

    def _intentar(self, accion, *args):
        try:
            return accion(*args)
        except (v.ValidacionError, ErrorAutenticacion, DestinoNoEncontradoError,
                PaqueteNoEncontradoError, ReservaNoEncontradaError, PermissionError) as error:
            self._out(f"✖ {error}")
        except (KeyboardInterrupt, EOFError):
            raise
        except Exception:
            log.error("Error inesperado durante una operación")
            self._out("✖ Ocurrió un error inesperado. Intenta nuevamente.")
        return None

    # flujo principal
    def ejecutar(self):
        self._out("=== Viajes Aventura ===")
        try:
            while True:
                opcion = self._menu("Menú principal", [
                    ("1", "Registrarse"), ("2", "Iniciar sesión"), ("0", "Salir")])
                if opcion == "1":
                    self._intentar(self._registrar)
                elif opcion == "2":
                    usuario = self._intentar(self._iniciar_sesion)
                    if usuario:
                        self._menu_de(usuario)
                else:
                    break
        except (KeyboardInterrupt, EOFError):
            self._out()
        self._out("¡Hasta pronto!")

    def _registrar(self):
        nombre = self._pedir("Nombre: ")
        correo = self._pedir("Correo: ")
        self._out("La contraseña debe tener 8 a 64 caracteres, con mayúscula, número y símbolo.")
        clave = self._secreto("Contraseña: ")
        if clave != self._secreto("Repite la contraseña: "):
            raise v.ValidacionError("Las contraseñas no coinciden.")
        self._auth.registrar(nombre, correo, clave)
        self._out("✔ Cuenta creada. Ya puedes iniciar sesión.")

    def _iniciar_sesion(self):
        correo = self._pedir("Correo: ")
        clave = self._secreto("Contraseña: ")
        usuario = self._auth.iniciar_sesion(correo, clave)
        self._out(f"✔ Bienvenido/a, {usuario.nombre}.")
        return usuario

    def _menu_de(self, usuario):
        if usuario.rol == ROL_ADMINISTRADOR:
            usuario.conectar_repositorios(destinos=self._repo_destinos,
                                          paquetes=self._repo_paquetes)
            self._menu_administrador(usuario)
        else:
            usuario.conectar_repositorios(paquetes=self._repo_paquetes, reservas=self._repo_reservas)
            self._menu_cliente(usuario)
        self._out("Sesión cerrada.")

    # menú del cliente
    def _menu_cliente(self, cliente):
        acciones = {"1": self._consultar_paquetes, "2": self._detalle_paquete,
                    "3": self._reservar, "4": self._historial, "5": self._cancelar_reserva}
        while True:
            opcion = self._menu("Menú del cliente", [
                ("1", "Consultar paquetes turísticos"),
                ("2", "Consultar disponibilidad y costos"),
                ("3", "Realizar reserva"), ("4", "Consultar historial de reservas"),
                ("5", "Cancelar reserva"), ("0", "Cerrar sesión")])
            if opcion == "0":
                return
            self._intentar(acciones[opcion], cliente)

    def _consultar_paquetes(self, cliente):
        paquetes = cliente.consultar_paquetes()
        if not paquetes:
            self._out("No hay paquetes registrados.")
        for p in paquetes:
            self._out(f"ID {p.id}: {p.nombre} | {p.fecha_inicio} al {p.fecha_termino} | "
                      f"Cupos: {p.cupos} | {formato_precio(p.calcular_costo_total())} | "
                      + ("Disponible" if p.hay_disponibilidad() else "No disponible"))
        return paquetes

    def _detalle_paquete(self, cliente):
        p = self._buscar_paquete(cliente)
        self._out(f"{p.nombre}: {p.descripcion}")
        self._out(f"Fechas: {p.fecha_inicio} al {p.fecha_termino}")
        self._out("Destinos: " + ", ".join(d.nombre for d in p.destinos))
        self._out(f"Cupos disponibles: {p.cupos} | Costo total: {formato_precio(p.calcular_costo_total())}")
        self._out("Disponible" if p.hay_disponibilidad() else "No disponible")
        return p

    def _reservar(self, cliente):
        if not self._consultar_paquetes(cliente):
            return
        p = self._detalle_paquete(cliente)
        if not p.hay_disponibilidad():
            raise v.ValidacionError("El paquete no tiene cupos disponibles.")
        if self._pedir("¿Confirmar reserva? (s/n): ").lower() != "s":
            self._out("Operación cancelada.")
            return
        reserva = cliente.reservar(p)
        self._out(f"Reserva confirmada con ID {reserva.id}.")

    def _historial(self, cliente):
        reservas = cliente.ver_historial()
        if not reservas:
            self._out("No tienes reservas registradas.")
        for r in reservas:
            self._out(f"ID {r.id}: {r.paquete.nombre} | {r.fecha_reserva} | {r.estado}")
        return reservas

    def _cancelar_reserva(self, cliente):
        if not self._historial(cliente):
            return
        reserva = cliente.obtener_reserva(self._pedir_id("ID de la reserva: "))
        if self._pedir("¿Cancelar reserva? (s/n): ").lower() != "s":
            self._out("Operación cancelada.")
            return
        cliente.cancelar_reserva(reserva)
        self._out("Reserva cancelada. Cupo liberado.")

    # menú del administrador
    def _menu_administrador(self, admin):
        acciones = {
            "1": self._listar_destinos,
            "2": self._registrar_destino,
            "3": self._modificar_destino,
            "4": self._eliminar_destino,
            "5": self._listar_paquetes,
            "6": self._crear_paquete,
            "7": self._modificar_paquete,
            "8": self._eliminar_paquete,
        }
        while True:
            opcion = self._menu("Menú del administrador", [
                ("1", "Ver destinos"), ("2", "Registrar destino"),
                ("3", "Modificar destino"), ("4", "Eliminar destino"),
                ("5", "Ver paquetes"), ("6", "Crear paquete"),
                ("7", "Modificar paquete"), ("8", "Eliminar paquete"),
                ("0", "Cerrar sesión")])
            if opcion == "0":
                return
            self._intentar(acciones[opcion], admin)

    def _listar_destinos(self, admin):
        destinos = admin.listar_destinos()
        if not destinos:
            self._out("No hay destinos registrados.")
            return
        self._out(f"\n{'ID':<5}{'Nombre':<28}{'País':<18}{'Precio base':>12}")
        for d in destinos:
            self._out(f"{d.id:<5}{d.nombre[:26]:<28}{d.pais[:16]:<18}{formato_precio(d.precio_base):>12}")

    def _registrar_destino(self, admin):
        nombre = self._pedir("Nombre: ")
        pais = self._pedir("País: ")
        descripcion = self._pedir("Descripción (opcional): ")
        precio = self._pedir_precio()
        destino = admin.crear_destino(Destino(nombre, pais, descripcion, precio))
        self._out(f"✔ Destino registrado con ID {destino.id}.")

    def _buscar_destino(self, admin):
        destino = admin.obtener_destino(self._pedir_id())
        if destino is None:
            raise DestinoNoEncontradoError("No existe un destino con ese ID.")
        return destino

    def _modificar_destino(self, admin):
        destino = self._buscar_destino(admin)
        self._out("Deja un campo vacío para conservar su valor actual.")
        nombre = self._pedir(f"Nombre [{destino.nombre}]: ")
        pais = self._pedir(f"País [{destino.pais}]: ")
        descripcion = self._pedir(f"Descripción [{destino.descripcion}]: ")
        precio = self._pedir(f"Precio base [{int(destino.precio_base)}]: ")
        if nombre:
            destino.nombre = nombre
        if pais:
            destino.pais = pais
        if descripcion:
            destino.descripcion = descripcion
        if precio:
            if not precio.isdigit():
                raise v.ValidacionError("El precio debe ser un número entero sin puntos ni comas.")
            destino.precio_base = int(precio)
        admin.editar_destino(destino)
        self._out("✔ Destino actualizado.")

    def _eliminar_destino(self, admin):
        destino = self._buscar_destino(admin)
        respuesta = self._pedir(f"¿Eliminar «{destino.nombre}»? (s/n): ").lower()
        if respuesta != "s":
            self._out("Operación cancelada.")
            return
        admin.eliminar_destino(destino.id)
        self._out("✔ Destino eliminado.")

    # paquetes
    def _pedir_destinos(self, admin, texto, opcional=False):
        """Muestra los destinos y pide IDs separados por coma.

        Con opcional=True, una respuesta vacía devuelve None (conservar los actuales).
        """
        self._listar_destinos(admin)
        respuesta = self._pedir(texto)
        if opcional and not respuesta:
            return None
        partes = [p.strip() for p in respuesta.split(",")]
        if not all(p.isascii() and p.isdecimal() and len(p) <= 18 and int(p) > 0
                   for p in partes):
            raise v.ValidacionError("Indica los IDs de los destinos separados por coma (ej. 1,3).")
        destinos = []
        for p in partes:
            destino = admin.obtener_destino(int(p))
            if destino is None:
                raise DestinoNoEncontradoError(f"No existe el destino con ID {p}.")
            destinos.append(destino)
        return destinos

    def _buscar_paquete(self, admin):
        paquete = admin.obtener_paquete(self._pedir_id("ID del paquete: "))
        if paquete is None:
            raise PaqueteNoEncontradoError("No existe un paquete con ese ID.")
        return paquete

    def _listar_paquetes(self, admin):
        paquetes = admin.listar_paquetes()
        if not paquetes:
            self._out("No hay paquetes registrados.")
            return
        self._out(f"\n{'ID':<5}{'Nombre':<24}{'Fechas':<26}{'Cupos':<7}{'Costo total':>12}")
        for p in paquetes:
            fechas = f"{p.fecha_inicio.isoformat()} al {p.fecha_termino.isoformat()}"
            total = formato_precio(p.calcular_costo_total())
            self._out(f"{p.id:<5}{p.nombre[:22]:<24}{fechas:<26}{p.cupos:<7}{total:>12}")
            self._out("     Destinos: " + ", ".join(d.nombre for d in p.destinos))

    def _crear_paquete(self, admin):
        if not admin.listar_destinos():
            raise v.ValidacionError("Primero debes registrar al menos un destino.")
        nombre = self._pedir("Nombre del paquete: ")
        descripcion = self._pedir("Descripción (opcional): ")
        inicio = self._pedir_fecha("Fecha de inicio (AAAA-MM-DD, ej. 2027-01-10): ",
                                   "La fecha de inicio")
        termino = self._pedir_fecha("Fecha de término (AAAA-MM-DD): ", "La fecha de término")
        v.rango_fechas(inicio, termino)
        costo = self._pedir_entero("Costo propio del paquete (entero, 0 si no aplica): ", "El costo")
        cupos = self._pedir_entero("Cupos disponibles: ", "Los cupos")
        destinos = self._pedir_destinos(admin, "IDs de los destinos del paquete (ej. 1,3): ")
        paquete = admin.crear_paquete(
            PaqueteTuristico(nombre, descripcion, inicio, termino, costo, cupos, destinos))
        self._out(f"✔ Paquete creado con ID {paquete.id}. "
                  f"Costo total: {formato_precio(paquete.calcular_costo_total())}.")

    def _modificar_paquete(self, admin):
        paquete = self._buscar_paquete(admin)
        self._out("Deja un campo vacío para conservar su valor actual.")
        nombre = self._pedir(f"Nombre [{paquete.nombre}]: ")
        descripcion = self._pedir(f"Descripción [{paquete.descripcion}]: ")
        inicio = self._pedir(f"Fecha de inicio [{paquete.fecha_inicio.isoformat()}]: ")
        termino = self._pedir(f"Fecha de término [{paquete.fecha_termino.isoformat()}]: ")
        costo = self._pedir(f"Costo propio [{int(paquete.costo)}]: ")
        cupos = self._pedir(f"Cupos disponibles [{paquete.cupos}]: ")
        self._out("Destinos actuales: " + ", ".join(d.nombre for d in paquete.destinos))
        ids = self._pedir_destinos(
            admin, "IDs de los destinos (ej. 1,3), vacío para conservar: ", opcional=True)
        if nombre:
            paquete.nombre = nombre
        if descripcion:
            paquete.descripcion = descripcion
        if inicio or termino:
            paquete.definir_fechas(inicio or paquete.fecha_inicio, termino or paquete.fecha_termino)
        if costo:
            paquete.costo = self._entero_de(costo, "El costo")
        if cupos:
            paquete.cupos = self._entero_de(cupos, "Los cupos")
        if ids is not None:
            paquete.reemplazar_destinos(ids)
        admin.editar_paquete(paquete)
        self._out(f"✔ Paquete actualizado. Costo total: "
                  f"{formato_precio(paquete.calcular_costo_total())}.")

    def _eliminar_paquete(self, admin):
        paquete = self._buscar_paquete(admin)
        respuesta = self._pedir(f"¿Eliminar «{paquete.nombre}»? (s/n): ").lower()
        if respuesta != "s":
            self._out("Operación cancelada.")
            return
        admin.eliminar_paquete(paquete.id)
        self._out("✔ Paquete eliminado.")