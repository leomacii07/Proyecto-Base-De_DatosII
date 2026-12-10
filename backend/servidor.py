"""Servidor HTTP local (solo biblioteca estándar). Escucha únicamente en 127.0.0.1."""
import json
import logging
import mimetypes
from datetime import date, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlsplit

import psycopg

from . import config, db, permisos, restricciones, seguridad
from .estados import ESTADOS
<<<<<<< HEAD
from .modulos import (auditoria, caja, catalogos, compras, inventario, pedidos,  # noqa: F401
                      productos, reportes, respaldos, sesion, usuarios, ventas)
=======
from .modulos import (basedatos, caja, catalogos, compras, inventario, pedidos,  # noqa: F401
                      productos, reportes, sesion, usuarios, ventas)
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
from .rutas import RUTAS
from .validacion import ErrorApp

FRONTEND = (config.RAIZ / "frontend").resolve()
mimetypes.add_type("text/javascript", ".js")  # algunos Windows lo tienen mal registrado
mimetypes.add_type("text/css", ".css")


def a_json(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    raise TypeError(type(v))


def error_de_bd(e):
    if isinstance(e, psycopg.errors.UniqueViolation):
        return 409, restricciones.texto_unico(e)
    if isinstance(e, psycopg.errors.ForeignKeyViolation):
<<<<<<< HEAD
        return 409, restricciones.texto_llave_foranea(e)
    if isinstance(e, psycopg.errors.RaiseException):
        # Mensajes escritos por nuestros triggers y procedimientos (RAISE EXCEPTION). Como PostgreSQL
        # aborta toda la transacción, no se guarda nada de lo que la petición había hecho antes.
        mensaje = getattr(e.diag, "message_primary", None) or str(e)
        return 409, f"{mensaje}. No se guardó nada: la operación completa se deshizo (ROLLBACK)."
    if isinstance(e, psycopg.errors.CheckViolation):
        return 400, restricciones.texto_check(e)
=======
        return 409, ("El registro está relacionado con otra información y no se puede eliminar. "
                     "Si tiene estado, márcalo como inactivo.")
    if isinstance(e, psycopg.errors.RaiseException):
        # Mensajes escritos por nuestros triggers y procedimientos (RAISE EXCEPTION).
        return 409, getattr(e.diag, "message_primary", None) or str(e)
    if isinstance(e, psycopg.errors.CheckViolation):
        return 400, (f"Un dato no cumple la restricción «{e.diag.constraint_name}» de la tabla "
                     f"{e.diag.table_name}.")
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
    if isinstance(e, psycopg.errors.NotNullViolation):
        return 400, f"Falta un dato obligatorio: {e.diag.column_name}."
    if isinstance(e, psycopg.OperationalError):
        return 503, "No hay conexión con PostgreSQL. Revisa config.ini y que el servicio esté activo."
    detalle = getattr(e.diag, "message_primary", None) or str(e)
    return 400, f"La base de datos rechazó la operación: {detalle}"


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _enviar(self, codigo, cuerpo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo, dato):
        self._enviar(codigo, json.dumps(dato, default=a_json).encode(), "application/json; charset=utf-8")

    def _atender(self):
        # Rechaza nombres de host ajenos (protege contra "DNS rebinding").
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost"):
            return self._json(403, {"error": "Host no permitido."})
        url = urlsplit(self.path)
        if not url.path.startswith("/api/"):
            return self._archivo(url.path)
        try:
            self._json(200, self._api(url))
        except ErrorApp as e:
            self._json(e.codigo, {"error": str(e)})
        except psycopg.Error as e:
            codigo, mensaje = error_de_bd(e)
            self._json(codigo, {"error": mensaje})
        except Exception:
            logging.exception("Error en %s %s", self.command, url.path)
            self._json(500, {"error": "Ocurrió un error interno. Revisa la consola."})

    def _api(self, url):
        for metodo, regex, fn, modulos, publica, admin in RUTAS:
            m = regex.match(url.path)
            if metodo == self.command and m:
                break
        else:
            raise ErrorApp("Ruta no encontrada.", 404)

        datos = {}
        if self.command in ("POST", "PUT"):
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                raise ErrorApp("Se esperaba JSON.", 415)
            largo = int(self.headers.get("Content-Length") or 0)
            if not 0 <= largo <= 1_000_000:
                raise ErrorApp("Petición demasiado grande.", 413)
            try:
                datos = json.loads(self.rfile.read(largo) or b"{}")
            except ValueError:
                raise ErrorApp("JSON no válido.")
            if not isinstance(datos, dict):
                raise ErrorApp("JSON no válido.")

        token = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
        # La transacción termina (commit) antes de responder al navegador.
        with db.transaccion() as conn:
            ctx = SimpleNamespace(conn=conn, datos=datos, token=token, usuario=None,
                                  consulta=dict(parse_qsl(url.query)))
            if not publica:
                usua_id = seguridad.usuario_de(token)
                u = usua_id and sesion.datos_usuario(conn, usua_id)
                if not u or u["estado"] != ESTADOS["ACTIVO"]:
                    raise ErrorApp("Tu sesión terminó. Inicia sesión de nuevo.", 401)
                ctx.usuario = u
                db.fijar_usuario(conn, u["username"])  # las tablas aud_* guardan este nombre
                if modulos and not set(modulos) & set(permisos.modulos_de(u["rol"])):
                    raise ErrorApp("Tu rol no tiene permiso para esta acción.", 403)
                if admin and not permisos.es_admin(u):
                    raise ErrorApp("Solo un administrador puede hacer esto.", 403)
            return fn(ctx, **{k: int(v) for k, v in m.groupdict().items()})

    def _archivo(self, camino):
        if self.command != "GET":
            return self._json(405, {"error": "Método no permitido."})
        destino = (FRONTEND / (camino.lstrip("/") or "index.html")).resolve()
        if not destino.is_relative_to(FRONTEND) or not destino.is_file():
            return self._enviar(404, b"No encontrado", "text/plain")
        tipo = mimetypes.guess_type(destino.name)[0] or "application/octet-stream"
        self._enviar(200, destino.read_bytes(), tipo + "; charset=utf-8")

    do_GET = do_POST = do_PUT = do_DELETE = _atender


def crear_servidor(puerto):
    return ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
