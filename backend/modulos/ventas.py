"""Ventas: detalle, pagos y descuento de insumos en una sola transacción."""
from datetime import datetime
from decimal import Decimal

from .. import db, permisos
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, dinero, entero, lineas, numero, texto
from .caja import caja_abierta
from .inventario import mover


def productos_con_precio(conn, items):
    """Convierte [{prod_id, cantidad}] en líneas usando el precio de la base de datos."""
    salida = []
    for it in items:
        prod_id = entero(it.get("prod_id"), "Producto")
        cantidad = entero(it.get("cantidad"), "Cantidad")
        p = db.uno(conn, """SELECT prod_nombre, prod_precio_venta, prod_estado
                            FROM producto WHERE prod_id = %s""", (prod_id,))
        if not p or p["prod_estado"] != ESTADOS["ACTIVO"]:
            raise ErrorApp("Uno de los productos no existe o está inactivo.")
        salida.append((prod_id, cantidad, p["prod_precio_venta"]))
    return salida


@ruta("POST", "/api/ventas", modulo=("vender", "pedidos"))
def crear(ctx):
    d, conn, usua = ctx.datos, ctx.conn, ctx.usuario["id"]
    caja = caja_abierta(conn, usua)
    if not caja:
        raise ErrorApp("Debes abrir tu caja antes de vender.")

    ppen_id = entero(d.get("ppen_id"), "Pedido", obligatorio=False)
    clie_id = entero(d.get("clie_id"), "Cliente", obligatorio=False)
    if ppen_id:
        pedido = db.uno(conn, "SELECT * FROM pedido_pendiente WHERE ppen_id = %s FOR UPDATE",
                        (ppen_id,))
        if not pedido or pedido["ppen_estado"] in (ESTADOS["PED_ENTREGADO"], ESTADOS["PED_CANCELADO"]):
            raise ErrorApp("Ese pedido ya no se puede cobrar.")
        clie_id = pedido["ppen_clie_id"]
        # Se respetan los precios acordados al tomar el pedido.
        items = [(r["dppe_prod_id"], r["dppe_cantidad"], r["dppe_precio_unitario"]) for r in db.todos(
            conn, "SELECT * FROM detalle_pedido_pendiente WHERE dppe_ppen_id = %s", (ppen_id,))]
        if not items:
            raise ErrorApp("El pedido no tiene productos.")
    else:
        items = productos_con_precio(conn, lineas(d))

    total = dinero(sum((precio * cant for _, cant, precio in items), Decimal(0)))
    pagos = [(entero(p.get("meto_id"), "Método de pago"),
              numero(p.get("monto"), "Monto del pago", positivo=True),
              texto(p, "referencia", "Referencia", 100)) for p in lineas(d, "pagos")]
    if sum(m for _, m, _ in pagos) != total:
        raise ErrorApp(f"Los pagos deben sumar exactamente el total (${total:,.0f}).")

    ahora = datetime.now()
    vent_id = db.insertar(conn, "venta", {
        "vent_clie_id": clie_id, "vent_usua_id": usua, "vent_caja_id": caja["caja_id"],
        "vent_ppen_id": ppen_id, "vent_fecha_venta": ahora, "vent_total_venta": total,
        "vent_estado": ESTADOS["VENTA_COMPLETADA"]}, "vent_id")

    # Bloquea los insumos en orden fijo para evitar interbloqueos entre cajas.
    conn.execute("""SELECT insu_id FROM insumo WHERE insu_id IN (
                      SELECT pins_insu_id FROM producto_insumo WHERE pins_prod_id = ANY(%s))
                    ORDER BY insu_id FOR UPDATE""", ([p for p, _, _ in items],))

    for prod_id, cantidad, precio in items:
        dven_id = db.insertar(conn, "detalle_venta", {
            "dven_vent_id": vent_id, "dven_prod_id": prod_id, "dven_cantidad": cantidad,
            "dven_precio_unitario": precio, "dven_subtotal": dinero(precio * cantidad)}, "dven_id")
        for r in db.todos(conn, """SELECT pins_insu_id, pins_cantidad_requerida
                                   FROM producto_insumo WHERE pins_prod_id = %s""", (prod_id,)):
            mover(conn, r["pins_insu_id"], usua, ESTADOS["MOV_SALIDA"],
                  r["pins_cantidad_requerida"] * cantidad, f"Venta #{vent_id}", dven_id=dven_id)

    for meto_id, monto, referencia in pagos:
        db.insertar(conn, "pago", {
            "pago_vent_id": vent_id, "pago_meto_id": meto_id, "pago_monto": monto,
            "pago_fecha_pago": ahora, "pago_referencia": referencia}, "pago_id")

    if ppen_id:
        db.actualizar(conn, "pedido_pendiente", {"ppen_estado": ESTADOS["PED_ENTREGADO"]},
                      "ppen_id", ppen_id)
    return {"id": vent_id, "total": total}


SELECT_VENTA = """
    SELECT v.*, c.clie_nombre, u.usua_username
    FROM venta v LEFT JOIN cliente c ON c.clie_id = v.vent_clie_id
    LEFT JOIN usuario u ON u.usua_id = v.vent_usua_id"""


@ruta("GET", "/api/ventas", modulo="ventas")
def listar(ctx):
    return db.todos(ctx.conn, SELECT_VENTA + " ORDER BY v.vent_id DESC LIMIT 300")


@ruta("GET", "/api/ventas/{id}", modulo=("ventas", "vender", "pedidos"))
def ver(ctx, id):
    v = db.uno(ctx.conn, SELECT_VENTA + " WHERE v.vent_id = %s", (id,))
    if not v:
        raise ErrorApp("La venta no existe.", 404)
    v["detalles"] = db.todos(ctx.conn, """
        SELECT d.*, p.prod_nombre FROM detalle_venta d
        JOIN producto p ON p.prod_id = d.dven_prod_id
        WHERE d.dven_vent_id = %s ORDER BY d.dven_id""", (id,))
    v["pagos"] = db.todos(ctx.conn, """
        SELECT p.*, m.meto_nombre FROM pago p JOIN metodo_pago m ON m.meto_id = p.pago_meto_id
        WHERE p.pago_vent_id = %s ORDER BY p.pago_id""", (id,))
    return v


@ruta("POST", "/api/ventas/{id}/anular", modulo="ventas", admin=True)
def anular(ctx, id):
    conn = ctx.conn
    v = db.uno(conn, "SELECT * FROM venta WHERE vent_id = %s FOR UPDATE", (id,))
    if not v or v["vent_estado"] != ESTADOS["VENTA_COMPLETADA"]:
        raise ErrorApp("La venta no existe o ya está anulada.")
    caja = db.uno(conn, "SELECT caja_estado FROM caja WHERE caja_id = %s FOR UPDATE",
                  (v["vent_caja_id"],))
    if not caja or caja["caja_estado"] != ESTADOS["CAJA_ABIERTA"]:
        raise ErrorApp("No se puede anular: la caja de esa venta ya fue cerrada.")
    # Devuelve exactamente lo que se descontó, aunque la receta haya cambiado.
    salidas = db.todos(conn, """
        SELECT m.minv_insu_id, m.minv_cantidad, m.minv_dven_id
        FROM movimiento_inventario m JOIN detalle_venta d ON d.dven_id = m.minv_dven_id
        WHERE d.dven_vent_id = %s AND m.minv_tipo_movimiento = %s
        ORDER BY m.minv_insu_id""", (id, ESTADOS["MOV_SALIDA"]))
    for s in salidas:
        mover(conn, s["minv_insu_id"], ctx.usuario["id"], ESTADOS["MOV_ENTRADA"],
              s["minv_cantidad"], f"Anulación venta #{id}", dven_id=s["minv_dven_id"])
    db.actualizar(conn, "venta", {"vent_estado": ESTADOS["VENTA_ANULADA"]}, "vent_id", id)
    if v["vent_ppen_id"]:
        db.actualizar(conn, "pedido_pendiente", {"ppen_estado": ESTADOS["PED_CANCELADO"]},
                      "ppen_id", v["vent_ppen_id"])
    return {}
