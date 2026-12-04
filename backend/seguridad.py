"""Contraseñas (PBKDF2) y sesiones en memoria."""
import hashlib
import hmac
import secrets
import time

ITERACIONES = 310_000
DURACION_SESION = 10 * 60 * 60  # segundos de inactividad
_sesiones = {}


def cifrar(clave):
    sal = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), sal, ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal.hex()}${h.hex()}"


def verificar(clave, guardado):
    try:
        algoritmo, iteraciones, sal, esperado = guardado.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal),
                                int(iteraciones))
        return hmac.compare_digest(h.hex(), esperado)
    except (ValueError, AttributeError):
        return False


def abrir_sesion(usua_id):
    token = secrets.token_urlsafe(32)
    _sesiones[token] = [usua_id, time.time()]
    return token


def usuario_de(token):
    s = _sesiones.get(token)
    if not s or time.time() - s[1] > DURACION_SESION:
        _sesiones.pop(token, None)
        return None
    s[1] = time.time()
    return s[0]


def cerrar_sesion(token):
    _sesiones.pop(token, None)
