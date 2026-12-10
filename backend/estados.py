"""Valores que se guardan en las columnas de estado y tipo.

Son exactamente los que aceptan las restricciones CHECK de la base «heladeria»
(ck_usua_estado, ck_caja_estado, ck_ppen_estado, ck_vent_estado, ck_comp_estado, ck_minv_tipo…).
Al arrancar, verificar() avisa si alguno ya no coincide con la base.
"""
import logging
import re

ESTADOS = {
    "ACTIVO": "Activo",
    "INACTIVO": "Inactivo",
    "CAJA_ABIERTA": "Abierta",
    "CAJA_CERRADA": "Cerrada",
    "PED_PENDIENTE": "Pendiente",
    "PED_PREPARACION": "En preparacion",
    "PED_ENTREGADO": "Entregado",
    "PED_CANCELADO": "Cancelado",
    "VENTA_COMPLETADA": "Completada",
    "VENTA_ANULADA": "Anulada",
    # En esta base una compra se registra ya recibida: el trigger de detalle_compra
    # mete el stock en cuanto se inserta cada línea.
    "COMPRA_COMPLETADA": "Completada",
    "COMPRA_ANULADA": "Anulada",
    "MOV_ENTRADA": "Entrada",
    "MOV_SALIDA": "Salida",
    "MOV_AJUSTE_MAS": "Ajuste+",
    "MOV_AJUSTE_MENOS": "Ajuste-",
    "MOV_MERMA": "Merma",
}

# Nombre del método de pago que cuenta como dinero físico en el arqueo de caja.
METODO_EFECTIVO = "efectivo"

# columna -> claves de ESTADOS que se guardan en ella
COLUMNAS = {
    "usua_estado": ("ACTIVO", "INACTIVO"), "prov_estado": ("ACTIVO", "INACTIVO"),
    "prod_estado": ("ACTIVO", "INACTIVO"), "insu_estado": ("ACTIVO", "INACTIVO"),
    "caja_estado": ("CAJA_ABIERTA", "CAJA_CERRADA"),
    "ppen_estado": ("PED_PENDIENTE", "PED_PREPARACION", "PED_ENTREGADO", "PED_CANCELADO"),
    "vent_estado": ("VENTA_COMPLETADA", "VENTA_ANULADA"),
    "comp_estado": ("COMPRA_COMPLETADA", "COMPRA_ANULADA"),
    "minv_tipo_movimiento": ("MOV_ENTRADA", "MOV_SALIDA", "MOV_AJUSTE_MAS", "MOV_AJUSTE_MENOS", "MOV_MERMA"),
}


def verificar(conn):
    """Compara ESTADOS con los CHECK de la base y avisa de cualquier diferencia."""
    filas = conn.execute("""SELECT conrelid::regclass::text AS t, pg_get_constraintdef(oid) AS d
                            FROM pg_constraint WHERE contype = 'c'
                            AND connamespace = current_schema()::regnamespace""").fetchall()
    for f in filas:
        for col, claves in COLUMNAS.items():
            if col not in f["d"]:
                continue
            permitidos = re.findall(r"'([^']*)'", f["d"])
            for k in claves:
                if ESTADOS[k] not in permitidos:
                    logging.warning("%s.%s solo acepta %s y la app usa %r para %s. "
                                    "Ajusta ese texto en backend/estados.py.",
                                    f["t"], col, permitidos, ESTADOS[k], k)


adaptar = verificar  # nombre usado por las herramientas anteriores
