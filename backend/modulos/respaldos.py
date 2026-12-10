"""Copias de seguridad de la base de datos (pantalla Configuración > Copias de seguridad).

Usa las herramientas de PostgreSQL: pg_dump para crear el respaldo y pg_restore (o psql, si el
archivo es SQL plano) para restaurarlo. La restauración se hace en UNA sola transacción
(--single-transaction): o se restaura todo, o la base queda como estaba.
"""
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from .. import config
from ..rutas import ruta
from ..validacion import ErrorApp

CARPETA_RESPALDOS = config.RAIZ / "respaldos"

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


@ruta("GET", "/api/respaldos", modulo="usuarios", admin=True)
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


@ruta("POST", "/api/respaldos/crear", modulo="usuarios", admin=True)
def crear_respaldo(ctx):
    ctx.conn.commit()
    nombre, tamano = _crear_respaldo("respaldo", "sql" if ctx.datos.get("formato") == "sql" else "custom")
    return {"nombre": nombre, "bytes": tamano}


@ruta("POST", "/api/respaldos/restaurar", modulo="usuarios", admin=True)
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
