"""Compras a proveedores.

Al insertar cada línea (detalle_compra) el trigger tg_dcom_entrada_insumo registra la «Entrada»
de inventario, actualiza el último costo del insumo y suma el subtotal al total de la compra;
tg_minv_actualiza_stock sube el stock. Por eso una compra nace «Completada».
"""
from datetime import date

from .. import consultas, db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, fecha, lineas, numero
from .inventario import mover


@ruta("GET", "/api/compras", modulo="compras")
def listar(ctx):
    """Compras con filtros: proveedor → ix_comp_prov; la fecha y el estado filtran sobre ese resultado."""
    donde, params, indices = [], [], []
    consultas.igual(ctx, "prov_id", "c.comp_prov_id", "Proveedor", donde, params, indices, "ix_comp_prov")
    consultas.rango_fechas(ctx, "c.comp_fecha_compra", donde, params)
    if ctx.consulta.get("estado") in (ESTADOS["COMPRA_COMPLETADA"], ESTADOS["COMPRA_ANULADA"]):
        donde.append("c.comp_estado = %s"); params.append(ctx.consulta["estado"])
    sql = ("""SELECT c.*, p.prov_nombre, u.usua_username FROM compra c
              LEFT JOIN proveedor p ON p.prov_id = c.comp_prov_id
              LEFT JOIN usuario u ON u.usua_id = c.comp_usua_id"""
           + (" WHERE " + " AND ".join(donde) if donde else "")
           + " ORDER BY c.comp_id DESC LIMIT %s OFFSET %s")
    params += [consultas.LIMITE + 1, consultas.pagina(ctx)]
    plan = consultas.plan_si_se_pide(ctx, sql, params)
    if plan:
        return plan
    compras = db.todos(ctx.conn, sql, params)
    hay_mas = len(compras) > consultas.LIMITE
    compras = compras[:consultas.LIMITE]
    detalles = db.todos(ctx.conn, """
        SELECT d.*, i.insu_nombre, i.insu_unidad_medida FROM detalle_compra d
        JOIN insumo i ON i.insu_id = d.dcom_insu_id
        WHERE d.dcom_comp_id = ANY(%s) ORDER BY d.dcom_id""",
        ([c["comp_id"] for c in compras],))
    for c in compras:
        c["detalles"] = [d for d in detalles if d["dcom_comp_id"] == c["comp_id"]]
<<<<<<< HEAD
    return {"filas": compras, "hay_mas": hay_mas, "indices": indices}
=======
    return compras
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8


@ruta("POST", "/api/compras", modulo="compras")
def crear(ctx):
    d = ctx.datos
    items, vistos = [], set()
    for x in lineas(d):
        insu = entero(x.get("insu_id"), "Insumo")
        if insu in vistos:  # uq_dcom_comp_insu
            raise ErrorApp("Un insumo solo puede aparecer una vez por compra.")
        vistos.add(insu)
        items.append((insu, numero(x.get("cantidad"), "Cantidad", 3, positivo=True),
                      numero(x.get("costo"), "Costo unitario")))
    # El total empieza en 0: lo suma el trigger línea por línea.
    comp_id = db.insertar(ctx.conn, "compra", {
        "comp_prov_id": entero(d.get("prov_id"), "Proveedor"),
        "comp_usua_id": ctx.usuario["id"],
        "comp_fecha_compra": fecha(d.get("fecha"), "Fecha", date.today()),
        "comp_total_compra": 0,
        "comp_estado": ESTADOS["COMPRA_COMPLETADA"]}, "comp_id")
    for insu, cantidad, costo in sorted(items):
        db.insertar(ctx.conn, "detalle_compra", {
            "dcom_comp_id": comp_id, "dcom_insu_id": insu, "dcom_cantidad": cantidad,
            "dcom_costo_unitario": costo}, "dcom_id")
    return {"id": comp_id}


@ruta("POST", "/api/compras/{id}/anular", modulo="compras")
def anular(ctx, id):
    c = db.uno(ctx.conn, "SELECT * FROM compra WHERE comp_id = %s FOR UPDATE", (id,))
    if not c:
        raise ErrorApp("La compra no existe.", 404)
    if c["comp_estado"] == ESTADOS["COMPRA_ANULADA"]:
        raise ErrorApp("La compra ya está anulada.")
    # Saca el stock que había entrado. Si parte ya se usó en ventas, el trigger lo impide
    # y la anulación completa se deshace.
    for d in db.todos(ctx.conn, """SELECT * FROM detalle_compra WHERE dcom_comp_id = %s
                                   ORDER BY dcom_insu_id""", (id,)):
        mover(ctx.conn, d["dcom_insu_id"], ctx.usuario["id"], ESTADOS["MOV_SALIDA"],
              d["dcom_cantidad"], f"Anulación compra #{id}", dcom_id=d["dcom_id"])
    db.actualizar(ctx.conn, "compra", {"comp_estado": ESTADOS["COMPRA_ANULADA"]}, "comp_id", id)
    return {}
