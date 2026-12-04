"""Apertura, arqueo y cierre de caja. Cada usuario maneja su propia caja."""
from datetime import datetime

from .. import db, permisos
from ..estados import ESTADOS, METODO_EFECTIVO
from ..rutas import ruta
from ..validacion import ErrorApp, numero


def caja_abierta(conn, usua_id):
    return db.uno(conn, """SELECT * FROM caja WHERE caja_usua_id = %s AND caja_estado = %s
                           ORDER BY caja_id DESC LIMIT 1 FOR UPDATE""",
                  (usua_id, ESTADOS["CAJA_ABIERTA"]))


def resumen(conn, caja):
    pagos = db.todos(conn, """
        SELECT m.meto_nombre, SUM(p.pago_monto) AS total
        FROM pago p JOIN venta v ON v.vent_id = p.pago_vent_id
        JOIN metodo_pago m ON m.meto_id = p.pago_meto_id
        WHERE v.vent_caja_id = %s AND v.vent_estado = %s
        GROUP BY m.meto_nombre ORDER BY m.meto_nombre""",
        (caja["caja_id"], ESTADOS["VENTA_COMPLETADA"]))
    efectivo = sum(p["total"] for p in pagos if p["meto_nombre"].strip().lower() == METODO_EFECTIVO)
    caja["pagos"] = pagos
    caja["total_ventas"] = sum(p["total"] for p in pagos)
    caja["efectivo_esperado"] = caja["caja_monto_inicial"] + efectivo
    return caja


@ruta("GET", "/api/caja/actual", modulo=("caja", "vender", "pedidos"))
def actual(ctx):
    c = caja_abierta(ctx.conn, ctx.usuario["id"])
    return {"caja": resumen(ctx.conn, c) if c else None}


@ruta("GET", "/api/cajas", modulo="caja")
def historial(ctx):
    filtro, params = "", ()
    if not permisos.es_admin(ctx.usuario):
        filtro, params = "WHERE c.caja_usua_id = %s", (ctx.usuario["id"],)
    cajas = db.todos(ctx.conn, f"""
        SELECT c.*, u.usua_username FROM caja c
        LEFT JOIN usuario u ON u.usua_id = c.caja_usua_id
        {filtro} ORDER BY c.caja_id DESC LIMIT 100""", params)
    return [resumen(ctx.conn, c) for c in cajas]


@ruta("POST", "/api/caja/abrir", modulo="caja")
def abrir(ctx):
    monto = numero(ctx.datos.get("monto_inicial"), "Monto inicial")
    # Bloquea la fila del usuario para que dos clics no abran dos cajas.
    ctx.conn.execute("SELECT 1 FROM usuario WHERE usua_id = %s FOR UPDATE", (ctx.usuario["id"],))
    if caja_abierta(ctx.conn, ctx.usuario["id"]):
        raise ErrorApp("Ya tienes una caja abierta.")
    return {"id": db.insertar(ctx.conn, "caja", {
        "caja_usua_id": ctx.usuario["id"], "caja_fecha_apertura": datetime.now(),
        "caja_monto_inicial": monto, "caja_estado": ESTADOS["CAJA_ABIERTA"]}, "caja_id")}


@ruta("POST", "/api/caja/{id}/cerrar", modulo="caja")
def cerrar(ctx, id):
    contado = numero(ctx.datos.get("monto_final"), "Efectivo contado")
    c = db.uno(ctx.conn, "SELECT * FROM caja WHERE caja_id = %s FOR UPDATE", (id,))
    if not c or c["caja_estado"] != ESTADOS["CAJA_ABIERTA"]:
        raise ErrorApp("Esa caja no está abierta.")
    if c["caja_usua_id"] != ctx.usuario["id"] and not permisos.es_admin(ctx.usuario):
        raise ErrorApp("Solo puedes cerrar tu propia caja.", 403)
    db.actualizar(ctx.conn, "caja", {
        "caja_fecha_cierre": datetime.now(), "caja_monto_final": contado,
        "caja_estado": ESTADOS["CAJA_CERRADA"]}, "caja_id", id)
    esperado = resumen(ctx.conn, c)["efectivo_esperado"]
    return {"esperado": esperado, "diferencia": contado - esperado}
