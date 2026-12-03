import validaciones as v


class Destino:
    def __init__(self, nombre, pais, descripcion, precio_base, id=None):
        self._id = id
        self.nombre = nombre
        self.pais = pais
        self.descripcion = descripcion
        self.precio_base = precio_base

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
        self._nombre = v.texto_obligatorio(valor, "El nombre del destino", 100)

    @property
    def pais(self):
        return self._pais

    @pais.setter
    def pais(self, valor):
        self._pais = v.texto_obligatorio(valor, "El país", 100)

    @property
    def descripcion(self):
        return self._descripcion

    @descripcion.setter
    def descripcion(self, valor):
        self._descripcion = v.texto_opcional(valor, "La descripción", 500)

    @property
    def precio_base(self):
        return self._precio_base

    @precio_base.setter
    def precio_base(self, valor):
        self._precio_base = v.numero(valor, "El precio base")

    def validar(self):
        """Revalida el objeto completo (útil antes de guardarlo)."""
        self.nombre = self._nombre
        self.pais = self._pais
        self.descripcion = self._descripcion
        self.precio_base = self._precio_base
        return True

    def __repr__(self):
        return f"Destino(id={self._id}, nombre={self._nombre!r}, pais={self._pais!r})"
