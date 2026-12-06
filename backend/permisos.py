"""Qué módulos puede usar cada rol (el nombre se compara sin mayúsculas)."""

TODOS = ["panel", "vender", "ventas", "pedidos", "caja", "clientes", "productos",
         "inventario", "compras", "proveedores", "reportes", "usuarios", "basedatos"]

POR_ROL = {
    "administrador": TODOS,
    "admin": TODOS,
    "cajero": ["panel", "vender", "ventas", "pedidos", "caja", "clientes"],
    "inventario": ["panel", "productos", "inventario", "compras", "proveedores"],
}


def modulos_de(rol):
    return POR_ROL.get((rol or "").strip().lower(), ["panel"])


def es_admin(usuario):
    return (usuario["rol"] or "").strip().lower() in ("administrador", "admin")
