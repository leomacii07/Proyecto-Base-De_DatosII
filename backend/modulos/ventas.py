"""Ventas. La base de datos hace el trabajo pesado:

* tg_dven_salida_insumos (al insertar un detalle) registra las salidas de inventario según la
  receta y suma el subtotal al total de la venta.
* tg_minv_actualiza_stock descuenta el stock y rechaza la venta si no alcanza.
* sp_registrar_pago valida cada pago con las funciones fn_valor_total_venta_productos y
  fn_total_pagos_venta.
* sp_anular_venta devuelve los insumos al inventario.
* Las tablas aud_* guardan quién hizo cada cambio.
Todo ocurre en UNA transacción: si algo falla, no se guarda nada (ROLLBACK).
"""
from datetime import datetime
from decimal import Decimal

from .. import db
from ..estados import ESTADOS
from ..rutas import ruta
from .. import consultas
from ..validacion import ErrorApp, dinero, entero, lineas, numero, texto
from .caja import caja_abierta

NOMBRE_MOSTRADOR = "Mostrador (sin cliente)"


def cliente_mostrador(conn):
    """venta y pedido_pendiente exigen cliente: las ventas de mostrador usan uno genérico."""
    c = db.uno(conn, "SELECT clie_id FROM cliente WHERE clie_nombre = %s ORDER BY clie_id LIMIT 1",
               (NOMBRE_MOSTRADOR,))
    return c["clie_id"] if c else db.insertar(
        conn, "cliente", {"clie_nombre": NOMBRE_MOSTRADOR, "clie_fecha_registro": datetime.now()}, "clie_id")


def productos_con_precio(conn, items):
    """Convierte [{prod_id, cantidad}] en líneas usando el precio de la base de datos."""
    acumulado = {}
    for it in items:
        prod_id = entero(it.get("prod_id"), "Producto")
        cantidad = entero(it.get("cantidad"), "Cantidad")
        acumulado[prod_id] = acumulado.get(prod_id, 0) + cantidad  # uq_dven_vent_prod: una línea por producto
    salida = []
    for prod_id, cantidad in acumulado.items():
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
    clie_id = clie_id or cliente_mostrador(conn)

    total = dinero(sum((precio * cant for _, cant, precio in items), Decimal(0)))
    pagos = [(entero(p.get("meto_id"), "Método de pago"),
              numero(p.get("monto"), "Monto del pago", positivo=True),
              texto(p, "referencia", "Referencia", 100)) for p in lineas(d, "pagos")]
    if sum(m for _, m, _ in pagos) != total:
        raise ErrorApp(f"Los pagos deben sumar exactamente el total (${total:,.0f}).")

    # La venta nace con total 0: lo va sumando el trigger de detalle_venta.
    vent_id = db.insertar(conn, "venta", {
        "vent_clie_id": clie_id, "vent_usua_id": usua, "vent_caja_id": caja["caja_id"],
        "vent_ppen_id": ppen_id, "vent_fecha_venta": datetime.now(), "vent_total_venta": 0,
        "vent_estado": ESTADOS["VENTA_COMPLETADA"]}, "vent_id")

    # Bloquea los insumos en orden fijo para evitar interbloqueos entre cajas.
    conn.execute("""SELECT insu_id FROM insumo WHERE insu_id IN (
                      SELECT pins_insu_id FROM producto_insumo WHERE pins_prod_id = ANY(%s))
                    ORDER BY insu_id FOR UPDATE""", ([p for p, _, _ in items],))

    for prod_id, cantidad, precio in items:
        # dven_subtotal es una columna generada: no se envía. Este INSERT dispara los triggers
        # que descuentan los insumos; si falta stock, la base lanza un error y todo se deshace.
        db.insertar(conn, "detalle_venta", {
            "dven_vent_id": vent_id, "dven_prod_id": prod_id, "dven_cantidad": cantidad,
            "dven_precio_unitario": precio}, "dven_id")

    en_base = db.uno(conn, "SELECT vent_total_venta AS t FROM venta WHERE vent_id = %s", (vent_id,))["t"]
    if en_base != total:
        raise ErrorApp("El total calculado por la base de datos no coincide con el de la pantalla.")

    for meto_id, monto, referencia in pagos:
        conn.execute("CALL sp_registrar_pago(%s, %s, %s, %s)", (vent_id, meto_id, monto, referencia))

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
    """Historial con filtros. Cada filtro cae en una columna que tiene índice en la base de datos:

    fecha → ix_vent_fecha · cliente → ix_vent_clie · cajero → ix_vent_usua · caja → ix_vent_caja ·
    número → vent_id (llave primaria).
    """
    donde, params, indices = [], [], []
    consultas.rango_fechas(ctx, "v.vent_fecha_venta", donde, params, indices, "ix_vent_fecha")
    consultas.igual(ctx, "clie_id", "v.vent_clie_id", "Cliente", donde, params, indices, "ix_vent_clie")
    consultas.igual(ctx, "usua_id", "v.vent_usua_id", "Cajero", donde, params, indices, "ix_vent_usua")
    consultas.igual(ctx, "caja_id", "v.vent_caja_id", "Caja", donde, params, indices, "ix_vent_caja")
    consultas.igual(ctx, "numero", "v.vent_id", "Número", donde, params, indices, "venta_pkey")
    if ctx.consulta.get("estado") in (ESTADOS["VENTA_COMPLETADA"], ESTADOS["VENTA_ANULADA"]):
        donde.append("v.vent_estado = %s"); params.append(ctx.consulta["estado"])
    sql = (SELECT_VENTA + (" WHERE " + " AND ".join(donde) if donde else "")
           + " ORDER BY v.vent_id DESC LIMIT %s OFFSET %s")
    params += [consultas.LIMITE + 1, consultas.pagina(ctx)]
    plan = consultas.plan_si_se_pide(ctx, sql, params)
    if plan:
        return plan
    filas = db.todos(ctx.conn, sql, params)
    return {"filas": filas[:consultas.LIMITE], "hay_mas": len(filas) > consultas.LIMITE, "indices": indices}


@ruta("GET", "/api/ventas/{id}", modulo=("ventas", "vender", "pedidos"))
def ver(ctx, id):
    conn = ctx.conn
    v = db.uno(conn, SELECT_VENTA + " WHERE v.vent_id = %s", (id,))
    if not v:
        raise ErrorApp("La venta no existe.", 404)
    v["detalles"] = db.todos(conn, """
        SELECT d.*, p.prod_nombre FROM detalle_venta d
        JOIN producto p ON p.prod_id = d.dven_prod_id
        WHERE d.dven_vent_id = %s ORDER BY d.dven_id""", (id,))
    v["pagos"] = db.todos(conn, """
        SELECT p.*, m.meto_nombre FROM pago p JOIN metodo_pago m ON m.meto_id = p.pago_meto_id
        WHERE p.pago_vent_id = %s ORDER BY p.pago_id""", (id,))
    # Datos de control calculados con las funciones de la base de datos.
    v["control"] = db.uno(conn, """
        SELECT fn_valor_total_venta_productos(%s) AS valor_productos,
               fn_total_pagos_venta(%s) AS pagado,
               (SELECT COUNT(*) FROM aud_venta WHERE vent_id = %s)
             + (SELECT COUNT(*) FROM aud_detalle_venta WHERE dven_vent_id = %s)
             + (SELECT COUNT(*) FROM aud_pago WHERE pago_vent_id = %s) AS registros_auditoria""",
                          (id, id, id, id, id))
    v["movimientos"] = db.todos(conn, """
        SELECT m.minv_tipo_movimiento, m.minv_cantidad, i.insu_nombre, i.insu_unidad_medida
        FROM movimiento_inventario m JOIN insumo i ON i.insu_id = m.minv_insu_id
        JOIN detalle_venta d ON d.dven_id = m.minv_dven_id
        WHERE d.dven_vent_id = %s ORDER BY m.minv_id""", (id,))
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
    conn.execute("CALL sp_anular_venta(%s, %s)", (id, ctx.usuario["id"]))
    if v["vent_ppen_id"]:
        db.actualizar(conn, "pedido_pendiente", {"ppen_estado": ESTADOS["PED_CANCELADO"]},
                      "ppen_id", v["vent_ppen_id"])
    return {}
