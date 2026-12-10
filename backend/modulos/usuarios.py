from datetime import datetime

from .. import db, permisos, seguridad
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, texto
from .auditoria import huella


@ruta("GET", "/api/usuarios", modulo="usuarios")
def listar(ctx):
    return db.todos(ctx.conn, """
        SELECT u.usua_id, u.usua_role_id, u.usua_nombre, u.usua_apellido, u.usua_email,
               u.usua_username, u.usua_estado, u.usua_fecha_creacion, r.role_nombre
        FROM usuario u LEFT JOIN rol r ON r.role_id = u.usua_role_id
        ORDER BY u.usua_nombre, u.usua_apellido""")


def _datos(d):
    estado = d.get("usua_estado") or ESTADOS["ACTIVO"]
    if estado not in (ESTADOS["ACTIVO"], ESTADOS["INACTIVO"]):
        raise ErrorApp("Estado no válido.")
    username = texto(d, "usua_username", "Usuario", 100, True)
    return {
        "usua_role_id": entero(d.get("usua_role_id"), "Rol"),
        "usua_nombre": texto(d, "usua_nombre", "Nombre", 100, True),
        "usua_apellido": texto(d, "usua_apellido", "Apellido", 100, True),
        "usua_email": texto(d, "usua_email", "Correo", 150) or f"{username}@heladeria.local",
        "usua_username": username,
        "usua_estado": estado,
    }


def _clave(d, obligatoria):
    clave = str(d.get("clave") or "")
    if not clave and not obligatoria:
        return None
    if len(clave) < 6:
        raise ErrorApp("La contraseña debe tener mínimo 6 caracteres.")
    return seguridad.cifrar(clave)


@ruta("POST", "/api/usuarios", modulo="usuarios")
def crear(ctx):
    datos = _datos(ctx.datos)
    datos["usua_password_hash"] = _clave(ctx.datos, True)
    datos["usua_fecha_creacion"] = datetime.now()
    nuevo = db.insertar(ctx.conn, "usuario", datos, "usua_id")
    return {"id": nuevo, **huella(ctx.conn, "usuarios", nuevo)}


@ruta("PUT", "/api/usuarios/{id}", modulo="usuarios")
def editar(ctx, id):
    datos = _datos(ctx.datos)
    clave = _clave(ctx.datos, False)
    if clave:
        datos["usua_password_hash"] = clave
    if id == ctx.usuario["id"]:
        rol = db.uno(ctx.conn, "SELECT role_nombre AS rol FROM rol WHERE role_id=%s",
                     (datos["usua_role_id"],))
        if datos["usua_estado"] != ESTADOS["ACTIVO"] or not rol or not permisos.es_admin(rol):
            raise ErrorApp("No puedes desactivarte ni quitarte el rol de administrador.")
    if not db.actualizar(ctx.conn, "usuario", datos, "usua_id", id):
        raise ErrorApp("El usuario no existe.", 404)
    return huella(ctx.conn, "usuarios", id)
