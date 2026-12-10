"""Altas, consultas, cambios y bajas de las tablas maestras sencillas."""
from datetime import datetime

from .. import consultas, db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, texto
from .auditoria import huella

# (columna, etiqueta, longitud, obligatorio)
CATALOGOS = {
    "clientes": {
        "tabla": "cliente", "pk": "clie_id", "orden": "clie_nombre",
        "leer": ("clientes", "vender", "pedidos"), "escribir": ("clientes", "vender", "pedidos"),
        "campos": [("clie_nombre", "Nombre", 150, True), ("clie_telefono", "Teléfono", 20, False),
                   ("clie_email", "Correo", 150, False), ("clie_direccion", "Dirección", 255, False)],
        "fecha_alta": "clie_fecha_registro",
        "remoto": True,  # miles de filas: se busca en el servidor (idx_cliente_email) en vez de cargarlas todas
    },
    "proveedores": {
        "tabla": "proveedor", "pk": "prov_id", "orden": "prov_nombre",
        "leer": ("proveedores", "compras"), "escribir": ("proveedores",),
        "campos": [("prov_nombre", "Nombre", 100, True), ("prov_telefono", "Teléfono", 20, False),
                   ("prov_email", "Correo", 150, False), ("prov_direccion", "Dirección", 255, False),
                   ("prov_contacto", "Persona de contacto", 100, False)],
        "estado": "prov_estado",
    },
    "categorias": {
        "tabla": "categoria_producto", "pk": "cate_id", "orden": "cate_nombre",
        "leer": ("productos", "vender", "pedidos"), "escribir": ("productos",),
        "campos": [("cate_nombre", "Nombre", 100, True), ("cate_descripcion", "Descripción", 255, False)],
    },
    "metodos-pago": {
        "tabla": "metodo_pago", "pk": "meto_id", "orden": "meto_id",
        "leer": ("usuarios", "vender", "pedidos"), "escribir": ("usuarios",),
        "campos": [("meto_nombre", "Nombre", 50, True), ("meto_descripcion", "Descripción", 255, False)],
    },
    "roles": {
        "tabla": "rol", "pk": "role_id", "orden": "role_id",
        "leer": ("usuarios",), "escribir": ("usuarios",),
        "campos": [("role_nombre", "Nombre", 100, True), ("role_descripcion", "Descripción", 255, False)],
    },
}


def _datos(cat, d):
    datos = {c: texto(d, c, et, largo, obl) for c, et, largo, obl in cat["campos"]}
    if "estado" in cat:
        estado = d.get(cat["estado"]) or ESTADOS["ACTIVO"]
        if estado not in (ESTADOS["ACTIVO"], ESTADOS["INACTIVO"]):
            raise ErrorApp("Estado no válido.")
        datos[cat["estado"]] = estado
    return datos


def _registrar(nombre, cat):
    tabla, pk, base = cat["tabla"], cat["pk"], f"/api/{nombre}"

    @ruta("GET", base, modulo=cat["leer"])
    def listar(ctx):
        if cat.get("remoto"):
            return _buscar(ctx, cat)
        return db.todos(ctx.conn, f"SELECT * FROM {tabla} ORDER BY {cat['orden']}")

    @ruta("POST", base, modulo=cat["escribir"])
    def crear(ctx):
        datos = _datos(cat, ctx.datos)
        if "fecha_alta" in cat:
            datos[cat["fecha_alta"]] = datetime.now()
        nuevo = db.insertar(ctx.conn, tabla, datos, pk)
        return {"id": nuevo, **huella(ctx.conn, nombre, nuevo)}

    @ruta("PUT", base + "/{id}", modulo=cat["escribir"])
    def editar(ctx, id):
        if not db.actualizar(ctx.conn, tabla, _datos(cat, ctx.datos), pk, id):
            raise ErrorApp("El registro no existe.", 404)
        return huella(ctx.conn, nombre, id)

    @ruta("DELETE", base + "/{id}", modulo=cat["escribir"])
    def borrar(ctx, id):
        if not ctx.conn.execute(f"DELETE FROM {tabla} WHERE {pk} = %s", (id,)).rowcount:
            raise ErrorApp("El registro no existe.", 404)
        return huella(ctx.conn, nombre, id)


def _buscar(ctx, cat):
    """Lista de una tabla grande: los últimos 100 o la búsqueda del usuario.

    Un correo completo se busca con «=» y usa el índice idx_cliente_email. El nombre o teléfono se
    buscan con ILIKE '%texto%', que ningún índice B-tree puede acelerar (recorre la tabla).
    """
    q = (ctx.consulta.get("q") or "").strip()
    sql, params = f"SELECT * FROM {cat['tabla']}", []
    if "@" in q and " " not in q:
        sql += " WHERE clie_email = %s"; params = [q]
    elif q:
        sql += " WHERE clie_nombre ILIKE %s OR clie_telefono ILIKE %s"; params = [f"%{q}%"] * 2
    sql += f" ORDER BY {cat['pk']} DESC LIMIT {consultas.LIMITE}"
    plan = consultas.plan_si_se_pide(ctx, sql, params)
    return plan or db.todos(ctx.conn, sql, params)


for _nombre, _cat in CATALOGOS.items():
    _registrar(_nombre, _cat)


@ruta("GET", "/api/clientes-buscar", modulo=("vender", "pedidos", "clientes"))
def buscar_clientes(ctx):
    """Búsqueda por nombre, teléfono o correo para el punto de venta (la base tiene miles)."""
    q = (ctx.consulta.get("q") or "").strip()
    if len(q) < 2:
        return []
    return db.todos(ctx.conn, """
        SELECT clie_id, clie_nombre, clie_telefono FROM cliente
        WHERE clie_nombre ILIKE %s OR clie_telefono ILIKE %s OR clie_email ILIKE %s
        ORDER BY clie_nombre LIMIT 25""", ((f"%{q}%",) * 3))
