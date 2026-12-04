"""Compara TU base de datos con la que espera la aplicación. No modifica nada."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import config, db  # noqa: E402

esquema = (config.RAIZ / "database" / "schema.sql").read_text(encoding="utf-8")
esperado = {}
for tabla, cuerpo in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", esquema, re.S):
    esperado[tabla] = re.findall(r"^\s+([a-z]{4}_\w+)\s", cuerpo, re.M)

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

    print("\n--- Triggers (si alguno cambia stock o totales, se haría DOS veces) ---")
    triggers = db.todos(conn, """SELECT tgrelid::regclass::text AS t, tgname FROM pg_trigger
                                 WHERE NOT tgisinternal ORDER BY 1, 2""")
    for f in triggers:
        print(f"{f['t']}: {f['tgname']}")
    if not triggers:
        print("Ninguno.")

    if "usuario" in reales:
        n = db.uno(conn, """SELECT COUNT(*) AS n FROM usuario
                            WHERE usua_password_hash NOT LIKE 'pbkdf2_sha256$%%'""")["n"]
        if n:
            print(f"\n{n} usuario(s) tienen contraseña en otro formato y no podrán entrar "
                  "hasta que se les asigne una nueva (crear_admin.py o el módulo Usuarios).")
