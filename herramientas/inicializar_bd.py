"""Crea las tablas en una base de datos VACÍA y carga roles y métodos de pago.

    python herramientas/inicializar_bd.py              crea tablas + datos iniciales
    python herramientas/inicializar_bd.py --solo-datos solo roles y métodos de pago
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import config, db  # noqa: E402

carpeta = config.RAIZ / "database"
with db.transaccion() as conn:
    if "--solo-datos" not in sys.argv:
        if db.uno(conn, "SELECT to_regclass('usuario') AS t")["t"]:
            sys.exit("Las tablas ya existen: no se modificó nada. Usa verificar_bd.py.")
        conn.execute((carpeta / "schema.sql").read_text(encoding="utf-8"))
    conn.execute((carpeta / "datos_iniciales.sql").read_text(encoding="utf-8"))
    conn.execute((carpeta / "mejoras.sql").read_text(encoding="utf-8"))
print("Listo. Ahora ejecuta: python herramientas/crear_admin.py")
