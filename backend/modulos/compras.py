"""Compras a proveedores. Al recibirlas entra el stock y se promedia el costo."""
from decimal import Decimal
from datetime import date

from .. import db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, dinero, entero, fecha, lineas, numero
from .inventario import mover


@ruta("GET", "/api/compras", modulo="compras")
def listar(ctx):
    compras = db.todos(ctx.conn, """
        SELECT c.*, p.prov_nombre, u.usua_username FROM compra c
        LEFT JOIN proveedor p ON p.prov_id = c.comp_prov_id
        LEFT JOIN usuario u ON u.usua_id = c.comp_usua_id
        ORDER BY c.comp_id DESC LIMIT 200""")
    detalles = db.todos(ctx.conn, """
        SELECT d.*, i.insu_nombre, i.insu_unidad_medida FROM detalle_compra d
        JOIN insumo i ON i.insu_id = d.dcom_insu_id
        WHERE d.dcom_comp_id = ANY(%s) ORDER BY d.dcom_id""",
        ([c["comp_id"] for c in compras],))
    for c in compras:
        c["detalles"] = [d for d in detalles if d["dcom_comp_id"] == c["comp_id"]]
    return compras


def _recibir(conn, comp_id, usua_id):
    for d in db.todos(conn, """SELECT * FROM detalle_compra WHERE dcom_comp_id = %s
                               ORDER BY dcom_insu_id, dcom_id""", (comp_id,)):
        i = db.uno(conn, """SELECT insu_stock_actual AS s, insu_costo_unitario AS c
                            FROM insumo WHERE insu_id = %s FOR UPDATE""", (d["dcom_insu_id"],))
        total = i["s"] + d["dcom_cantidad"]
        costo = dinero((i["s"] * i["c"] + d["dcom_cantidad"] * d["dcom_costo_unitario"]) / total)
        mover(conn, d["dcom_insu_id"], usua_id, ESTADOS["MOV_ENTRADA"], d["dcom_cantidad"],
              f"Compra #{comp_id}", dcom_id=d["dcom_id"])
        db.actualizar(conn, "insumo", {"insu_costo_unitario": costo}, "insu_id", d["dcom_insu_id"])
    db.actualizar(conn, "compra", {"comp_estado": ESTADOS["COMPRA_RECIBIDA"]}, "comp_id", comp_id)


@ruta("POST", "/api/compras", modulo="compras")
def crear(ctx):
    d = ctx.datos
    items = []
    for x in lineas(d):
        items.append((entero(x.get("insu_id"), "Insumo"),
                      numero(x.get("cantidad"), "Cantidad", 3, positivo=True),
                      numero(x.get("costo"), "Costo unitario")))
    comp_id = db.insertar(ctx.conn, "compra", {
        "comp_prov_id": entero(d.get("prov_id"), "Proveedor"),
        "comp_usua_id": ctx.usuario["id"],
        "comp_fecha_compra": fecha(d.get("fecha"), "Fecha", date.today()),
        "comp_total_compra": dinero(sum((dinero(c * q) for _, q, c in items), Decimal(0))),
        "comp_estado": ESTADOS["COMPRA_PENDIENTE"]}, "comp_id")
    for insu, cantidad, costo in items:
        db.insertar(ctx.conn, "detalle_compra", {
            "dcom_comp_id": comp_id, "dcom_insu_id": insu, "dcom_cantidad": cantidad,
            "dcom_costo_unitario": costo, "dcom_subtotal": dinero(costo * cantidad)}, "dcom_id")
    if d.get("recibida"):
        _recibir(ctx.conn, comp_id, ctx.usuario["id"])
    return {"id": comp_id}


def _compra(conn, id):
    c = db.uno(conn, "SELECT * FROM compra WHERE comp_id = %s FOR UPDATE", (id,))
    if not c:
        raise ErrorApp("La compra no existe.", 404)
    return c


@ruta("POST", "/api/compras/{id}/recibir", modulo="compras")
def recibir(ctx, id):
    if _compra(ctx.conn, id)["comp_estado"] != ESTADOS["COMPRA_PENDIENTE"]:
        raise ErrorApp("Solo se pueden recibir compras pendientes.")
    _recibir(ctx.conn, id, ctx.usuario["id"])
    return {}


@ruta("POST", "/api/compras/{id}/anular", modulo="compras")
def anular(ctx, id):
    estado = _compra(ctx.conn, id)["comp_estado"]
    if estado == ESTADOS["COMPRA_ANULADA"]:
        raise ErrorApp("La compra ya está anulada.")
    if estado == ESTADOS["COMPRA_RECIBIDA"]:
        # Saca el stock que había entrado (el costo promedio no se recalcula).
        for d in db.todos(ctx.conn, """SELECT * FROM detalle_compra WHERE dcom_comp_id = %s
                                       ORDER BY dcom_insu_id""", (id,)):
            mover(ctx.conn, d["dcom_insu_id"], ctx.usuario["id"], ESTADOS["MOV_SALIDA"],
                  d["dcom_cantidad"], f"Anulación compra #{id}", dcom_id=d["dcom_id"])
    db.actualizar(ctx.conn, "compra", {"comp_estado": ESTADOS["COMPRA_ANULADA"]}, "comp_id", id)
    return {}
