"""Compara TU base de datos con la que espera la aplicación. No modifica nada."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import config, db  # noqa: E402

esquema = (config.RAIZ / "database" / "schema.sql").read_text(encoding="utf-8")
esperado = {}
for tabla, cuerpo in re.findall(r"CREATE TABLE (?:public\.)?(\w+) \((.*?)\n\);", esquema, re.S):
    esperado[tabla] = re.findall(r"^\s{4}(?!CONSTRAINT)([a-z0-9_]+)\s", cuerpo, re.M)

problemas = 0
with db.transaccion() as conn:
    reales = {}
    for f in db.todos(conn, """SELECT table_name, column_name FROM information_schema.columns
                               WHERE table_schema = current_schema()"""):
        reales.setdefault(f["table_name"], set()).add(f["column_name"])
    for tabla, columnas in esperado.items():
        if tabla not in reales:
            print(f"FALTA la tabla {tabla}")
            problemas += 1
            continue
        for c in columnas:
            if c not in reales[tabla]:
                print(f"FALTA la columna {tabla}.{c}")
                problemas += 1
        for c in sorted(reales[tabla] - set(columnas)):
            print(f"Columna extra (la app no la llena): {tabla}.{c}")

    print(f"\n{problemas} diferencia(s) que impiden funcionar.")

    print("\n--- Restricciones CHECK (deben aceptar los valores de backend/estados.py) ---")
    for f in db.todos(conn, """SELECT conrelid::regclass::text AS t, pg_get_constraintdef(oid) AS d
                               FROM pg_constraint WHERE contype = 'c'
                               AND connamespace = current_schema()::regnamespace ORDER BY 1"""):
        print(f"{f['t']}: {f['d']}")

    print("\n--- Triggers (la aplicación se apoya en ellos: no repite su trabajo) ---")
    triggers = db.todos(conn, """SELECT tgrelid::regclass::text AS t, tgname FROM pg_trigger
                                 WHERE NOT tgisinternal ORDER BY 1, 2""")
    for f in triggers:
        print(f"{f['t']}: {f['tgname']}")
    if not triggers:
        print("Ninguno.")

    print("\n--- Objetos adicionales de la aplicación (database/mejoras.sql) ---")
    ok = db.uno(conn, """SELECT to_regprocedure('sp_registrar_pago(integer,integer,numeric,character varying)') IS NOT NULL
                            AND to_regclass('public.ix_aud_venta_id') IS NOT NULL AS ok""")["ok"]
    print("Instalados." if ok else "Faltan: se instalan solos al abrir la aplicación (main.py).")

    if "usuario" in reales:
        n = db.uno(conn, """SELECT COUNT(*) AS n FROM usuario
                            WHERE usua_password_hash NOT LIKE 'pbkdf2_sha256$%%'""")["n"]
        if n:
            print(f"\n{n} usuario(s) tienen contraseña en otro formato y no podrán entrar "
                  "hasta que se les asigne una nueva (crear_admin.py o el módulo Usuarios).")
