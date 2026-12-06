"""Módulo «Base de datos» (solo administrador).

Muestra y permite probar, desde la propia aplicación, los temas de la asignatura:
tablas y restricciones, funciones, procedimientos almacenados, control de transacciones
(COMMIT / ROLLBACK / SAVEPOINT), triggers, tablas de auditoría, índices y planes de ejecución,
y respaldo / restauración.

Todo lo que se consulta sale del catálogo de PostgreSQL (pg_catalog), así que refleja los objetos
reales de la base, no una copia escrita a mano.
"""
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .. import config, db
from ..estados import ESTADOS
from ..rutas import ruta
from ..validacion import ErrorApp, entero, numero
from .caja import caja_abierta
from .ventas import cliente_mostrador

CARPETA_RESPALDOS = config.RAIZ / "respaldos"
SCRIPT_MEJORAS = config.RAIZ / "database" / "mejoras.sql"
FIRMA_MEJORAS = "sp_registrar_pago(integer,integer,numeric,character varying)"

TIPOS_RESTRICCION = {"p": "PRIMARY KEY", "f": "FOREIGN KEY", "u": "UNIQUE", "c": "CHECK"}


# ---------------------------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------------------------
def _conectar():
    """Conexión propia (sin autocommit) para las pantallas que controlan COMMIT y ROLLBACK a mano."""
    return psycopg.connect(**config.cargar()["bd"], row_factory=dict_row, connect_timeout=5)


def _literal(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)) or hasattr(v, "quantize"):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def _mostrar(sql, params=()):
    """SQL con los valores ya puestos, para enseñarlo en pantalla."""
    partes = re.split(r"%s", " ".join(sql.split()))
    salida = partes[0]
    for p, resto in zip(params, partes[1:]):
        salida += _literal(p) + resto
    return salida


def _mensaje(e):
    return (getattr(getattr(e, "diag", None), "message_primary", None) or str(e)).strip()


def _tablas(conn, auditoria=None):
    """Nombres de tablas del esquema public (leídos del catálogo, nunca del usuario)."""
    filas = db.todos(conn, """SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                              WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY c.relname""")
    nombres = [f["relname"] for f in filas]
    if auditoria is None:
        return nombres
    return [n for n in nombres if n.startswith("aud_") == auditoria]


CLAVES_CONTEO = ("venta", "detalle_venta", "pago", "compra", "detalle_compra", "pedido_pendiente",
                 "movimiento_inventario", "producto", "caja")


def _foto(conn):
    """Contadores que cambian cuando una operación toca la base (para comparar antes/después)."""
    f = {t: db.uno(conn, f"SELECT COUNT(*) AS n FROM {t}")["n"] for t in CLAVES_CONTEO}
    f["registros_de_auditoria"] = sum(
        db.uno(conn, f"SELECT COUNT(*) AS n FROM {t}")["n"] for t in _tablas(conn, True))
    f["stock_total_insumos"] = float(db.uno(conn, "SELECT COALESCE(SUM(insu_stock_actual),0) AS s FROM insumo")["s"])
    return f


def _diferencias(antes, despues):
    return [{"concepto": k.replace("_", " "), "antes": antes[k], "despues": despues[k]}
            for k in antes if antes[k] != despues[k]]


# ---------------------------------------------------------------------------------------------
# Instalación de los objetos adicionales (database/mejoras.sql)
# ---------------------------------------------------------------------------------------------
def mejoras_instaladas(conn):
    return db.uno(conn, "SELECT to_regprocedure(%s) IS NOT NULL AS ok", (FIRMA_MEJORAS,))["ok"]


def instalar_mejoras(conn):
    conn.execute(SCRIPT_MEJORAS.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------------------------
# Resumen
# ---------------------------------------------------------------------------------------------
@ruta("GET", "/api/bd/resumen", modulo="basedatos", admin=True)
def resumen(ctx):
    conn = ctx.conn
    c = db.uno(conn, """
        SELECT version() AS version, current_database() AS base,
               pg_size_pretty(pg_database_size(current_database())) AS tamano,
          (SELECT COUNT(*) FROM pg_tables WHERE schemaname='public' AND tablename NOT LIKE 'aud\\_%%') AS tablas,
          (SELECT COUNT(*) FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'aud\\_%%') AS tablas_auditoria,
          (SELECT COUNT(*) FROM pg_views WHERE schemaname='public') AS vistas,
          (SELECT COUNT(*) FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace
            WHERE n.nspname='public' AND k.contype='p') AS claves_primarias,
          (SELECT COUNT(*) FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace
            WHERE n.nspname='public' AND k.contype='f') AS claves_foraneas,
          (SELECT COUNT(*) FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace
            WHERE n.nspname='public' AND k.contype='u') AS unicas,
          (SELECT COUNT(*) FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace
            WHERE n.nspname='public' AND k.contype='c') AS checks,
          (SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname='public' AND p.prokind='f' AND p.prorettype <> 'trigger'::regtype) AS funciones,
          (SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname='public' AND p.prokind='f' AND p.prorettype = 'trigger'::regtype) AS funciones_trigger,
          (SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname='public' AND p.prokind='p') AS procedimientos,
          (SELECT COUNT(*) FROM pg_trigger WHERE NOT tgisinternal) AS triggers,
          (SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public') AS indices""")
    c["mejoras"] = mejoras_instaladas(conn)
    c["respaldos"] = len(_listar_respaldos())
    c["herramientas_pg"] = bool(_herramienta("pg_dump"))
    return c


@ruta("POST", "/api/bd/mejoras", modulo="basedatos", admin=True)
def instalar(ctx):
    instalar_mejoras(ctx.conn)
    return {"instaladas": True}


# ---------------------------------------------------------------------------------------------
# Estructura: tablas, columnas, restricciones y vistas
# ---------------------------------------------------------------------------------------------
@ruta("GET", "/api/bd/estructura", modulo="basedatos", admin=True)
def estructura(ctx):
    conn = ctx.conn
    columnas = db.todos(conn, """
        SELECT table_name AS tabla, column_name AS nombre,
               CASE WHEN data_type = 'character varying' THEN 'varchar(' || character_maximum_length || ')'
                    WHEN data_type = 'numeric' THEN 'numeric(' || numeric_precision || ',' || numeric_scale || ')'
                    ELSE data_type END AS tipo,
               is_nullable = 'NO' AS obligatoria, column_default AS defecto,
               is_generated = 'ALWAYS' AS generada, generation_expression AS expresion,
               is_identity = 'YES' AS identidad
        FROM information_schema.columns WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position""")
    restricciones = db.todos(conn, """
        SELECT c.conrelid::regclass::text AS tabla, c.conname AS nombre, c.contype AS tipo,
               pg_get_constraintdef(c.oid) AS definicion,
               CASE WHEN c.contype = 'f' THEN c.confrelid::regclass::text END AS referencia
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE n.nspname = 'public' ORDER BY c.conrelid::regclass::text, c.contype, c.conname""")
    for r in restricciones:
        r["tipo"] = TIPOS_RESTRICCION.get(r["tipo"], r["tipo"])
    filas = {}
    for t in _tablas(conn):
        filas[t] = db.uno(conn, f"SELECT COUNT(*) AS n FROM {t}")["n"]
    tablas = []
    for t in _tablas(conn):
        tablas.append({
            "nombre": t, "auditoria": t.startswith("aud_"), "filas": filas[t],
            "columnas": [c for c in columnas if c["tabla"] == t],
            "restricciones": [r for r in restricciones if r["tabla"] == t]})
    vistas = db.todos(conn, "SELECT viewname AS nombre, definition AS definicion FROM pg_views "
                            "WHERE schemaname = 'public' ORDER BY viewname")
    return {"tablas": tablas, "vistas": vistas,
            "relaciones": [r for r in restricciones if r["tipo"] == "FOREIGN KEY"]}


@ruta("GET", "/api/bd/vista", modulo="basedatos", admin=True)
def vista(ctx):
    nombre = ctx.consulta.get("nombre")
    validas = [v["viewname"] for v in db.todos(ctx.conn, "SELECT viewname FROM pg_views WHERE schemaname='public'")]
    if nombre not in validas:
        raise ErrorApp("La vista no existe.", 404)
    filas = db.todos(ctx.conn, f"SELECT * FROM {nombre} ORDER BY 1 LIMIT 15")
    return {"columnas": list(filas[0]) if filas else [], "filas": filas}


# ---------------------------------------------------------------------------------------------
# Funciones y procedimientos
# ---------------------------------------------------------------------------------------------
def _rutinas(conn):
    return db.todos(conn, """
        SELECT p.oid::int AS oid, p.proname AS nombre, p.prokind AS tipo,
               p.prorettype = 'trigger'::regtype AS es_trigger,
               pg_get_function_identity_arguments(p.oid) AS argumentos,
               CASE WHEN p.prokind = 'f' THEN pg_get_function_result(p.oid) END AS retorna,
               pg_get_functiondef(p.oid) AS codigo,
               COALESCE(p.proargnames, ARRAY[]::text[]) AS nombres,
               ARRAY(SELECT format_type(t, NULL) FROM unnest(p.proargtypes) t) AS tipos
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.prokind IN ('f', 'p') ORDER BY p.proname""")


def _con_parametros(r):
    nombres = r["nombres"] + [""] * (len(r["tipos"]) - len(r["nombres"]))
    r["parametros"] = [{"nombre": n or f"arg{i + 1}", "tipo": t}
                       for i, (n, t) in enumerate(zip(nombres, r["tipos"]))]
    del r["nombres"], r["tipos"]
    return r


@ruta("GET", "/api/bd/rutinas", modulo="basedatos", admin=True)
def rutinas(ctx):
    salida = [_con_parametros(r) for r in _rutinas(ctx.conn)]
    for r in salida:
        r["categoria"] = ("procedimiento" if r["tipo"] == "p"
                          else "trigger" if r["es_trigger"] else "funcion")
    return salida


@ruta("GET", "/api/bd/ejemplos", modulo="basedatos", admin=True)
def ejemplos(ctx):
    """Valores reales de la base para rellenar los formularios de prueba."""
    conn, usua = ctx.conn, ctx.usuario["id"]
    caja = db.uno(conn, "SELECT caja_id FROM caja WHERE caja_usua_id = %s AND caja_estado = %s",
                  (usua, ESTADOS["CAJA_ABIERTA"]))
    prod = db.uno(conn, """SELECT p.prod_id FROM producto p JOIN v_producto_disponibilidad d USING (prod_id)
                           WHERE p.prod_estado = %s AND d.unidades_disponibles > 5
                             AND EXISTS (SELECT 1 FROM producto_insumo WHERE pins_prod_id = p.prod_id)
                           ORDER BY p.prod_id LIMIT 1""", (ESTADOS["ACTIVO"],))
    venta = db.uno(conn, "SELECT vent_id FROM venta WHERE vent_usua_id = %s AND vent_estado = %s "
                         "ORDER BY vent_id DESC LIMIT 1", (usua, ESTADOS["VENTA_COMPLETADA"]))
    return {
        "usua_id": usua, "caja_id": caja and caja["caja_id"],
        "clie_id": (db.uno(conn, "SELECT MIN(clie_id) AS c FROM cliente") or {})["c"], "prod_id": prod and prod["prod_id"],
        "insu_id": (db.uno(conn, "SELECT MIN(insu_id) AS i FROM insumo WHERE insu_estado = %s",
                           (ESTADOS["ACTIVO"],)) or {})["i"],
        "vent_id": venta and venta["vent_id"],
        "meto_id": (db.uno(conn, "SELECT meto_id FROM metodo_pago ORDER BY (lower(meto_nombre) = 'efectivo') DESC, "
                                 "meto_id LIMIT 1") or {}).get("meto_id"),
        "cate_id": (db.uno(conn, "SELECT MIN(cate_id) AS c FROM categoria_producto") or {})["c"],
    }


def _rutina(conn, nombre, tipo):
    for r in _rutinas(conn):
        if r["nombre"] == nombre and r["tipo"] == tipo and not r["es_trigger"]:
            return _con_parametros(r)
    raise ErrorApp("Esa rutina no existe o no se puede ejecutar desde aquí.", 404)


def _argumentos(r, valores):
    if not isinstance(valores, list) or len(valores) != len(r["parametros"]):
        raise ErrorApp(f"«{r['nombre']}» necesita {len(r['parametros'])} parámetro(s).")
    marcas, params = [], []
    for p, v in zip(r["parametros"], valores):
        v = "" if v is None else str(v).strip()
        if v == "":
            marcas.append(f"NULL::{p['tipo']}")
            continue
        # Sin las validaciones de la app a propósito: así se ve cómo responde la propia base de datos.
        try:
            if p["tipo"] in ("integer", "bigint", "smallint"):
                v = int(v)
            elif p["tipo"] == "numeric":
                v = Decimal(v)
        except (ValueError, ArithmeticError):
            raise ErrorApp(f"«{p['nombre']}» debe ser un número.")
        marcas.append(f"%s::{p['tipo']}")
        params.append(v)
    return marcas, params


@ruta("POST", "/api/bd/funcion", modulo="basedatos", admin=True)
def ejecutar_funcion(ctx):
    r = _rutina(ctx.conn, str(ctx.datos.get("nombre")), "f")
    marcas, params = _argumentos(r, ctx.datos.get("args", []))
    sql = f"SELECT public.{r['nombre']}({', '.join(marcas)}) AS resultado"
    t = time.perf_counter()
    try:
        valor = db.uno(ctx.conn, sql, params)["resultado"]
    except psycopg.Error as e:
        raise ErrorApp(_mensaje(e), 409)
    return {"sql": _mostrar(sql, params), "resultado": valor, "ms": round((time.perf_counter() - t) * 1000, 2)}


@ruta("POST", "/api/bd/procedimiento", modulo="basedatos", admin=True)
def ejecutar_procedimiento(ctx):
    """Ejecuta CALL y termina la transacción con COMMIT o ROLLBACK según elija el usuario."""
    r = _rutina(ctx.conn, str(ctx.datos.get("nombre")), "p")
    marcas, params = _argumentos(r, ctx.datos.get("args", []))
    final = "COMMIT" if ctx.datos.get("final") == "COMMIT" else "ROLLBACK"
    sql = f"CALL public.{r['nombre']}({', '.join(marcas)})"
    usuario = ctx.usuario["username"]
    resultado = {"sql": _mostrar(sql, params), "final": final}
    ctx.conn.commit()
    with _conectar() as conn:
        db.fijar_usuario(conn, usuario)
        antes = _foto(conn)
        try:
            conn.execute(sql, params)
            dentro = _foto(conn)
            resultado.update(ok=True, efectos=_diferencias(antes, dentro))
            conn.commit() if final == "COMMIT" else conn.rollback()
        except psycopg.Error as e:
            conn.rollback()
            resultado.update(ok=False, error=_mensaje(e), efectos=[], final="ROLLBACK (automático por el error)")
    with _conectar() as conn:
        resultado["despues"] = _diferencias(antes, _foto(conn))
    return resultado


# ---------------------------------------------------------------------------------------------
# Triggers
# ---------------------------------------------------------------------------------------------
@ruta("GET", "/api/bd/triggers", modulo="basedatos", admin=True)
def triggers(ctx):
    filas = db.todos(ctx.conn, """
        SELECT t.tgname AS nombre, c.relname AS tabla, p.proname AS funcion,
               pg_get_triggerdef(t.oid) AS definicion, pg_get_functiondef(p.oid) AS codigo,
               t.tgtype::int AS bits, t.tgenabled <> 'D' AS activo
        FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid
        WHERE NOT t.tgisinternal ORDER BY c.relname, t.tgname""")
    for f in filas:
        b = f.pop("bits")
        f["momento"] = "BEFORE" if b & 2 else "INSTEAD OF" if b & 64 else "AFTER"
        f["eventos"] = [n for bit, n in ((4, "INSERT"), (8, "DELETE"), (16, "UPDATE"), (32, "TRUNCATE")) if b & bit]
        f["por_fila"] = bool(b & 1)
        f["categoria"] = "auditoría" if f["nombre"].startswith("trg_aud_") else "negocio"
    return filas


# ---------------------------------------------------------------------------------------------
# Auditoría
# ---------------------------------------------------------------------------------------------
@ruta("GET", "/api/bd/auditoria", modulo="basedatos", admin=True)
def auditoria(ctx):
    salida = []
    for t in _tablas(ctx.conn, True):
        s = db.uno(ctx.conn, f"""
            SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE operacion = 'I') AS inserciones,
                   COUNT(*) FILTER (WHERE operacion = 'U') AS actualizaciones,
                   COUNT(*) FILTER (WHERE operacion = 'D') AS eliminaciones,
                   MAX(fecha_operacion) AS ultima FROM {t}""")
        s["tabla"] = t
        salida.append(s)
    return salida


@ruta("GET", "/api/bd/auditoria-filas", modulo="basedatos", admin=True)
def auditoria_filas(ctx):
    q = ctx.consulta
    if q.get("tabla") not in _tablas(ctx.conn, True):
        raise ErrorApp("Tabla de auditoría no válida.", 404)
    donde, params = [], []
    if q.get("operacion") in ("I", "U", "D"):
        donde.append("operacion = %s")
        params.append(q["operacion"])
    if q.get("usuario"):
        donde.append("usuario_operacion ILIKE %s")
        params.append(f"%{q['usuario']}%")
    if q.get("id"):
        # El identificador de la fila original es siempre la primera columna.
        donde.append(f"{db.uno(ctx.conn, 'SELECT column_name AS c FROM information_schema.columns WHERE table_name = %s ORDER BY ordinal_position LIMIT 1', (q['tabla'],))['c']} = %s")
        params.append(entero(q["id"], "Identificador"))
    filas = db.todos(ctx.conn, f"""SELECT * FROM {q['tabla']}
                                   {'WHERE ' + ' AND '.join(donde) if donde else ''}
                                   ORDER BY fecha_operacion DESC LIMIT 200""", params)
    cols = [c["column_name"] for c in db.todos(ctx.conn, """
        SELECT column_name FROM information_schema.columns
        WHERE table_schema='public' AND table_name = %s ORDER BY ordinal_position""", (q["tabla"],))]
    return {"columnas": cols, "filas": filas}


# ---------------------------------------------------------------------------------------------
# Índices y planes de ejecución
# ---------------------------------------------------------------------------------------------
@ruta("GET", "/api/bd/indices", modulo="basedatos", admin=True)
def indices(ctx):
    filas = db.todos(ctx.conn, """
        SELECT i.relname AS nombre, t.relname AS tabla, pg_get_indexdef(i.oid) AS definicion,
               ix.indisunique AS unico, ix.indisprimary AS primario,
               pg_relation_size(i.oid) AS bytes, pg_size_pretty(pg_relation_size(i.oid)) AS tamano,
               COALESCE(s.idx_scan, 0) AS usos
        FROM pg_index ix JOIN pg_class i ON i.oid = ix.indexrelid JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace LEFT JOIN pg_stat_user_indexes s ON s.indexrelid = i.oid
        WHERE n.nspname = 'public' ORDER BY t.relname, i.relname""")
    vistos = {}
    for f in filas:
        # Misma tabla y mismas columnas = índice repetido (sirve igual uno que dos, pero cuesta el doble).
        firma = (f["tabla"], re.sub(r"^.* USING ", "", f["definicion"]))
        f["repetido_de"] = vistos.get(firma) if not f["primario"] else None
        vistos.setdefault(firma, f["nombre"])
    return filas


def _plan(cur_filas):
    lineas = [f["QUERY PLAN"] for f in cur_filas]
    ms = next((float(m.group(1)) for linea in reversed(lineas)
               if (m := re.search(r"Execution Time: ([\d.]+) ms", linea))), None)
    return {"plan": lineas, "ms": ms, "usa_indice": any("Index" in linea for linea in lineas)}


def _consultas(conn):
    """Consultas de ejemplo con valores reales de la base."""
    dia = db.uno(conn, "SELECT (MAX(vent_fecha_venta))::date AS d FROM venta")["d"]
    vent = db.uno(conn, "SELECT vent_id FROM venta ORDER BY vent_id LIMIT 1 OFFSET 100")
    cli = db.uno(conn, "SELECT clie_email, clie_nombre FROM cliente WHERE clie_email IS NOT NULL ORDER BY clie_id LIMIT 1 OFFSET 700")
    insu = db.uno(conn, "SELECT MIN(insu_id) AS i FROM insumo")["i"]
    usua = db.uno(conn, "SELECT caja_usua_id FROM caja ORDER BY caja_id LIMIT 1")
    consultas = []
    if dia:
        consultas.append({"id": "ventas_dia", "titulo": "Ventas de un día",
                          "indice": "ix_vent_fecha / idx_venta_fecha",
                          "sql": f"SELECT * FROM venta WHERE vent_fecha_venta >= '{dia}' AND vent_fecha_venta < '{dia}'::date + 1"})
    if insu:
        consultas.append({"id": "mov_insumo", "titulo": "Movimientos de un insumo",
                          "indice": "ix_minv_insu",
                          "sql": f"SELECT * FROM movimiento_inventario WHERE minv_insu_id = {insu} ORDER BY minv_fecha_movimiento DESC"})
    if vent:
        consultas.append({"id": "pagos_venta", "titulo": "Pagos de una venta", "indice": "ix_pago_vent / idx_pago_vent_id",
                          "sql": f"SELECT * FROM pago WHERE pago_vent_id = {vent['vent_id']}"})
        consultas.append({"id": "detalle_venta", "titulo": "Detalle de una venta",
                          "indice": "uq_dven_vent_prod / idx_detalle_venta_vent_id",
                          "sql": f"SELECT * FROM detalle_venta WHERE dven_vent_id = {vent['vent_id']}"})
        consultas.append({"id": "aud_venta", "titulo": "Historial de auditoría de una venta (sin índice)",
                          "indice": "ninguno: aud_venta no tiene índice, ver «índice temporal»",
                          "sql": f"SELECT * FROM aud_venta WHERE vent_id = {vent['vent_id']} ORDER BY fecha_operacion"})
    if cli:
        email = cli["clie_email"].replace("'", "''")
        consultas.append({"id": "cliente_email", "titulo": "Cliente por correo", "indice": "idx_cliente_email",
                          "sql": f"SELECT * FROM cliente WHERE clie_email = '{email}'"})
    if usua:
        consultas.append({"id": "caja_abierta", "titulo": "Caja abierta de un usuario",
                          "indice": "uq_caja_abierta_por_usuario (índice parcial)",
                          "sql": f"SELECT * FROM caja WHERE caja_usua_id = {usua['caja_usua_id']} AND caja_estado = 'Abierta'"})
    return consultas


@ruta("GET", "/api/bd/consultas", modulo="basedatos", admin=True)
def consultas(ctx):
    return _consultas(ctx.conn)


SOLO_LECTURA = re.compile(r"^\s*(select|with)\b", re.I)


@ruta("POST", "/api/bd/explain", modulo="basedatos", admin=True)
def explain(ctx):
    """EXPLAIN ANALYZE de una consulta de ejemplo (o de un SELECT propio) con y sin índices."""
    d = ctx.datos
    sql = None
    if d.get("id"):
        sql = next((c["sql"] for c in _consultas(ctx.conn) if c["id"] == d["id"]), None)
    elif d.get("sql"):
        sql = str(d["sql"]).strip().rstrip(";").strip()
        if not SOLO_LECTURA.match(sql) or ";" in sql:
            raise ErrorApp("Solo se permite un SELECT (una sola sentencia).")
    if not sql:
        raise ErrorApp("Elige una consulta.")
    resultado = {"sql": sql}
    with _conectar() as conn:
        conn.execute("SET TRANSACTION READ ONLY")  # nada de lo que se escriba aquí puede modificar datos
        conn.execute("SET LOCAL statement_timeout = '15s'")
        try:
            resultado["con_indices"] = _plan(conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql).fetchall())
            conn.execute("SET LOCAL enable_indexscan = off")
            conn.execute("SET LOCAL enable_bitmapscan = off")
            conn.execute("SET LOCAL enable_indexonlyscan = off")
            resultado["sin_indices"] = _plan(conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql).fetchall())
        except psycopg.Error as e:
            raise ErrorApp(f"PostgreSQL rechazó la consulta: {_mensaje(e)}")
        finally:
            conn.rollback()
    return resultado


@ruta("POST", "/api/bd/indice-demo", modulo="basedatos", admin=True)
def indice_demo(ctx):
    """Crea un índice dentro de una transacción, compara los planes y termina con ROLLBACK (o COMMIT)."""
    final = "COMMIT" if ctx.datos.get("final") == "COMMIT" else "ROLLBACK"
    vent = db.uno(ctx.conn, "SELECT vent_id FROM aud_venta ORDER BY vent_id LIMIT 1 OFFSET 500")
    if not vent:
        raise ErrorApp("No hay registros de auditoría de ventas para probar.")
    consulta = f"SELECT * FROM aud_venta WHERE vent_id = {vent['vent_id']}"
    ctx.conn.commit()  # suelta los bloqueos de lectura: DROP/CREATE INDEX necesitan la tabla libre
    nombre = "idx_aud_venta_vent_id"
    pasos = []
    with _conectar() as conn:
        existe = db.uno(conn, "SELECT to_regclass(%s) IS NOT NULL AS e", (nombre,))["e"]
        if existe:
            conn.execute(f"DROP INDEX {nombre}")
            pasos.append({"sql": f"DROP INDEX {nombre}", "nota": "Se partió de cero para poder comparar."})
        antes = _plan(conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + consulta).fetchall())
        pasos.append({"sql": "EXPLAIN ANALYZE " + consulta, "nota": "Sin índice", "plan": antes})
        crear = f"CREATE INDEX {nombre} ON aud_venta (vent_id)"
        conn.execute(crear)
        conn.execute("ANALYZE aud_venta")
        pasos.append({"sql": crear, "nota": "El índice existe solo dentro de esta transacción (PostgreSQL permite DDL transaccional)."})
        despues = _plan(conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + consulta).fetchall())
        pasos.append({"sql": "EXPLAIN ANALYZE " + consulta, "nota": "Con índice", "plan": despues})
        conn.commit() if final == "COMMIT" else conn.rollback()
        pasos.append({"sql": final, "nota": "El índice se conserva." if final == "COMMIT" else "El índice desaparece: la base queda como estaba."})
    with _conectar() as conn:
        queda = db.uno(conn, "SELECT to_regclass(%s) IS NOT NULL AS e", (nombre,))["e"]
    return {"pasos": pasos, "antes": antes, "despues": despues, "final": final, "indice_existe": queda, "nombre": nombre}


# ---------------------------------------------------------------------------------------------
# Laboratorio de transacciones: COMMIT, ROLLBACK y SAVEPOINT
# ---------------------------------------------------------------------------------------------
class Bitacora:
    """Ejecuta sentencias en una conexión y va anotando cada paso para enseñarlo en pantalla."""

    def __init__(self, conn):
        self.conn, self.pasos, self.ultimo, self.verificacion = conn, [], None, None

    def nota(self, sql, nota, tipo="control"):
        self.pasos.append({"sql": sql, "nota": nota, "tipo": tipo})

    def correr(self, sql, params=(), nota="", resultado=None):
        paso = {"sql": _mostrar(sql, params), "nota": nota, "tipo": "sql"}
        self.pasos.append(paso)
        cur = self.conn.execute(sql, params)
        if resultado:
            self.ultimo = cur.fetchall()
            paso["resultado"] = resultado(self.ultimo)
        return cur


def _stock(conn, insu_id):
    f = db.uno(conn, "SELECT insu_nombre, insu_stock_actual, insu_unidad_medida FROM insumo WHERE insu_id = %s", (insu_id,))
    if not f:
        raise ErrorApp("El insumo no existe.", 404)
    return f


def _lab_ajuste(ctx, p, final):
    insu = entero(p.get("insu_id"), "Insumo")
    cantidad = numero(p.get("cantidad"), "Cantidad", 3, positivo=True)
    tipo = p.get("tipo") if p.get("tipo") in (ESTADOS["MOV_AJUSTE_MAS"], ESTADOS["MOV_AJUSTE_MENOS"], ESTADOS["MOV_MERMA"]) else ESTADOS["MOV_AJUSTE_MAS"]
    return insu, cantidad, tipo


def _escenario_ajuste(conn, b, ctx, p, final):
    insu, cantidad, tipo = _lab_ajuste(ctx, p, final)
    ins = _stock(conn, insu)
    b.verificacion = (f"Stock de «{ins['insu_nombre']}» visto desde otra conexión",
                      lambda c: f"{_stock(c, insu)['insu_stock_actual']} {ins['insu_unidad_medida']}")
    b.nota("BEGIN", "Empieza la transacción: lo que ocurra no es visible para otras conexiones hasta el COMMIT.")
    b.correr("SELECT insu_stock_actual FROM insumo WHERE insu_id = %s", (insu,),
             "Stock antes", lambda f: f"{f[0]['insu_stock_actual']} {ins['insu_unidad_medida']}")
    b.correr("""INSERT INTO movimiento_inventario (minv_insu_id, minv_usua_id, minv_tipo_movimiento, minv_cantidad, minv_motivo)
                VALUES (%s, %s, %s, %s, %s)""", (insu, ctx.usuario["id"], tipo, cantidad, "Prueba del laboratorio de transacciones"),
             "Se inserta el movimiento. Aquí se disparan tg_minv_actualiza_stock (cambia el stock) y trg_aud_* (auditoría).")
    b.correr("SELECT insu_stock_actual FROM insumo WHERE insu_id = %s", (insu,),
             "Stock dentro de la transacción: el trigger ya lo cambió", lambda f: f"{f[0]['insu_stock_actual']} {ins['insu_unidad_medida']}")


def _escenario_venta(conn, b, ctx, p, final):
    prod = entero(p.get("prod_id"), "Producto")
    cantidad = entero(p.get("cantidad"), "Cantidad")
    caja = caja_abierta(conn, ctx.usuario["id"])
    if not caja:
        raise ErrorApp("Para probar una venta necesitas tu caja abierta (menú Caja).")
    pr = db.uno(conn, "SELECT prod_nombre, prod_precio_venta FROM producto WHERE prod_id = %s", (prod,))
    if not pr:
        raise ErrorApp("El producto no existe.", 404)
    disp = db.uno(conn, "SELECT unidades_disponibles AS n FROM v_producto_disponibilidad WHERE prod_id = %s", (prod,))["n"]
    clie = cliente_mostrador(conn)
    conn.commit()  # el cliente genérico y el bloqueo de caja no forman parte de la demostración
    db.fijar_usuario(conn, ctx.usuario["username"])  # set_config(..., true) dura solo hasta el commit
    b.nota("BEGIN", f"«{pr['prod_nombre']}»: con el stock actual alcanza para {disp} unidad(es). Se intentan vender {cantidad}.")
    b.correr("""INSERT INTO venta (vent_clie_id, vent_usua_id, vent_caja_id, vent_total_venta, vent_estado)
                VALUES (%s, %s, %s, 0, 'Completada') RETURNING vent_id""", (clie, ctx.usuario["id"], caja["caja_id"]),
             "La venta nace con total 0", lambda f: f"vent_id = {f[0]['vent_id']}")
    vent_id = b.ultimo[0]["vent_id"]
    b.verificacion = (f"¿Existe la venta #{vent_id} para otras conexiones?",
                      lambda c: f"{db.uno(c, 'SELECT COUNT(*) AS n FROM venta WHERE vent_id = %s', (vent_id,))['n']} fila(s)")
    b.correr("""INSERT INTO detalle_venta (dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario)
                VALUES (%s, %s, %s, %s)""", (vent_id, prod, cantidad, pr["prod_precio_venta"]),
             "El trigger tg_dven_salida_insumos registra las salidas y tg_minv_actualiza_stock descuenta. "
             "Si no alcanza el stock, PostgreSQL lanza una excepción.")
    b.correr("SELECT vent_total_venta FROM venta WHERE vent_id = %s", (vent_id,),
             "El total lo calculó el trigger", lambda f: f"{f[0]['vent_total_venta']}")


def _escenario_savepoint(conn, b, ctx, p, final):
    insu = entero(p.get("insu_id"), "Insumo")
    cantidad = numero(p.get("cantidad"), "Cantidad", 3, positivo=True)
    ins = _stock(conn, insu)
    otro = db.uno(conn, "SELECT insu_id FROM insumo WHERE insu_id <> %s ORDER BY insu_id LIMIT 1", (insu,))
    prov = db.uno(conn, "SELECT prov_id FROM proveedor ORDER BY prov_id LIMIT 1")
    if not otro or not prov:
        raise ErrorApp("Se necesita al menos un proveedor y dos insumos para esta prueba.")
    b.nota("BEGIN", "Una compra con dos líneas: la primera es válida y la segunda tiene un error.")
    b.correr("""INSERT INTO compra (comp_prov_id, comp_usua_id, comp_total_compra, comp_estado)
                VALUES (%s, %s, 0, 'Completada') RETURNING comp_id""", (prov["prov_id"], ctx.usuario["id"]),
             "Encabezado de la compra", lambda f: f"comp_id = {f[0]['comp_id']}")
    comp = b.ultimo[0]["comp_id"]
    b.verificacion = (f"Compra #{comp} y stock de «{ins['insu_nombre']}» vistos desde otra conexión",
                      lambda c: f"{db.uno(c, 'SELECT COUNT(*) AS n FROM compra WHERE comp_id = %s', (comp,))['n']} compra(s); "
                                f"stock {_stock(c, insu)['insu_stock_actual']} {ins['insu_unidad_medida']}")
    b.correr("INSERT INTO detalle_compra (dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario) VALUES (%s, %s, %s, 1000)",
             (comp, insu, cantidad), "Línea 1 (válida): tg_dcom_entrada_insumo registra la entrada y sube el stock")
    b.nota("SAVEPOINT linea2", "Punto de guardado: permite deshacer solo lo que venga después.")
    conn.execute("SAVEPOINT linea2")
    paso = {"sql": f"INSERT INTO detalle_compra (dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario) VALUES ({comp}, {otro['insu_id']}, 0, 1000)",
            "nota": "Línea 2 (inválida): la cantidad 0 viola la restricción ck_dcom_cantidad", "tipo": "sql"}
    b.pasos.append(paso)
    try:
        conn.execute("INSERT INTO detalle_compra (dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario) VALUES (%s, %s, 0, 1000)",
                     (comp, otro["insu_id"]))
    except psycopg.Error as e:
        paso["tipo"] = "error"
        paso["resultado"] = "ERROR: " + _mensaje(e)
        conn.execute("ROLLBACK TO SAVEPOINT linea2")
        b.nota("ROLLBACK TO SAVEPOINT linea2", "Solo se deshace la línea 2. La compra y la línea 1 siguen vivas dentro de la transacción.")
    b.correr("SELECT comp_total_compra FROM compra WHERE comp_id = %s", (comp,), "El total solo incluye la línea 1",
             lambda f: f"{f[0]['comp_total_compra']}")


ESCENARIOS = {"ajuste": _escenario_ajuste, "venta": _escenario_venta, "savepoint": _escenario_savepoint}


@ruta("POST", "/api/bd/transaccion", modulo="basedatos", admin=True)
def transaccion(ctx):
    d = ctx.datos
    escenario = ESCENARIOS.get(d.get("escenario"))
    if not escenario:
        raise ErrorApp("Escenario no válido.")
    final = "COMMIT" if d.get("final") == "COMMIT" else "ROLLBACK"
    params = d.get("params") or {}
    ctx.conn.commit()  # libera los bloqueos de esta petición antes de abrir la conexión de la prueba
    resultado = {"final": final}
    with _conectar() as conn:
        db.fijar_usuario(conn, ctx.usuario["username"])
        b = Bitacora(conn)
        try:
            escenario(conn, b, ctx, params, final)
            if final == "COMMIT":
                conn.commit()
                b.nota("COMMIT", "Los cambios quedan guardados de forma permanente y visibles para todos.")
            else:
                conn.rollback()
                b.nota("ROLLBACK", "Se deshace TODO lo de la transacción, incluidos los efectos de los triggers.")
        except psycopg.Error as e:
            conn.rollback()
            if b.pasos and b.pasos[-1]["tipo"] == "sql":
                b.pasos[-1]["tipo"] = "error"
                b.pasos[-1]["resultado"] = "ERROR: " + _mensaje(e)
            b.nota("ROLLBACK (automático)", "Cuando una sentencia falla, PostgreSQL aborta la transacción completa: no queda nada a medias.")
            resultado["error"] = _mensaje(e)
        resultado["pasos"] = b.pasos
    if b.verificacion:
        etiqueta, consulta = b.verificacion
        with _conectar() as conn:
            resultado["etiqueta"], resultado["visible"] = etiqueta, consulta(conn)
    return resultado


@ruta("GET", "/api/bd/laboratorio", modulo="basedatos", admin=True)
def datos_laboratorio(ctx):
    return {
        "insumos": db.todos(ctx.conn, "SELECT insu_id, insu_nombre, insu_unidad_medida, insu_stock_actual FROM insumo "
                                      "WHERE insu_estado = %s ORDER BY insu_nombre", (ESTADOS["ACTIVO"],)),
        "productos": db.todos(ctx.conn, """SELECT p.prod_id, p.prod_nombre, d.unidades_disponibles AS disponibles
                                           FROM producto p JOIN v_producto_disponibilidad d USING (prod_id)
                                           WHERE p.prod_estado = %s AND EXISTS (SELECT 1 FROM producto_insumo WHERE pins_prod_id = p.prod_id)
                                           ORDER BY p.prod_nombre""", (ESTADOS["ACTIVO"],)),
        "caja_abierta": bool(caja_abierta(ctx.conn, ctx.usuario["id"])),
    }


# ---------------------------------------------------------------------------------------------
# Respaldo y restauración (pg_dump / pg_restore / psql)
# ---------------------------------------------------------------------------------------------
def _herramienta(nombre):
    """Busca pg_dump, pg_restore o psql: carpeta de config.ini, PATH o instalaciones de Windows/Linux/macOS."""
    exe = nombre + (".exe" if os.name == "nt" else "")
    carpeta = os.environ.get("HELADERIA_PG_BIN") or config.cargar().get("pg_bin")
    if carpeta and (Path(carpeta) / exe).is_file():
        return str(Path(carpeta) / exe)
    candidatos = []
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)")):
        if base:
            candidatos += sorted(Path(base).glob("PostgreSQL/*/bin"), reverse=True)
    candidatos += sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True)
    candidatos += sorted(Path("/Applications/Postgres.app/Contents/Versions").glob("*/bin"), reverse=True)
    candidatos += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    # Se prefiere la versión más nueva: un pg_restore viejo no lee respaldos creados con uno nuevo.
    for c in candidatos:
        if (c / exe).is_file():
            return str(c / exe)
    return shutil.which(nombre)


def _correr(nombre, args, timeout=600):
    exe = _herramienta(nombre)
    if not exe:
        raise ErrorApp(f"No encontré «{nombre}». Instala PostgreSQL o escribe la carpeta bin en config.ini "
                       "(pg_bin = C:\\Program Files\\PostgreSQL\\16\\bin).")
    bd = config.cargar()["bd"]
    entorno = {**os.environ, "PGPASSWORD": bd["password"]}
    base = ["-h", bd["host"], "-p", str(bd["port"]), "-U", bd["user"]]
    p = subprocess.run([exe, *base, *args], capture_output=True, text=True, env=entorno, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def _listar_respaldos():
    if not CARPETA_RESPALDOS.is_dir():
        return []
    salida = []
    for f in sorted(CARPETA_RESPALDOS.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if f.is_file() and f.suffix.lower() in (".backup", ".sql", ".dump"):
            e = f.stat()
            salida.append({"nombre": f.name, "bytes": e.st_size, "fecha": datetime.fromtimestamp(e.st_mtime).isoformat(timespec="seconds"),
                           "formato": "SQL" if f.suffix.lower() == ".sql" else "Personalizado"})
    return salida


@ruta("GET", "/api/bd/respaldos", modulo="basedatos", admin=True)
def respaldos(ctx):
    return {"archivos": _listar_respaldos(), "carpeta": str(CARPETA_RESPALDOS),
            "pg_dump": _herramienta("pg_dump"), "pg_restore": _herramienta("pg_restore"), "psql": _herramienta("psql")}


def _crear_respaldo(prefijo, formato):
    CARPETA_RESPALDOS.mkdir(exist_ok=True)
    base = config.cargar()["bd"]["dbname"]
    nombre = f"{prefijo}_{base}_{datetime.now():%Y%m%d_%H%M%S}.{'sql' if formato == 'sql' else 'backup'}"
    destino = CARPETA_RESPALDOS / nombre
    if formato == "sql":
        args = ["-d", base, "-F", "p", "--clean", "--if-exists", "--no-owner", "--no-privileges", "-f", str(destino)]
    else:
        args = ["-d", base, "-F", "c", "--no-owner", "--no-privileges", "-f", str(destino)]
    codigo, salida = _correr("pg_dump", args)
    if codigo != 0:
        destino.unlink(missing_ok=True)
        raise ErrorApp("pg_dump falló: " + (salida or f"código {codigo}"))
    return nombre, destino.stat().st_size


@ruta("POST", "/api/bd/respaldos/crear", modulo="basedatos", admin=True)
def crear_respaldo(ctx):
    ctx.conn.commit()
    nombre, tamano = _crear_respaldo("respaldo", "sql" if ctx.datos.get("formato") == "sql" else "custom")
    return {"nombre": nombre, "bytes": tamano}


@ruta("POST", "/api/bd/respaldos/restaurar", modulo="basedatos", admin=True)
def restaurar(ctx):
    nombre = str(ctx.datos.get("archivo") or "")
    if ctx.datos.get("confirmar") != "RESTAURAR":
        raise ErrorApp("Escribe RESTAURAR para confirmar.")
    archivo = next((a for a in _listar_respaldos() if a["nombre"] == nombre), None)
    if not archivo:
        raise ErrorApp("Ese respaldo no está en la carpeta respaldos.", 404)
    ruta_archivo = CARPETA_RESPALDOS / nombre
    ctx.conn.commit()  # libera los bloqueos de esta petición: pg_restore necesita borrar tablas
    seguridad, _ = _crear_respaldo("antes_de_restaurar", "custom")
    base = config.cargar()["bd"]["dbname"]
    if ruta_archivo.suffix.lower() == ".sql":
        codigo, salida = _correr("psql", ["-d", base, "-v", "ON_ERROR_STOP=1", "--single-transaction", "-q", "-f", str(ruta_archivo)])
    else:
        # --single-transaction: o se restaura todo o no cambia nada (COMMIT / ROLLBACK de toda la restauración).
        codigo, salida = _correr("pg_restore", ["-d", base, "--clean", "--if-exists", "--no-owner", "--no-privileges",
                                                "--single-transaction", "--exit-on-error", str(ruta_archivo)])
    if codigo != 0:
        pista = ""
        if "unsupported version" in salida:
            pista = " (el respaldo fue creado con una versión de PostgreSQL más nueva que tu pg_restore: instala la misma o una más reciente)"
        raise ErrorApp(f"La restauración falló y la base no cambió{pista}: {salida[-600:]}")
    return {"restaurado": nombre, "copia_de_seguridad": seguridad}
