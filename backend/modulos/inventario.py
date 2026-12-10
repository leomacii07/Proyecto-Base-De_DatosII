"""Insumos y movimientos. El stock lo actualiza el trigger tg_minv_actualiza_stock de la base."""
from datetime import datetime
from decimal import Decimal

from .. import consultas, db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, lineas, numero, texto
from .auditoria import huella


TIPOS_MANUALES = ("MOV_ENTRADA", "MOV_SALIDA", "MOV_AJUSTE_MAS", "MOV_AJUSTE_MENOS", "MOV_MERMA")


TIPOS_MANUALES = ("MOV_ENTRADA", "MOV_SALIDA", "MOV_AJUSTE_MAS", "MOV_AJUSTE_MENOS", "MOV_MERMA")


def mover(conn, insu_id, usua_id, tipo, cantidad, motivo, dcom_id=None, dven_id=None):
    """Registra el movimiento en movimiento_inventario.

    El stock NO se toca aquí: lo actualiza el trigger tg_minv_actualiza_stock (suma en Entrada y
    Ajuste+, resta en el resto y rechaza el movimiento si el stock no alcanza).
    """
    if not db.uno(conn, "SELECT 1 AS x FROM insumo WHERE insu_id = %s", (insu_id,)):
        raise ErrorApp("El insumo no existe.", 404)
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
    return {"id": nuevo, **huella(ctx.conn, "insumos", nuevo)}


@ruta("PUT", "/api/insumos/{id}", modulo="inventario")
def editar(ctx, id):
    if not db.actualizar(ctx.conn, "insumo", _datos(ctx.datos), "insu_id", id):
        raise ErrorApp("El insumo no existe.", 404)
    return huella(ctx.conn, "insumos", id)


@ruta("DELETE", "/api/insumos/{id}", modulo="inventario")
def borrar(ctx, id):
    ctx.conn.execute("DELETE FROM insumo WHERE insu_id = %s", (id,))
    return huella(ctx.conn, "insumos", id)


@ruta("GET", "/api/movimientos", modulo="inventario")
def movimientos(ctx):
    """Kardex con filtros. Insumo + fechas usan el índice compuesto ix_minv_insu (insumo, fecha);
    solo fechas, idx_movinv_fecha; usuario, ix_minv_usua."""
    donde, params, indices = [], [], []
    q = ctx.consulta
    consultas.igual(ctx, "insu_id", "m.minv_insu_id", "Insumo", donde, params)
    n_antes = len(donde)
    consultas.rango_fechas(ctx, "m.minv_fecha_movimiento", donde, params)
    con_fecha = len(donde) > n_antes
    if q.get("insu_id"):
        indices.append("ix_minv_insu (insumo + fecha)" if con_fecha else "ix_minv_insu")
    elif con_fecha:
        indices.append("idx_movinv_fecha")
    consultas.igual(ctx, "usua_id", "m.minv_usua_id", "Usuario", donde, params, indices, "ix_minv_usua")
    if q.get("tipo") in [ESTADOS[k] for k in TIPOS_MANUALES]:
        donde.append("m.minv_tipo_movimiento = %s"); params.append(q["tipo"])
    sql = ("""SELECT m.*, i.insu_nombre, i.insu_unidad_medida, u.usua_username
              FROM movimiento_inventario m
              JOIN insumo i ON i.insu_id = m.minv_insu_id
              LEFT JOIN usuario u ON u.usua_id = m.minv_usua_id"""
           + (" WHERE " + " AND ".join(donde) if donde else "")
           + " ORDER BY m.minv_fecha_movimiento DESC, m.minv_id DESC LIMIT %s OFFSET %s")
    params += [consultas.LIMITE + 1, consultas.pagina(ctx)]
    plan = consultas.plan_si_se_pide(ctx, sql, params)
    if plan:
        return plan
    filas = db.todos(ctx.conn, sql, params)
    return {"filas": filas[:consultas.LIMITE], "hay_mas": len(filas) > consultas.LIMITE, "indices": indices}


@ruta("POST", "/api/movimientos", modulo="inventario")
def ajustar(ctx):
    d = ctx.datos
    if d.get("tipo") not in [ESTADOS[k] for k in TIPOS_MANUALES]:
        raise ErrorApp("Tipo de movimiento no válido.")
    mover(ctx.conn, entero(d.get("insu_id"), "Insumo"), ctx.usuario["id"], d["tipo"],
          numero(d.get("cantidad"), "Cantidad", 3, positivo=True),
          texto(d, "motivo", "Motivo", 255, True))
    return {}


@ruta("POST", "/api/inventario/conteo", modulo="inventario")
def conteo_fisico(ctx):
    """Conteo físico: compara lo contado con el stock del sistema y registra un ajuste por cada diferencia.

    Es UNA transacción: o se aplican todos los ajustes o ninguno (COMMIT / ROLLBACK). Cada ajuste es
    un INSERT en movimiento_inventario; el trigger tg_minv_actualiza_stock cambia el stock y las
    tablas aud_* guardan quién lo hizo.
    """
    motivo = texto(ctx.datos, "motivo", "Motivo", 200) or "Conteo físico"
    ids = sorted({entero(x.get("insu_id"), "Insumo") for x in lineas(ctx.datos)})
    contados = {entero(x.get("insu_id"), "Insumo"): numero(x.get("contado"), "Cantidad contada", 3)
                for x in ctx.datos["lineas"]}
    # Bloquea los insumos en orden para no cruzarse con una venta que esté descontando stock.
    actuales = {r["insu_id"]: r for r in db.todos(ctx.conn, """
        SELECT insu_id, insu_nombre, insu_unidad_medida, insu_stock_actual FROM insumo
        WHERE insu_id = ANY(%s) ORDER BY insu_id FOR UPDATE""", (ids,))}
    ajustes = []
    for insu in ids:
        if insu not in actuales:
            raise ErrorApp("Uno de los insumos no existe.", 404)
        r = actuales[insu]
        dif = contados[insu] - r["insu_stock_actual"]
        if dif == 0:
            continue
        mover(ctx.conn, insu, ctx.usuario["id"],
              ESTADOS["MOV_AJUSTE_MAS"] if dif > 0 else ESTADOS["MOV_AJUSTE_MENOS"], abs(dif), motivo)
        ajustes.append({"insumo": r["insu_nombre"], "unidad": r["insu_unidad_medida"],
                        "antes": r["insu_stock_actual"], "despues": contados[insu], "diferencia": dif})
    return {"ajustes": ajustes}
