"""Pruebas de extremo a extremo contra una base de datos de PRUEBA ya inicializada.

    HELADERIA_DB_NAME=heladeria_pruebas python -m unittest discover tests

Necesita un administrador admin / admin123. Solo corre si el nombre de la base
contiene "prueba", para no ensuciar los datos reales.
"""
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import config  # noqa: E402
from backend.servidor import crear_servidor  # noqa: E402


@unittest.skipUnless("prueba" in config.cargar()["bd"]["dbname"], "no es una base de pruebas")
class Flujos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = crear_servidor(0)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}/api/"
        cls.token = ""
        cls.token = cls.pedir("login", {"username": "admin", "clave": "admin123"})[1]["token"]
        cls.s = uuid.uuid4().hex[:6]
        cls.pedir("bd/mejoras", {})  # database/mejoras.sql (main.py lo hace sola al arrancar)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    @classmethod
    def pedir(cls, ruta, datos=None, metodo=None, token=None):
        req = urllib.request.Request(
            cls.base + ruta, method=metodo or ("POST" if datos is not None else "GET"),
            data=None if datos is None else json.dumps(datos).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + (cls.token if token is None else token)})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def ok(self, *a, **k):
        codigo, cuerpo = self.pedir(*a, **k)
        self.assertEqual(codigo, 200, cuerpo)
        return cuerpo

    def stock(self, insu):
        return next(i for i in self.ok("insumos") if i["insu_id"] == insu)

    def test_ciclo_completo(self):
        s = self.s
        insu = self.ok("insumos", {"insu_nombre": "Leche " + s, "insu_unidad_medida": "ml",
                                   "stock_inicial": 1000, "insu_costo_unitario": 2})["id"]
        cate = self.ok("categorias", {"cate_nombre": "Conos " + s})["id"]
        prod = self.ok("productos", {"prod_nombre": "Cono " + s, "prod_cate_id": cate,
                                     "prod_precio_venta": 4000, "receta": [
                                         {"pins_insu_id": insu, "pins_cantidad_requerida": 100}]})["id"]
        prov = self.ok("proveedores", {"prov_nombre": "Lácteos " + s})["id"]
        clie = self.ok("clientes", {"clie_nombre": "Ana " + s})["id"]
        efectivo = next(m for m in self.ok("metodos-pago") if m["meto_nombre"] == "Efectivo")["meto_id"]

        # Compra: el trigger mete el stock, deja el último costo y suma el total.
        compra = self.ok("compras", {"prov_id": prov,
                                     "lineas": [{"insu_id": insu, "cantidad": 1000, "costo": 4}]})["id"]
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 2000)
        self.assertEqual(self.stock(insu)["insu_costo_unitario"], 4)
        self.assertEqual(next(c for c in self.ok("compras") if c["comp_id"] == compra)["comp_total_compra"], 4000)

        if not self.ok("caja/actual")["caja"]:
            self.ok("caja/abrir", {"monto_inicial": 50000})
        self.assertEqual(self.pedir("caja/abrir", {"monto_inicial": 1})[0], 400)
        antes = self.ok("caja/actual")["caja"]["efectivo_esperado"]

        venta = {"lineas": [{"prod_id": prod, "cantidad": 3}], "pagos": [{"meto_id": efectivo, "monto": 12000}]}
        vid = self.ok("ventas", venta)["id"]
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 1700)
        self.assertEqual(self.ok("caja/actual")["caja"]["efectivo_esperado"], antes + 12000)

        # Pago incompleto y falta de stock no dejan rastro.
        n = len(self.ok("ventas"))
        self.assertEqual(self.pedir("ventas", {**venta, "pagos": [{"meto_id": efectivo, "monto": 1}]})[0], 400)
        codigo, error = self.pedir("ventas", {"lineas": [{"prod_id": prod, "cantidad": 100}],
                                              "pagos": [{"meto_id": efectivo, "monto": 400000}]})
        self.assertEqual(codigo, 409)
        self.assertIn("Stock insuficiente", error["error"])
        self.assertEqual(len(self.ok("ventas")), n)
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 1700)

        self.ok(f"ventas/{vid}/anular", {})
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 2000)
        self.assertEqual(self.pedir(f"ventas/{vid}/anular", {})[0], 400)

        # Pedido → venta: respeta el precio acordado y solo se cobra una vez.
        ped = self.ok("pedidos", {"clie_id": clie, "lineas": [{"prod_id": prod, "cantidad": 2}]})["id"]
        self.ok(f"productos/{prod}", {"prod_nombre": "Cono " + s, "prod_cate_id": cate, "prod_precio_venta": 5000,
                                      "receta": [{"pins_insu_id": insu, "pins_cantidad_requerida": 100}]}, "PUT")
        self.ok(f"pedidos/{ped}/estado", {"estado": "En preparacion"})
        cobro = {"ppen_id": ped, "pagos": [{"meto_id": efectivo, "monto": 8000}]}
        self.assertEqual(self.ok("ventas", cobro)["total"], 8000)
        self.assertEqual(self.pedir("ventas", cobro)[0], 400)

        self.ok(f"compras/{compra}/anular", {})
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 800)

        self.assertEqual(self.pedir(f"clientes/{clie}", metodo="DELETE")[0], 409)
        self.ok("panel")
        self.ok("reportes")
        self.ok("pedidos")
        self.ok("movimientos")

        caja = self.ok("caja/actual")["caja"]
        r = self.ok(f"caja/{caja['caja_id']}/cerrar", {"monto_final": caja["efectivo_esperado"]})
        self.assertEqual(r["diferencia"], 0)
        self.assertEqual(self.pedir("ventas", venta)[0], 400)

    def test_venta_de_mostrador_y_trazas(self):
        s = self.s
        insu = self.ok("insumos", {"insu_nombre": "Crema " + s, "insu_unidad_medida": "g", "stock_inicial": 500})["id"]
        cate = self.ok("categorias", {"cate_nombre": "Postres " + s})["id"]
        prod = self.ok("productos", {"prod_nombre": "Copa " + s, "prod_cate_id": cate, "prod_precio_venta": 7000,
                                     "receta": [{"pins_insu_id": insu, "pins_cantidad_requerida": 50}]})["id"]
        efectivo = next(m for m in self.ok("metodos-pago") if m["meto_nombre"] == "Efectivo")["meto_id"]
        if not self.ok("caja/actual")["caja"]:
            self.ok("caja/abrir", {"monto_inicial": 1000})
        # Sin cliente: se usa el cliente genérico «Mostrador». Dos líneas del mismo producto se fusionan.
        vid = self.ok("ventas", {"lineas": [{"prod_id": prod, "cantidad": 1}, {"prod_id": prod, "cantidad": 1}],
                                 "pagos": [{"meto_id": efectivo, "monto": 14000}]})["id"]
        v = self.ok(f"ventas/{vid}")
        self.assertEqual(v["clie_nombre"], "Mostrador (sin cliente)")
        self.assertEqual(v["control"]["valor_productos"], 14000)
        self.assertEqual(v["control"]["pagado"], 14000)
        self.assertGreaterEqual(v["control"]["registros_auditoria"], 3)
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 400)
        # Un pago mayor al saldo lo rechaza sp_registrar_pago y no queda nada.
        codigo, e = self.pedir("ventas", {"lineas": [{"prod_id": prod, "cantidad": 1}],
                                          "pagos": [{"meto_id": efectivo, "monto": 7000}]})
        self.assertEqual(codigo, 200)
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 350)
        # La auditoría guarda el usuario de la aplicación, no el de PostgreSQL.
        filas = self.ok(f"bd/auditoria-filas?tabla=aud_venta&id={vid}")["filas"]
        self.assertTrue(filas and all(f["usuario_operacion"] == "admin" for f in filas), filas)

    def test_modulo_base_de_datos(self):
        r = self.ok("bd/resumen")
        self.assertEqual((r["tablas"], r["tablas_auditoria"], r["triggers"], r["procedimientos"]), (18, 18, 22, 5))
        self.assertTrue(r["mejoras"])
        est = self.ok("bd/estructura")
        self.assertEqual(len(est["tablas"]), 36)
        self.assertEqual(len(est["vistas"]), 3)
        self.assertTrue(any(x["tipo"] == "CHECK" for t in est["tablas"] for x in t["restricciones"]))
        nombres = {x["nombre"]: x for x in self.ok("bd/rutinas")}
        self.assertEqual(nombres["sp_registrar_venta"]["categoria"], "procedimiento")
        self.assertEqual(nombres["fn_aud_venta"]["categoria"], "trigger")
        self.assertEqual(len(self.ok("bd/triggers")), 22)
        self.assertEqual(len(self.ok("bd/auditoria")), 18)
        idx = self.ok("bd/indices")
        self.assertTrue(any(i["repetido_de"] for i in idx))
        self.assertEqual(self.pedir("bd/auditoria-filas?tabla=usuario")[0], 404)  # solo tablas aud_*

        # Funciones
        n = self.ok("bd/funcion", {"nombre": "fn_total_ventas_registradas", "args": []})
        self.assertGreater(n["resultado"], 0)
        self.assertEqual(self.pedir("bd/funcion", {"nombre": "fn_aud_venta", "args": []})[0], 404)
        self.assertEqual(self.pedir("bd/funcion", {"nombre": "pg_sleep", "args": [1]})[0], 404)

        ej = self.ok("bd/ejemplos")
        lab = self.ok("bd/laboratorio")
        insu = lab["insumos"][0]["insu_id"]
        stock = lambda: next(i for i in self.ok("insumos") if i["insu_id"] == insu)["insu_stock_actual"]
        base = stock()

        # Procedimiento con ROLLBACK: se ejecuta, se ve el efecto y no queda nada.
        r = self.ok("bd/procedimiento", {"nombre": "sp_actualizar_inventario", "args": [insu, 10], "final": "ROLLBACK"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["despues"], [])
        self.assertEqual(stock(), base)
        r = self.ok("bd/procedimiento", {"nombre": "sp_actualizar_inventario", "args": [insu, -5], "final": "COMMIT"})
        self.assertFalse(r["ok"])
        self.assertIn("mayor que cero", r["error"])

        # Laboratorio: ajuste con ROLLBACK y con COMMIT.
        p = {"insu_id": insu, "cantidad": 7, "tipo": "Ajuste+"}
        r = self.ok("bd/transaccion", {"escenario": "ajuste", "params": p, "final": "ROLLBACK"})
        self.assertEqual(stock(), base)
        self.assertEqual(r["pasos"][-1]["sql"], "ROLLBACK")
        self.ok("bd/transaccion", {"escenario": "ajuste", "params": p, "final": "COMMIT"})
        self.assertEqual(stock(), base + 7)
        # Venta sin stock: error del trigger, rollback automático y la venta no existe.
        if self.ok("caja/actual")["caja"]:
            prod = lab["productos"][0]
            r = self.ok("bd/transaccion", {"escenario": "venta", "final": "COMMIT",
                                           "params": {"prod_id": prod["prod_id"], "cantidad": prod["disponibles"] + 5}})
            self.assertIn("Stock insuficiente", r["error"])
            self.assertIn("0 fila", r["visible"])
        # SAVEPOINT: la línea inválida se deshace y la compra sigue.
        r = self.ok("bd/transaccion", {"escenario": "savepoint", "final": "ROLLBACK", "params": {"insu_id": insu, "cantidad": 3}})
        self.assertTrue(any(x["sql"].startswith("ROLLBACK TO SAVEPOINT") for x in r["pasos"]))
        self.assertIn("0 compra", r["visible"])

        # Índices y planes
        consultas = self.ok("bd/consultas")
        e = self.ok("bd/explain", {"id": consultas[0]["id"]})
        self.assertIsNotNone(e["con_indices"]["ms"])
        self.assertFalse(e["sin_indices"]["usa_indice"])
        self.assertEqual(self.pedir("bd/explain", {"sql": "DELETE FROM venta"})[0], 400)
        self.assertEqual(self.pedir("bd/explain", {"sql": "SELECT 1; DROP TABLE venta"})[0], 400)
        d = self.ok("bd/indice-demo", {"final": "ROLLBACK"})
        self.assertFalse(d["antes"]["usa_indice"])
        self.assertTrue(d["despues"]["usa_indice"])
        self.assertFalse(d["indice_existe"])

        # Respaldo y restauración: se crea, se altera la base y se restaura.
        if self.ok("bd/respaldos")["pg_dump"]:
            nombre = self.ok("bd/respaldos/crear", {"formato": "custom"})["nombre"]
            self.assertIn(nombre, [a["nombre"] for a in self.ok("bd/respaldos")["archivos"]])
            nuevo = self.ok("insumos", {"insu_nombre": "Solo en prueba " + self.s, "insu_unidad_medida": "g"})["id"]
            self.assertEqual(self.pedir("bd/respaldos/restaurar", {"archivo": nombre, "confirmar": "no"})[0], 400)
            self.assertEqual(self.pedir("bd/respaldos/restaurar", {"archivo": "../config.ini", "confirmar": "RESTAURAR"})[0], 404)
            self.ok("bd/respaldos/restaurar", {"archivo": nombre, "confirmar": "RESTAURAR"})
            self.assertFalse(any(i["insu_id"] == nuevo for i in self.ok("insumos")))

    def test_seguridad_y_permisos(self):
        self.assertEqual(self.pedir("clientes", token="falso")[0], 401)
        self.assertEqual(self.pedir("login", {"username": "admin", "clave": "mala"})[0], 401)
        rol = next(r for r in self.ok("roles") if r["role_nombre"] == "Cajero")["role_id"]
        usuario = "cajero" + self.s
        self.ok("usuarios", {"usua_nombre": "C", "usua_apellido": "P", "usua_username": usuario,
                             "usua_role_id": rol, "clave": "secreto1"})
        t = self.pedir("login", {"username": usuario, "clave": "secreto1"})[1]["token"]
        self.assertEqual(self.pedir("usuarios", token=t)[0], 403)
        self.assertEqual(self.pedir("compras", token=t)[0], 403)
        self.assertEqual(self.pedir("ventas/1/anular", {}, token=t)[0], 403)
        self.assertEqual(self.pedir("clientes", token=t)[0], 200)
        self.assertNotIn("usua_password_hash", self.ok("usuarios")[0])
        self.assertEqual(self.pedir("insumos", {"insu_nombre": "x", "insu_unidad_medida": "g",
                                                "stock_inicial": "NaN"})[0], 400)


if __name__ == "__main__":
    unittest.main()
