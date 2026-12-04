import hmac
import logging
import time
from datetime import datetime

from .. import config, db, permisos, seguridad
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, texto

_fallos = {}  # usuario (minúsculas) -> (intentos, hora del último)


def datos_usuario(conn, usua_id):
    return db.uno(conn, """
        SELECT u.usua_id AS id, u.usua_username AS username, u.usua_estado AS estado,
               u.usua_nombre || ' ' || u.usua_apellido AS nombre, r.role_nombre AS rol
        FROM usuario u LEFT JOIN rol r ON r.role_id = u.usua_role_id
        WHERE u.usua_id = %s""", (usua_id,))


def _respuesta(u):
    return {"usuario": u, "modulos": permisos.modulos_de(u["rol"]),
            "admin": permisos.es_admin(u), "estados": ESTADOS,
            "negocio": config.cargar()["nombre"]}


def _abrir(conn, usua_id):
    resp = _respuesta(datos_usuario(conn, usua_id))
    resp["token"] = seguridad.abrir_sesion(usua_id)
    return resp


def _hay_usuarios(conn):
    return db.uno(conn, "SELECT EXISTS (SELECT 1 FROM usuario) AS hay")["hay"]


@ruta("GET", "/api/info", publica=True)
def info(ctx):
    # configurado=False -> la pantalla de ingreso ofrece crear el primer administrador.
    return {"negocio": config.cargar()["nombre"], "configurado": _hay_usuarios(ctx.conn),
            "con_codigo": bool(config.cargar()["codigo"])}


@ruta("POST", "/api/configurar", publica=True)
def configurar(ctx):
    """Primer arranque: crea el administrador. Solo funciona si no existe ningún usuario."""
    d = ctx.datos
    ctx.conn.execute("LOCK TABLE usuario IN EXCLUSIVE MODE")
    if _hay_usuarios(ctx.conn):
        # Ya hay usuarios: solo se crea un administrador con el código de config.ini.
        codigo = config.cargar()["codigo"]
        intentos, ultimo = _fallos.get("#codigo", (0, 0))
        if intentos >= 5 and time.time() - ultimo < 60:
            raise ErrorApp("Demasiados intentos. Espera un minuto.", 429)
        if not codigo or not hmac.compare_digest(str(d.get("codigo") or ""), codigo):
            _fallos["#codigo"] = (intentos + 1, time.time())
            raise ErrorApp("Código de autorización incorrecto. Revisa «codigo_registro» en config.ini.", 403)
        _fallos.pop("#codigo", None)
    clave = str(d.get("clave") or "")
    if len(clave) < 6:
        raise ErrorApp("La contraseña debe tener mínimo 6 caracteres.")
    rol = db.uno(ctx.conn, """SELECT role_id FROM rol
                              WHERE lower(role_nombre) IN ('administrador','admin') LIMIT 1""")
    rol_id = rol["role_id"] if rol else db.insertar(
        ctx.conn, "rol", {"role_nombre": "Administrador", "role_descripcion": "Acceso total"}, "role_id")
    username = texto(d, "username", "Usuario", 100, True)
    uid = db.insertar(ctx.conn, "usuario", {
        "usua_role_id": rol_id, "usua_nombre": texto(d, "nombre", "Nombre", 100, True),
        "usua_apellido": texto(d, "apellido", "Apellido", 100, True),
        "usua_username": username,
        # Algunas bases exigen correo (NOT NULL): si no se escribe, se genera uno interno.
        "usua_email": texto(d, "email", "Correo", 150) or f"{username}@heladeria.local",
        "usua_password_hash": seguridad.cifrar(clave), "usua_estado": ESTADOS["ACTIVO"],
        "usua_fecha_creacion": datetime.now()}, "usua_id")
    return _abrir(ctx.conn, uid)


@ruta("POST", "/api/login", publica=True)
def login(ctx):
    username = texto(ctx.datos, "username", "Usuario", 100, True)
    clave = str(ctx.datos.get("clave") or "")
    llave = username.lower()
    intentos, ultimo = _fallos.get(llave, (0, 0))
    if intentos >= 5 and time.time() - ultimo < 60:
        raise ErrorApp("Demasiados intentos. Espera un minuto.", 429)
    u = db.uno(ctx.conn, """SELECT usua_id, usua_password_hash, usua_estado
                            FROM usuario WHERE lower(usua_username) = lower(%s)""", (username,))
    if u and u["usua_estado"] != ESTADOS["ACTIVO"]:
        logging.warning("Ingreso rechazado: el estado de «%s» es %r y la app espera %r "
                        "(ajusta backend/estados.py si tu base usa otro texto).",
                        username, u["usua_estado"], ESTADOS["ACTIVO"])
    elif u and not str(u["usua_password_hash"]).startswith("pbkdf2_sha256$"):
        logging.warning("Ingreso rechazado: «%s» tiene la contraseña en otro formato. "
                        "Restablécela con herramientas/crear_admin.py.", username)
    if (not u or u["usua_estado"] != ESTADOS["ACTIVO"]
            or not seguridad.verificar(clave, u["usua_password_hash"])):
        _fallos[llave] = (intentos + 1, time.time())
        raise ErrorApp("Usuario o contraseña incorrectos.", 401)
    _fallos.pop(llave, None)
    return _abrir(ctx.conn, u["usua_id"])


@ruta("GET", "/api/sesion")
def sesion(ctx):
    return _respuesta(ctx.usuario)


@ruta("POST", "/api/logout")
def logout(ctx):
    seguridad.cerrar_sesion(ctx.token)
    return {}


@ruta("POST", "/api/mi-clave")
def mi_clave(ctx):
    nueva = str(ctx.datos.get("nueva") or "")
    if len(nueva) < 6:
        raise ErrorApp("La nueva contraseña debe tener mínimo 6 caracteres.")
    actual = db.uno(ctx.conn, "SELECT usua_password_hash AS h FROM usuario WHERE usua_id=%s",
                    (ctx.usuario["id"],))["h"]
    if not seguridad.verificar(str(ctx.datos.get("actual") or ""), actual):
        raise ErrorApp("La contraseña actual no es correcta.")
    db.actualizar(ctx.conn, "usuario", {"usua_password_hash": seguridad.cifrar(nueva)},
                  "usua_id", ctx.usuario["id"])
    return {}
