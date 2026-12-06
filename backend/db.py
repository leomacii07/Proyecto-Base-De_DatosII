"""Acceso a PostgreSQL. Cada petición usa una conexión y una transacción."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from . import config


@contextmanager
def transaccion():
    # Al salir del bloque: commit si todo fue bien, rollback si hubo una excepción.
    with psycopg.connect(**config.cargar()["bd"], row_factory=dict_row,
                         connect_timeout=5) as conn:
        yield conn


def todos(conn, sql, params=()):
    return conn.execute(sql, params).fetchall()


def uno(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()


def insertar(conn, tabla, datos, pk):
    """tabla y columnas vienen siempre del código, nunca del usuario."""
    columnas = ", ".join(datos)
    marcas = ", ".join(["%s"] * len(datos))
    sql = f"INSERT INTO {tabla} ({columnas}) VALUES ({marcas}) RETURNING {pk} AS id"
    return uno(conn, sql, list(datos.values()))["id"]


def actualizar(conn, tabla, datos, pk, valor):
    sets = ", ".join(f"{c} = %s" for c in datos)
    cur = conn.execute(f"UPDATE {tabla} SET {sets} WHERE {pk} = %s",
                       [*datos.values(), valor])
    return cur.rowcount


def fijar_usuario(conn, username):
    """Anota quién actúa en esta transacción: las funciones fn_aud_* lo leen (ver database/mejoras.sql)."""
    conn.execute("SELECT set_config('app.usuario', %s, true)", (username or "",))
