"""Textos claros para las restricciones de integridad de la base de datos.

PostgreSQL rechaza el dato con el nombre de la restricción (ck_dven_cantidad, uq_dven_vent_prod...).
Aquí se traduce a una frase que entienda el usuario y se deja el nombre de la restricción entre
paréntesis, para que se vea qué parte del diseño de la base protegió el dato.
"""
import re

CHECK = {
    "ck_caja_cierre": "Una caja abierta no puede tener fecha de cierre y una cerrada sí.",
    "ck_caja_fechas": "La fecha de cierre no puede ser anterior a la de apertura.",
    "ck_caja_montos": "Los montos de la caja no pueden ser negativos.",
    "ck_comp_total": "El total de la compra no puede ser negativo.",
    "ck_dcom_cantidad": "La cantidad comprada debe ser mayor que cero.",
    "ck_dcom_costo": "El costo de compra no puede ser negativo.",
    "ck_dppe_cantidad": "La cantidad del pedido debe ser mayor que cero.",
    "ck_dppe_precio": "El precio del pedido no puede ser negativo.",
    "ck_dven_cantidad": "La cantidad vendida debe ser mayor que cero.",
    "ck_dven_precio": "El precio de venta no puede ser negativo.",
    "ck_insu_costo": "El costo del insumo no puede ser negativo.",
    "ck_insu_stock": "El stock y el stock mínimo no pueden ser negativos.",
    "ck_minv_cantidad": "La cantidad del movimiento debe ser mayor que cero.",
    "ck_minv_origen": "Un movimiento no puede venir de una compra y de una venta a la vez.",
    "ck_pago_monto": "El monto del pago debe ser mayor que cero.",
    "ck_ppen_fechas": "La entrega estimada no puede ser anterior a la fecha del pedido.",
    "ck_ppen_total": "El total del pedido no puede ser negativo.",
    "ck_prod_precio": "El precio no puede ser negativo.",
    "ck_pins_cantidad": "La cantidad de la receta debe ser mayor que cero.",
    "ck_vent_total": "El total de la venta no puede ser negativo.",
}

UNIQUE = {
    "categoria_producto_cate_nombre_key": "Ya existe una categoría con ese nombre.",
    "insumo_insu_nombre_key": "Ya existe un insumo con ese nombre.",
    "metodo_pago_meto_nombre_key": "Ya existe un método de pago con ese nombre.",
    "producto_prod_nombre_key": "Ya existe un producto con ese nombre.",
    "rol_role_nombre_key": "Ya existe un rol con ese nombre.",
    "usuario_usua_email_key": "Ya existe un usuario con ese correo.",
    "usuario_usua_username_key": "Ya existe un usuario con ese nombre de usuario.",
    "uq_dcom_comp_insu": "Un insumo solo puede aparecer una vez por compra.",
    "uq_dppe_ped_prod": "Un producto solo puede aparecer una vez por pedido.",
    "uq_dven_vent_prod": "Un producto solo puede aparecer una vez por venta.",
    "uq_pins_prod_insu": "Un insumo solo puede aparecer una vez en la receta.",
    "uq_caja_abierta_por_usuario": "Ya tienes una caja abierta.",
}

TABLAS = {
    "venta": "ventas", "detalle_venta": "detalles de venta", "pago": "pagos", "cliente": "clientes",
    "compra": "compras", "detalle_compra": "detalles de compra", "proveedor": "proveedores",
    "producto": "productos", "producto_insumo": "recetas", "insumo": "insumos",
    "movimiento_inventario": "movimientos de inventario", "pedido_pendiente": "pedidos",
    "detalle_pedido_pendiente": "detalles de pedido", "caja": "cajas", "usuario": "usuarios",
    "rol": "usuarios", "categoria_producto": "productos", "metodo_pago": "pagos",
}


def _tabla_del_detalle(detalle):
    m = re.search(r'["«](\w+)["»]', detalle or "")
    return m.group(1) if m else None


def texto_check(e):
    nombre = e.diag.constraint_name or ""
    if nombre in CHECK:
        frase = CHECK[nombre]
    elif nombre.endswith("_estado"):
        frase = "El estado indicado no es válido."
    else:
        frase = f"Un dato no cumple una regla de la tabla {e.diag.table_name}."
    return f"{frase} (restricción CHECK «{nombre}»)"


def texto_unico(e):
    nombre = e.diag.constraint_name or ""
    return f"{UNIQUE.get(nombre, 'Ya existe un registro con ese dato único.')} (restricción UNIQUE «{nombre}»)"


def texto_llave_foranea(e):
    nombre = e.diag.constraint_name or ""
    otra = _tabla_del_detalle(e.diag.message_detail)
    if "delete" in (e.diag.message_primary or "").lower():
        quienes = TABLAS.get(otra, f"registros de «{otra}»")
        return (f"No se puede eliminar: hay {quienes} que dependen de este registro. "
                f"Si tiene estado, márcalo como inactivo. (llave foránea «{nombre}»)")
    return f"El registro relacionado ya no existe (tabla «{otra}»). (llave foránea «{nombre}»)"
