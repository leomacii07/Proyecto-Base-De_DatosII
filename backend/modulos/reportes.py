from datetime import date, timedelta

from .. import db, permisos
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, fecha


@ruta("GET", "/api/panel", modulo="panel")
def panel(ctx):
    mods = permisos.modulos_de(ctx.usuario["rol"])
    salida = {}
    if "vender" in mods:
        salida["hoy"] = db.uno(ctx.conn, """
            SELECT COUNT(*) AS cantidad, COALESCE(SUM(vent_total_venta), 0) AS total FROM venta
            WHERE vent_estado = %s AND vent_fecha_venta >= %s""",
            (ESTADOS["VENTA_COMPLETADA"], date.today()))
    if "pedidos" in mods:
        salida["pedidos"] = db.uno(ctx.conn, """
            SELECT COUNT(*) AS n FROM pedido_pendiente WHERE ppen_estado = ANY(%s)""",
            ([ESTADOS["PED_PENDIENTE"], ESTADOS["PED_PREPARACION"]],))["n"]
    if "inventario" in mods or "vender" in mods:
        # Vista v_insumo_bajo_stock (definida en la base de datos).
        salida["bajo_stock"] = db.todos(ctx.conn, """
            SELECT insu_nombre, insu_stock_actual, insu_stock_minimo, insu_unidad_medida
            FROM v_insumo_bajo_stock ORDER BY insu_nombre""")
    if "ventas" in mods:
        # Función fn_total_ventas_registradas().
        salida["ventas_registradas"] = db.uno(
            ctx.conn, "SELECT fn_total_ventas_registradas() AS n")["n"]
<<<<<<< HEAD
    if permisos.es_admin(ctx.usuario):
        from .respaldos import _listar_respaldos
        copias = _listar_respaldos()
        salida["ultimo_respaldo"] = copias[0]["fecha"] if copias else None
        salida["es_admin"] = True
=======
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
    return salida


@ruta("GET", "/api/reportes", modulo="reportes")
def reportes(ctx):
    hasta = fecha(ctx.consulta.get("hasta"), "Hasta", date.today())
    desde = fecha(ctx.consulta.get("desde"), "Desde", hasta - timedelta(days=29))
    if desde > hasta:
        raise ErrorApp("La fecha inicial es posterior a la final.")
    rango = (ESTADOS["VENTA_COMPLETADA"], desde, hasta + timedelta(days=1))
    donde = "v.vent_estado = %s AND v.vent_fecha_venta >= %s AND v.vent_fecha_venta < %s"
    return {
        "desde": desde, "hasta": hasta,
        "por_dia": db.todos(ctx.conn, f"""
            SELECT v.vent_fecha_venta::date AS dia, COUNT(*) AS ventas,
                   SUM(v.vent_total_venta) AS total
            FROM venta v WHERE {donde} GROUP BY 1 ORDER BY 1""", rango),
        "productos": db.todos(ctx.conn, f"""
            SELECT p.prod_nombre AS producto, SUM(d.dven_cantidad) AS unidades,
                   SUM(d.dven_subtotal) AS total
            FROM detalle_venta d JOIN venta v ON v.vent_id = d.dven_vent_id
            JOIN producto p ON p.prod_id = d.dven_prod_id
            WHERE {donde} GROUP BY p.prod_nombre ORDER BY unidades DESC LIMIT 10""", rango),
        "metodos": db.todos(ctx.conn, f"""
            SELECT m.meto_nombre AS metodo, SUM(p.pago_monto) AS total
            FROM pago p JOIN venta v ON v.vent_id = p.pago_vent_id
            JOIN metodo_pago m ON m.meto_id = p.pago_meto_id
            WHERE {donde} GROUP BY m.meto_nombre ORDER BY total DESC""", rango),
        "compras": db.uno(ctx.conn, """
            SELECT COALESCE(SUM(comp_total_compra), 0) AS total FROM compra
            WHERE comp_estado = %s AND comp_fecha_compra BETWEEN %s AND %s""",
            (ESTADOS["COMPRA_COMPLETADA"], desde, hasta))["total"],
    }
