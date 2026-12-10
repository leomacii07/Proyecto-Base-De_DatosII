import configparser
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar():
    """Lee config.ini. Las variables de entorno HELADERIA_DB_* tienen prioridad."""
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(RAIZ / "config.ini", encoding="utf-8-sig")
    bd = cp["base_de_datos"] if cp.has_section("base_de_datos") else {}
    app = cp["aplicacion"] if cp.has_section("aplicacion") else {}
    env = os.environ.get
    return {
        "bd": {
            "host": env("HELADERIA_DB_HOST") or bd.get("host", "localhost"),
            "port": env("HELADERIA_DB_PORT") or bd.get("puerto", "5432"),
            "dbname": env("HELADERIA_DB_NAME") or bd.get("nombre", "heladeria"),
            "user": env("HELADERIA_DB_USER") or bd.get("usuario", "postgres"),
            "password": env("HELADERIA_DB_PASSWORD") or bd.get("clave", ""),
        },
        "nombre": app.get("nombre", "Heladería"),
        "pg_bin": env("HELADERIA_PG_BIN") or app.get("pg_bin", "").strip(),
        "codigo": env("HELADERIA_CODIGO") or app.get("codigo_registro", "").strip(),
        "puerto": int(env("HELADERIA_PUERTO") or app.get("puerto", "8765")),
    }
