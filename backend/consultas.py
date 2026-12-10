"""Ayudas para las listas con filtros que se apoyan en los índices de la base de datos."""
from . import permisos
from .validacion import ErrorApp, entero, fecha

LIMITE = 100  # filas por página; se pide LIMITE + 1 para saber si hay más


def plan_si_se_pide(ctx, sql, params):
    """Con ?explain=1 (solo administrador) devuelve el plan de ejecución real de la consulta.

    EXPLAIN (ANALYZE, BUFFERS) ejecuta la consulta y muestra qué índice usó PostgreSQL, cuántas
    filas leyó y cuánto tardó. Es una consulta de lectura: no cambia nada.
    """
    if not ctx.consulta.get("explain"):
        return None
    if not permisos.es_admin(ctx.usuario):
        raise ErrorApp("Solo un administrador puede ver el plan de ejecución.", 403)
    filas = ctx.conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params).fetchall()
    return {"plan": [list(f.values())[0] for f in filas]}


def pagina(ctx):
    try:
        return max(0, int(ctx.consulta.get("pagina") or 0)) * LIMITE
    except ValueError:
        raise ErrorApp("Página no válida.")


def rango_fechas(ctx, columna, donde, params, indices=None, indice=None):
    """Agrega «columna >= desde» y «columna < hasta + 1 día» (rango que PostgreSQL resuelve con índice)."""
    from datetime import timedelta
    desde = fecha(ctx.consulta.get("desde"), "Desde")
    hasta = fecha(ctx.consulta.get("hasta"), "Hasta")
    if desde and hasta and desde > hasta:
        raise ErrorApp("La fecha inicial es posterior a la final.")
    if desde:
        donde.append(f"{columna} >= %s"); params.append(desde)
    if hasta:
        donde.append(f"{columna} < %s"); params.append(hasta + timedelta(days=1))
    if (desde or hasta) and indices is not None and indice:
        indices.append(indice)


def igual(ctx, campo, columna, etiqueta, donde, params, indices=None, indice=None):
    """Agrega «columna = valor» si el filtro viene en la petición."""
    valor = ctx.consulta.get(campo)
    if valor:
        donde.append(f"{columna} = %s"); params.append(entero(valor, etiqueta))
        if indices is not None and indice:
            indices.append(indice)
