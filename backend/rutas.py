"""Registro de rutas de la API: @ruta("GET", "/api/x/{id}", modulo="x")."""
import re

RUTAS = []


def ruta(metodo, patron, modulo=None, publica=False, admin=False):
    """modulo: texto o tupla de módulos; basta con tener acceso a uno."""
    regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", patron) + "$")
    modulos = (modulo,) if isinstance(modulo, str) else modulo

    def registrar(fn):
        RUTAS.append((metodo, regex, fn, modulos, publica, admin))
        return fn
    return registrar
