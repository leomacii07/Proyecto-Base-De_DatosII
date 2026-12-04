"""Pedidos pendientes. Se convierten en venta al cobrarlos (ver ventas.py)."""
from datetime import datetime
from decimal import Decimal

from .. import db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, dinero, entero, fecha_hora, lineas, texto
from .ventas import productos_con_precio


@ruta("GET", "/api/pedidos", modulo="pedidos")
def listar(ctx):
    pedidos = db.todos(ctx.conn, """
        SELECT p.*, c.clie_nombre, c.clie_telefono, u.usua_username
        FROM pedido_pendiente p
        LEFT JOIN cliente c ON c.clie_id = p.ppen_clie_id
        LEFT JOIN usuario u ON u.usua_id = p.ppen_usua_id
        ORDER BY p.ppen_id DESC LIMIT 200""")
    detalles = db.todos(ctx.conn, """
        SELECT d.*, p.prod_nombre FROM detalle_pedido_pendiente d
        JOIN producto p ON p.prod_id = d.dppe_prod_id
        WHERE d.dppe_ppen_id = ANY(%s) ORDER BY d.dppe_id""",
        ([p["ppen_id"] for p in pedidos],))
    for p in pedidos:
        p["detalles"] = [d for d in detalles if d["dppe_ppen_id"] == p["ppen_id"]]
    return pedidos


@ruta("POST", "/api/pedidos", modulo="pedidos")
def crear(ctx):
    d = ctx.datos
    items = productos_con_precio(ctx.conn, lineas(d))
    nuevo = db.insertar(ctx.conn, "pedido_pendiente", {
        "ppen_clie_id": entero(d.get("clie_id"), "Cliente"),
        "ppen_usua_id": ctx.usuario["id"], "ppen_fecha_pedido": datetime.now(),
        "ppen_fecha_estimada": fecha_hora(d.get("fecha_estimada"), "Fecha de entrega"),
        "ppen_total_estimado": dinero(sum((p * c for _, c, p in items), Decimal(0))),
        "ppen_estado": ESTADOS["PED_PENDIENTE"],
        "ppen_observaciones": texto(d, "observaciones", "Observaciones", 255)}, "ppen_id")
    for prod_id, cantidad, precio in items:
        db.insertar(ctx.conn, "detalle_pedido_pendiente", {
            "dppe_ppen_id": nuevo, "dppe_prod_id": prod_id, "dppe_cantidad": cantidad,
            "dppe_precio_unitario": precio, "dppe_subtotal": dinero(precio * cantidad)}, "dppe_id")
    return {"id": nuevo}


@ruta("POST", "/api/pedidos/{id}/estado", modulo="pedidos")
def cambiar_estado(ctx, id):
    nuevo = ctx.datos.get("estado")
    permitidos = [ESTADOS[k] for k in ("PED_PENDIENTE", "PED_PREPARACION", "PED_LISTO", "PED_CANCELADO")]
    if nuevo not in permitidos:
        raise ErrorApp("Estado no válido. Para entregar un pedido, cóbralo.")
    p = db.uno(ctx.conn, "SELECT ppen_estado FROM pedido_pendiente WHERE ppen_id=%s FOR UPDATE", (id,))
    if not p or p["ppen_estado"] in (ESTADOS["PED_ENTREGADO"], ESTADOS["PED_CANCELADO"]):
        raise ErrorApp("Ese pedido ya está cerrado.")
    db.actualizar(ctx.conn, "pedido_pendiente", {"ppen_estado": nuevo}, "ppen_id", id)
    return {}
