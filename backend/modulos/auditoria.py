"""Auditoría dentro de las pantallas (no es una pantalla aparte).

Cada tabla de negocio tiene una tabla aud_* que llenan los triggers trg_aud_* en cada INSERT,
UPDATE o DELETE (con el usuario real de la aplicación, ver database/mejoras.sql). Aquí solo se LEE:

* historial(entidad, id): todos los cambios de un registro (botón «Historial» de cada pantalla),
  con lo que cambió en cada UPDATE.
* huella(): la última fila de auditoría de un registro; la usan las pantallas para avisar
  «quedó registrado en aud_producto».
* reciente: los últimos cambios de la base (panel de inicio del administrador).

Las consultas usan los índices ix_aud_* creados por mejoras.sql.
"""
from .. import db, permisos
from ..rutas import ruta
from ..validacion import ErrorApp

# entidad -> (tabla aud_, columna id, módulos que pueden verla, etiqueta, tablas relacionadas)
# Relacionadas: (tabla aud_, columna que apunta al registro, etiqueta)
ENTIDADES = {
    "clientes": ("aud_cliente", "clie_id", ("clientes", "vender", "pedidos"), "Cliente", []),
    "proveedores": ("aud_proveedor", "prov_id", ("proveedores", "compras"), "Proveedor", []),
    "categorias": ("aud_categoria_producto", "cate_id", ("productos",), "Categoría", []),
    "metodos-pago": ("aud_metodo_pago", "meto_id", ("usuarios",), "Método de pago", []),
    "roles": ("aud_rol", "role_id", ("usuarios",), "Rol", []),
    "usuarios": ("aud_usuario", "usua_id", ("usuarios",), "Usuario", []),
    "productos": ("aud_producto", "prod_id", ("productos",), "Producto",
                  [("aud_producto_insumo", "pins_prod_id", "Receta")]),
    "insumos": ("aud_insumo", "insu_id", ("inventario", "productos", "compras"), "Insumo", []),
    "ventas": ("aud_venta", "vent_id", ("ventas", "vender", "pedidos"), "Venta",
               [("aud_detalle_venta", "dven_vent_id", "Detalle"), ("aud_pago", "pago_vent_id", "Pago")]),
    "compras": ("aud_compra", "comp_id", ("compras",), "Compra",
                [("aud_detalle_compra", "dcom_comp_id", "Detalle")]),
    "pedidos": ("aud_pedido_pendiente", "ppen_id", ("pedidos", "vender"), "Pedido",
                [("aud_detalle_pedido_pendiente", "dppe_ppen_id", "Detalle")]),
    "cajas": ("aud_caja", "caja_id", ("caja",), "Caja", []),
}
COLUMNAS_AUD = {"fecha_operacion", "usuario_operacion", "operacion"}
SECRETAS = {"usua_password_hash"}  # nunca se muestran; solo se avisa que cambiaron
OPERACION = {"I": "Creó", "U": "Modificó", "D": "Eliminó"}

# Tablas de «actividad reciente»: (tabla aud_, columna id, etiqueta)
RECIENTE = [("aud_venta", "vent_id", "Venta", "ventas"), ("aud_producto", "prod_id", "Producto", "productos"),
            ("aud_insumo", "insu_id", "Insumo", "insumos"), ("aud_cliente", "clie_id", "Cliente", "clientes"),
            ("aud_proveedor", "prov_id", "Proveedor", "proveedores"), ("aud_compra", "comp_id", "Compra", "compras"),
            ("aud_usuario", "usua_id", "Usuario", "usuarios"), ("aud_caja", "caja_id", "Caja", "cajas"),
            ("aud_pedido_pendiente", "ppen_id", "Pedido", "pedidos"),
            ("aud_categoria_producto", "cate_id", "Categoría", "categorias"),
            ("aud_rol", "role_id", "Rol", "roles"), ("aud_metodo_pago", "meto_id", "Método de pago", "metodos-pago")]


def huella(conn, entidad, id):
    """Última fila de auditoría del registro: {'auditoria': {...}} para añadir a la respuesta."""
    tabla, col = ENTIDADES[entidad][:2]
    f = db.uno(conn, f"""SELECT operacion, usuario_operacion AS usuario FROM {tabla}
                         WHERE {col} = %s ORDER BY fecha_operacion DESC, ctid DESC LIMIT 1""", (id,))
    return {"auditoria": {"tabla": tabla, "operacion": f["operacion"], "usuario": f["usuario"]}} if f else {}


_PRIMERA = {}


def _primera(conn, tabla):
    """Primera columna de una tabla aud_* (el id del registro original). Se lee del catálogo."""
    if tabla not in _PRIMERA:
        _PRIMERA[tabla] = db.uno(conn, """SELECT a.attname AS c FROM pg_attribute a
                                          WHERE a.attrelid = ('public.' || quote_ident(%s))::regclass AND a.attnum = 1""",
                                 (tabla,))["c"]
    return _PRIMERA[tabla]


def _eventos(conn, tabla, donde, id, etiqueta):
    """Filas de auditoría cuyo `donde` vale `id`, de la más antigua a la más reciente.

    En un UPDATE se calcula qué columnas cambiaron comparando con la fila anterior del mismo registro.
    """
    pk = _primera(conn, tabla)
    filas = db.todos(conn, f"""SELECT * FROM (SELECT *, ctid AS orden FROM {tabla} WHERE {donde} = %s
                               ORDER BY fecha_operacion DESC, ctid DESC LIMIT 300) t
                               ORDER BY fecha_operacion, orden""", (id,))
    eventos, anterior = [], {}
    for f in filas:
        datos = {k: v for k, v in f.items() if k not in COLUMNAS_AUD and k != "orden"}
        ev = {"tabla": tabla, "etiqueta": etiqueta, "operacion": f["operacion"], "registro": datos[pk],
              "fecha": f["fecha_operacion"], "usuario": f["usuario_operacion"], "cambios": [], "datos": {}}
        previo = anterior.get(datos[pk])
        if f["operacion"] == "U" and previo:
            ev["cambios"] = [{"campo": k, "antes": "••••" if k in SECRETAS else previo[k],
                              "despues": "••••" if k in SECRETAS else v}
                             for k, v in datos.items() if previo[k] != v]
        else:
            ev["datos"] = {k: v for k, v in datos.items() if v is not None and k not in SECRETAS}
        anterior[datos[pk]] = datos
        eventos.append(ev)
    return eventos


@ruta("GET", "/api/historial", modulo=None)
def historial(ctx):
    """Cambios de un registro (y de sus detalles) leídos de las tablas aud_*."""
    entidad = ctx.consulta.get("entidad", "")
    try:
        id = int(ctx.consulta.get("id", ""))
    except ValueError:
        raise ErrorApp("Registro no válido.")
    if entidad not in ENTIDADES:
        raise ErrorApp("Ese registro no tiene historial.", 404)
    tabla, col, modulos, etiqueta, relacionadas = ENTIDADES[entidad]
    if not set(modulos) & set(permisos.modulos_de(ctx.usuario["rol"])):
        raise ErrorApp("Tu rol no tiene permiso para esta acción.", 403)
    eventos = _eventos(ctx.conn, tabla, col, id, etiqueta)
    for rel_tabla, rel_col, rel_etiqueta in relacionadas:
        eventos += _eventos(ctx.conn, rel_tabla, rel_col, id, rel_etiqueta)
    eventos.sort(key=lambda e: e["fecha"], reverse=True)
    return {"tabla": tabla, "eventos": eventos[:200]}


@ruta("GET", "/api/auditoria/reciente", modulo="panel", admin=True)
def reciente(ctx):
    """Últimos cambios de las tablas principales (usa los índices ix_aud_*_fecha)."""
    partes = [f"""(SELECT '{t}' AS tabla, '{et}' AS etiqueta, '{ent}' AS entidad, {c} AS id, operacion,
                          fecha_operacion AS fecha, usuario_operacion AS usuario
                   FROM {t} ORDER BY fecha_operacion DESC LIMIT 15)"""
              for t, c, et, ent in RECIENTE]
    return db.todos(ctx.conn, " UNION ALL ".join(partes) + " ORDER BY fecha DESC LIMIT 15")
