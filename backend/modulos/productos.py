"""Productos y su receta (producto_insumo)."""
from .. import db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, numero, texto
from .auditoria import huella


@ruta("GET", "/api/productos", modulo=("productos", "vender", "pedidos"))
def listar(ctx):
    conn = ctx.conn
    productos = db.todos(conn, """
        SELECT p.*, c.cate_nombre FROM producto p
        LEFT JOIN categoria_producto c ON c.cate_id = p.prod_cate_id
        ORDER BY p.prod_nombre""")
    recetas = db.todos(conn, """
        SELECT r.pins_prod_id, r.pins_insu_id, r.pins_cantidad_requerida,
               i.insu_nombre, i.insu_unidad_medida, i.insu_costo_unitario, i.insu_stock_actual
        FROM producto_insumo r JOIN insumo i ON i.insu_id = r.pins_insu_id
        ORDER BY i.insu_nombre""")
    # Las vistas v_producto_costo y v_producto_disponibilidad calculan costo, margen y unidades
    # que alcanzan con el stock actual.
    costos = {r["prod_id"]: r for r in db.todos(conn, "SELECT * FROM v_producto_costo")}
    disponibles = {r["prod_id"]: r["unidades_disponibles"]
                   for r in db.todos(conn, "SELECT * FROM v_producto_disponibilidad")}
    for p in productos:
        receta = [r for r in recetas if r["pins_prod_id"] == p["prod_id"]]
        p["receta"] = receta
        p["costo"] = costos[p["prod_id"]]["costo_receta"]
        p["margen"] = costos[p["prod_id"]]["margen"]
        # None = producto sin receta (no se controla el inventario).
        p["disponibles"] = disponibles[p["prod_id"]] if receta else None
    return productos


def _datos(d):
    estado = d.get("prod_estado") or ESTADOS["ACTIVO"]
    if estado not in (ESTADOS["ACTIVO"], ESTADOS["INACTIVO"]):
        raise ErrorApp("Estado no válido.")
    return {
        "prod_cate_id": entero(d.get("prod_cate_id"), "Categoría"),
        "prod_nombre": texto(d, "prod_nombre", "Nombre", 100, True),
        "prod_descripcion": texto(d, "prod_descripcion", "Descripción", 255),
        "prod_precio_venta": numero(d.get("prod_precio_venta"), "Precio de venta", positivo=True),
        "prod_estado": estado,
    }


def _guardar_receta(conn, prod_id, receta):
    if not isinstance(receta, list):
        raise ErrorApp("La receta no es válida.")
    conn.execute("DELETE FROM producto_insumo WHERE pins_prod_id = %s", (prod_id,))
    vistos = set()
    for r in receta:
        insu = entero(r.get("pins_insu_id"), "Insumo")
        if insu in vistos:
            raise ErrorApp("Hay un insumo repetido en la receta.")
        vistos.add(insu)
        db.insertar(conn, "producto_insumo", {
            "pins_prod_id": prod_id, "pins_insu_id": insu,
            "pins_cantidad_requerida": numero(r.get("pins_cantidad_requerida"),
                                              "Cantidad de la receta", 3, positivo=True)}, "pins_id")


@ruta("POST", "/api/productos", modulo="productos")
def crear(ctx):
    nuevo = db.insertar(ctx.conn, "producto", _datos(ctx.datos), "prod_id")
    _guardar_receta(ctx.conn, nuevo, ctx.datos.get("receta", []))
    return {"id": nuevo, **huella(ctx.conn, "productos", nuevo)}


@ruta("PUT", "/api/productos/{id}", modulo="productos")
def editar(ctx, id):
    if not db.actualizar(ctx.conn, "producto", _datos(ctx.datos), "prod_id", id):
        raise ErrorApp("El producto no existe.", 404)
    _guardar_receta(ctx.conn, id, ctx.datos.get("receta", []))
    return huella(ctx.conn, "productos", id)


@ruta("DELETE", "/api/productos/{id}", modulo="productos")
def borrar(ctx, id):
    ctx.conn.execute("DELETE FROM producto_insumo WHERE pins_prod_id = %s", (id,))
    ctx.conn.execute("DELETE FROM producto WHERE prod_id = %s", (id,))
    return huella(ctx.conn, "productos", id)


@ruta("POST", "/api/productos/helado", modulo="productos")
def helado_rapido(ctx):
    """Alta rápida con el procedimiento almacenado sp_registrar_helado (valida que el precio sea > 0)."""
    d = ctx.datos
    nombre = texto(d, "nombre", "Nombre", 100, True)
    sabor = texto(d, "sabor", "Sabor", 100, True)
    precio = numero(d.get("precio"), "Precio de venta")  # el procedimiento rechaza precios <= 0
    cate = entero(d.get("cate_id"), "Categoría")
    ctx.conn.execute("CALL sp_registrar_helado(%s, %s, %s, %s, %s)", (nombre, sabor, precio, 1, cate))
    nuevo = db.uno(ctx.conn, "SELECT prod_id FROM producto WHERE prod_nombre = %s", (nombre,))["prod_id"]
    return {"id": nuevo, **huella(ctx.conn, "productos", nuevo)}
