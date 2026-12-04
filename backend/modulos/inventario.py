"""Insumos y movimientos. El stock SOLO cambia a través de mover()."""
from datetime import datetime
from decimal import Decimal

from .. import db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, numero, texto


def mover(conn, insu_id, usua_id, tipo, cantidad, motivo, dcom_id=None, dven_id=None):
    """Actualiza el stock y deja el registro en movimiento_inventario."""
    signo = 1 if tipo == ESTADOS["MOV_ENTRADA"] else -1
    insumo = db.uno(conn, """SELECT insu_nombre, insu_stock_actual, insu_unidad_medida
                             FROM insumo WHERE insu_id = %s FOR UPDATE""", (insu_id,))
    if not insumo:
        raise ErrorApp("El insumo no existe.", 404)
    nuevo = insumo["insu_stock_actual"] + signo * cantidad
    if nuevo < 0:
        raise ErrorApp(
            f"Stock insuficiente de «{insumo['insu_nombre']}»: hay "
            f"{insumo['insu_stock_actual']} {insumo['insu_unidad_medida']} y se necesitan {cantidad}.")
    db.actualizar(conn, "insumo", {"insu_stock_actual": nuevo}, "insu_id", insu_id)
    db.insertar(conn, "movimiento_inventario", {
        "minv_insu_id": insu_id, "minv_usua_id": usua_id, "minv_tipo_movimiento": tipo,
        "minv_cantidad": cantidad, "minv_motivo": motivo[:255],
        "minv_fecha_movimiento": datetime.now(),
        "minv_dcom_id": dcom_id, "minv_dven_id": dven_id}, "minv_id")


@ruta("GET", "/api/insumos", modulo=("inventario", "productos", "compras"))
def listar(ctx):
    return db.todos(ctx.conn, "SELECT * FROM insumo ORDER BY insu_nombre")


def _datos(d):
    estado = d.get("insu_estado") or ESTADOS["ACTIVO"]
    if estado not in (ESTADOS["ACTIVO"], ESTADOS["INACTIVO"]):
        raise ErrorApp("Estado no válido.")
    return {
        "insu_nombre": texto(d, "insu_nombre", "Nombre", 100, True),
        "insu_unidad_medida": texto(d, "insu_unidad_medida", "Unidad de medida", 20, True),
        "insu_stock_minimo": numero(d.get("insu_stock_minimo") or 0, "Stock mínimo", 3),
        "insu_costo_unitario": numero(d.get("insu_costo_unitario") or 0, "Costo unitario"),
        "insu_estado": estado,
    }


@ruta("POST", "/api/insumos", modulo="inventario")
def crear(ctx):
    datos = _datos(ctx.datos)
    inicial = numero(ctx.datos.get("stock_inicial") or 0, "Stock inicial", 3)
    datos["insu_stock_actual"] = Decimal(0)
    nuevo = db.insertar(ctx.conn, "insumo", datos, "insu_id")
    if inicial > 0:
        mover(ctx.conn, nuevo, ctx.usuario["id"], ESTADOS["MOV_ENTRADA"], inicial,
              "Inventario inicial")
    return {"id": nuevo}


@ruta("PUT", "/api/insumos/{id}", modulo="inventario")
def editar(ctx, id):
    if not db.actualizar(ctx.conn, "insumo", _datos(ctx.datos), "insu_id", id):
        raise ErrorApp("El insumo no existe.", 404)
    return {}


@ruta("DELETE", "/api/insumos/{id}", modulo="inventario")
def borrar(ctx, id):
    ctx.conn.execute("DELETE FROM insumo WHERE insu_id = %s", (id,))
    return {}


@ruta("GET", "/api/movimientos", modulo="inventario")
def movimientos(ctx):
    return db.todos(ctx.conn, """
        SELECT m.*, i.insu_nombre, i.insu_unidad_medida, u.usua_username
        FROM movimiento_inventario m
        JOIN insumo i ON i.insu_id = m.minv_insu_id
        LEFT JOIN usuario u ON u.usua_id = m.minv_usua_id
        ORDER BY m.minv_id DESC LIMIT 500""")


@ruta("POST", "/api/movimientos", modulo="inventario")
def ajustar(ctx):
    d = ctx.datos
    if d.get("tipo") not in (ESTADOS["MOV_ENTRADA"], ESTADOS["MOV_SALIDA"]):
        raise ErrorApp("Tipo de movimiento no válido.")
    mover(ctx.conn, entero(d.get("insu_id"), "Insumo"), ctx.usuario["id"], d["tipo"],
          numero(d.get("cantidad"), "Cantidad", 3, positivo=True),
          texto(d, "motivo", "Motivo", 255, True))
    return {}
