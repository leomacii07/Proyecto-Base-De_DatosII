"""Valores que se guardan en las columnas de estado y tipo.

Si tu base de datos usa otros textos (por ejemplo restricciones CHECK con
'Activo' en vez de 'ACTIVO'), cambia SOLO el texto de la derecha.
La interfaz recibe estos valores desde aquí.
"""
ESTADOS = {
    "ACTIVO": "ACTIVO",
    "INACTIVO": "INACTIVO",
    "CAJA_ABIERTA": "ABIERTA",
    "CAJA_CERRADA": "CERRADA",
    "PED_PENDIENTE": "PENDIENTE",
    "PED_PREPARACION": "EN_PREPARACION",
    "PED_LISTO": "LISTO",
    "PED_ENTREGADO": "ENTREGADO",
    "PED_CANCELADO": "CANCELADO",
    "VENTA_COMPLETADA": "COMPLETADA",
    "VENTA_ANULADA": "ANULADA",
    "COMPRA_PENDIENTE": "PENDIENTE",
    "COMPRA_RECIBIDA": "RECIBIDA",
    "COMPRA_ANULADA": "ANULADA",
    "MOV_ENTRADA": "ENTRADA",
    "MOV_SALIDA": "SALIDA",
}

# Nombre del método de pago que cuenta como dinero físico en el arqueo de caja.
METODO_EFECTIVO = "efectivo"


# --- Adaptación automática a las restricciones CHECK de tu base de datos -------------------
import logging
import re
import unicodedata

DEFECTO = dict(ESTADOS)
# columna -> claves de ESTADOS que se guardan en ella
COLUMNAS = {
    "usua_estado": ("ACTIVO", "INACTIVO"), "caja_estado": ("CAJA_ABIERTA", "CAJA_CERRADA"),
    "ppen_estado": ("PED_PENDIENTE", "PED_PREPARACION", "PED_LISTO", "PED_ENTREGADO", "PED_CANCELADO"),
    "vent_estado": ("VENTA_COMPLETADA", "VENTA_ANULADA"),
    "comp_estado": ("COMPRA_PENDIENTE", "COMPRA_RECIBIDA", "COMPRA_ANULADA"),
    "minv_tipo_movimiento": ("MOV_ENTRADA", "MOV_SALIDA"),
    # Solo se verifican (usan los mismos textos ACTIVO/INACTIVO que usua_estado):
    "prov_estado": ("ACTIVO", "INACTIVO"), "prod_estado": ("ACTIVO", "INACTIVO"),
    "insu_estado": ("ACTIVO", "INACTIVO"),
}


def _n(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def adaptar(conn):
    """Lee los CHECK de la base y ajusta ESTADOS para que coincidan (Activo, A, EN PROCESO…)."""
    filas = conn.execute("""SELECT conrelid::regclass::text AS t, pg_get_constraintdef(oid) AS d
                            FROM pg_constraint WHERE contype = 'c'
                            AND connamespace = current_schema()::regnamespace""").fetchall()
    for f in filas:
        for col, claves in COLUMNAS.items():
            if col not in f["d"]:
                continue
            permitidos = re.findall(r"'([^']*)'", f["d"])
            for k in claves:
                base = _n(DEFECTO[k])
                if col not in ("prov_estado", "prod_estado", "insu_estado"):
                    exactos = [p for p in permitidos if _n(p) == base]
                    parecidos = [p for p in permitidos if _n(p) and (base.startswith(_n(p)) or _n(p).startswith(base))]
                    elegido = exactos or (parecidos if len(parecidos) == 1 else [])
                    if elegido:
                        ESTADOS[k] = elegido[0]
                if ESTADOS[k] not in permitidos:
                    logging.warning("%s.%s solo acepta %s y la app usa %r para %s. "
                                    "Ajusta ese texto en backend/estados.py.",
                                    f["t"], col, permitidos, ESTADOS[k], k)
