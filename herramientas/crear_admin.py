"""Crea un administrador o restablece su contraseña."""
import getpass
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import db, seguridad  # noqa: E402
from backend.estados import ESTADOS, adaptar  # noqa: E402

username = input("Usuario [admin]: ").strip() or "admin"
clave = getpass.getpass("Contraseña (mínimo 6, no se ve al escribir): ")
if len(clave) < 6 or clave != getpass.getpass("Repite la contraseña: "):
    sys.exit("La contraseña es muy corta o no coincide.")

with db.transaccion() as conn:
    adaptar(conn)
    rol = db.uno(conn, """SELECT role_id FROM rol
                          WHERE lower(role_nombre) IN ('administrador','admin') LIMIT 1""")
    rol_id = rol["role_id"] if rol else db.insertar(
        conn, "rol", {"role_nombre": "Administrador", "role_descripcion": "Acceso total"}, "role_id")
    datos = {"usua_role_id": rol_id, "usua_password_hash": seguridad.cifrar(clave),
             "usua_estado": ESTADOS["ACTIVO"]}
    existe = db.uno(conn, "SELECT usua_id FROM usuario WHERE usua_username = %s", (username,))
    if existe:
        if input(f"«{username}» ya existe. ¿Hacerlo administrador con esta clave? (s/n): ").lower() != "s":
            sys.exit("No se cambió nada.")
        db.actualizar(conn, "usuario", datos, "usua_id", existe["usua_id"])
    else:
        datos.update(usua_nombre="Administrador", usua_apellido="Principal",
                     usua_username=username, usua_email=f"{username}@heladeria.local", usua_fecha_creacion=datetime.now())
        db.insertar(conn, "usuario", datos, "usua_id")
print(f"Listo. Inicia sesión con el usuario «{username}».")
