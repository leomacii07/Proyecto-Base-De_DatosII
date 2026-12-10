"""Instala database/mejoras.sql (idempotente) cuando la base todavía no lo tiene."""
from . import config, db

SCRIPT = config.RAIZ / "database" / "mejoras.sql"


def instaladas(conn):
    """sp_registrar_pago (procedimientos) e ix_aud_venta_id (índices de auditoría) deben existir."""
    return db.uno(conn, """
        SELECT to_regprocedure('sp_registrar_pago(integer,integer,numeric,character varying)') IS NOT NULL
           AND to_regclass('public.ix_aud_venta_id') IS NOT NULL AS ok""")["ok"]


def instalar(conn):
    conn.execute(SCRIPT.read_text(encoding="utf-8"))
