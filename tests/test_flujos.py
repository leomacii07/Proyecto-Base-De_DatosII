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

        # Compra recibida: entra stock y se promedia el costo (1000 a $2 + 1000 a $4 = $3).
        compra = self.ok("compras", {"prov_id": prov, "recibida": True,
                                     "lineas": [{"insu_id": insu, "cantidad": 1000, "costo": 4}]})["id"]
        self.assertEqual(self.stock(insu)["insu_stock_actual"], 2000)
        self.assertEqual(self.stock(insu)["insu_costo_unitario"], 3)
        self.assertEqual(self.pedir(f"compras/{compra}/recibir", {})[0], 400)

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
        self.assertEqual(codigo, 400)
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
        self.ok(f"pedidos/{ped}/estado", {"estado": "LISTO"})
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
