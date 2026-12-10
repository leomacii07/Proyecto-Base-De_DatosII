// Punto de venta, cobro, comprobante, historial y pedidos.
<<<<<<< HEAD
import { S, api, h, dinero, cantidad, fechaHora, chip, boton, encabezado, conBuscador, campo, dialogo, confirmar, intentar, avisar, redondear, historial, listaConFiltros, selectorCliente } from "./ui.js";
=======
import { S, api, h, dinero, cantidad, fechaHora, chip, boton, encabezado, conBuscador, campo, dialogo, confirmar, intentar, avisar, redondear } from "./ui.js";
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8

const carrito = new Map(); // prod_id -> cantidad (se conserva al cambiar de pantalla)
let categoria = null;
export const vaciarCarrito = () => carrito.clear();

// Colores de "sabor" asignados por categoría.
const SABORES = ["#e8628c", "#f4b740", "#8cc276", "#8d6bb8", "#7a4a35", "#58b6c0"];

export function cobrar(total, metodos, enviar) {
  const efectivo = metodos.find((m) => m.meto_nombre.trim().toLowerCase() === "efectivo");
  const entradas = metodos.map((m) => h("input", { type: "number", min: 0, step: "0.01", value: m === efectivo ? total : "", "data-id": m.meto_id, oninput: () => calcular() }));
  const referencia = h("input", { name: "referencia", maxlength: 100 });
  const recibido = h("input", { type: "number", min: 0, step: "0.01", oninput: () => calcular() });
  const resumen = h("div", { class: "total" });
  const cambio = h("div", { class: "suave" });
  const suma = () => redondear(entradas.reduce((s, i) => s + Number(i.value), 0));
  function calcular() {
    const falta = redondear(total - suma());
    resumen.replaceChildren(h("span", null, falta === 0 ? "Pago completo" : falta > 0 ? "Falta" : "Sobra"), h("span", null, dinero(Math.abs(falta))));
    const enEfectivo = efectivo ? Number(entradas[metodos.indexOf(efectivo)].value) : 0;
    cambio.textContent = recibido.value && enEfectivo ? `Cambio a entregar: ${dinero(Math.max(0, redondear(Number(recibido.value) - enEfectivo)))}` : "";
  }
  calcular();
  dialogo(`Cobrar ${dinero(total)}`, [
    h("div", { class: "suave" }, "Puedes repartir el total entre varios métodos."),
    h("div", { class: "dos" }, metodos.map((m, i) => h("label", { class: "campo" }, m.meto_nombre, entradas[i]))),
    h("div", { class: "dos" }, efectivo ? h("label", { class: "campo" }, "Efectivo recibido (para el cambio)", recibido) : null,
      h("label", { class: "campo" }, "Referencia (tarjeta o transferencia)", referencia)),
    resumen, cambio,
  ], async () => {
    const pagos = entradas.filter((i) => Number(i.value) > 0).map((i) => ({ meto_id: i.dataset.id, monto: i.value,
      referencia: efectivo && i.dataset.id === String(efectivo.meto_id) ? "" : referencia.value }));
    if (suma() !== redondear(total)) throw new Error("Los pagos deben sumar exactamente el total.");
    await enviar(pagos);
  }, { textoGuardar: "Registrar venta" });
}

// La base tiene miles de clientes: se busca por texto en vez de cargarlos todos.
function selectorCliente() {
  const sel = h("select", null, h("option", { value: "" }, "Mostrador (sin cliente)"));
  const q = h("input", { type: "search", placeholder: "Buscar cliente…", "aria-label": "Buscar cliente" });
  let espera;
  q.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(async () => {
      const texto = q.value.trim();
      const r = texto.length >= 2 ? await api("clientes-buscar?q=" + encodeURIComponent(texto)).catch(() => []) : [];
      sel.replaceChildren(h("option", { value: "" }, "Mostrador (sin cliente)"),
        r.map((c) => h("option", { value: c.clie_id }, c.clie_nombre + (c.clie_telefono ? " · " + c.clie_telefono : ""))));
      if (r.length) sel.value = r[0].clie_id;
    }, 250);
  });
  return { sel, nodo: h("div", { class: "filas" }, q, sel) };
}

export async function comprobante(id) {
  const v = await api("ventas/" + id);
  dialogo(`${S.negocio} — Venta #${v.vent_id}`, h("div", { class: "ticket filas" },
    h("div", null, fechaHora(v.vent_fecha_venta), h("br"), "Cliente: " + (v.clie_nombre || "Mostrador"), h("br"), "Atendió: " + (v.usua_username || "—")),
    chip(v.vent_estado),
    h("table", null, h("tbody", null, v.detalles.map((d) => h("tr", null,
      h("td", null, `${d.dven_cantidad} × ${d.prod_nombre}`), h("td", { class: "num" }, dinero(d.dven_precio_unitario)), h("td", { class: "num" }, dinero(d.dven_subtotal)))))),
    h("div", { class: "total" }, h("span", null, "Total"), h("span", null, dinero(v.vent_total_venta))),
    h("div", null, v.pagos.map((p) => h("div", null, `${p.meto_nombre}: ${dinero(p.pago_monto)}${p.pago_referencia ? " (ref. " + p.pago_referencia + ")" : ""}`))),
    S.admin && v.control ? h("details", { class: "traza" }, h("summary", null, "Qué hizo la base de datos"),
      h("div", null, `fn_valor_total_venta_productos: ${dinero(v.control.valor_productos)}`),
      h("div", null, `fn_total_pagos_venta: ${dinero(v.control.pagado)}`),
      h("div", null, `Registros en las tablas aud_*: ${v.control.registros_auditoria}`),
      v.movimientos.length ? h("div", null, "Movimientos de inventario creados por triggers:") : null,
      v.movimientos.map((m) => h("div", { class: "suave" }, `${m.minv_tipo_movimiento} ${cantidad(m.minv_cantidad)} ${m.insu_unidad_medida} de ${m.insu_nombre}`))) : null),
<<<<<<< HEAD
  null, { extra: [boton("Historial", () => intentar(() => historial("ventas", v.vent_id, `venta #${v.vent_id}`))), boton("Imprimir", () => window.print())] });
=======
  null, { extra: [boton("Imprimir", () => window.print())] });
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
}

export async function vender(cont, recargar) {
  const [productos, categorias, metodos, actual] = await Promise.all(
    [api("productos"), api("categorias"), api("metodos-pago"), api("caja/actual")]);
  const activos = productos.filter((p) => p.prod_estado === S.E.ACTIVO);
  const porId = new Map(activos.map((p) => [p.prod_id, p]));
  for (const id of carrito.keys()) if (!porId.has(id)) carrito.delete(id);

  const selector = selectorCliente();
  const cliente = selector.sel;
  const rejilla = h("div", { class: "productos" });
  const filtros = h("div", { class: "filtros" });
  const lista = h("div", { class: "filas" });
  const total = h("div", { class: "total" });
  const bCobrar = boton("Cobrar", () => cobrar(suma(), metodos, async (pagos) => {
    const r = await api("ventas", { clie_id: cliente.value, lineas: lineas(), pagos });
    carrito.clear();
    avisar(`Venta #${r.id} registrada.`);
    await recargar();
    comprobante(r.id);
  }), "primario ancho");
  const bPedido = boton("Guardar como pedido", () => {
    if (!cliente.value) return avisar("Selecciona el cliente del pedido.", true);
    dialogo("Guardar pedido", [campo({ n: "fecha_estimada", t: "Entrega estimada", tipo: "datetime-local" }), campo({ n: "observaciones", t: "Observaciones", tipo: "area", max: 255 })], async (d) => {
      await api("pedidos", { ...d, clie_id: cliente.value, lineas: lineas() });
      carrito.clear();
      avisar("Pedido guardado.");
      recargar();
    });
  }, "ancho");

  const lineas = () => [...carrito].map(([prod_id, c]) => ({ prod_id, cantidad: c }));
  const suma = () => redondear([...carrito].reduce((s, [id, c]) => s + porId.get(id).prod_precio_venta * c, 0));
  const cambiar = (id, delta) => {
    const n = (carrito.get(id) || 0) + delta;
    n > 0 ? carrito.set(id, n) : carrito.delete(id);
    pintar();
  };
  function pintar() {
    filtros.replaceChildren(...[{ cate_id: null, cate_nombre: "Todo" }, ...categorias].map((c) =>
      boton(c.cate_nombre, () => { categoria = c.cate_id; pintar(); }, "chico" + (categoria === c.cate_id ? " activo" : ""))));
    const visibles = activos.filter((p) => !categoria || p.prod_cate_id === categoria);
    rejilla.replaceChildren(...visibles.map((p) => h("button", { type: "button", class: "producto",
      style: `--sabor:${SABORES[Math.max(0, categorias.findIndex((c) => c.cate_id === p.prod_cate_id)) % SABORES.length]}`,
      disabled: p.disponibles === 0, onclick: () => cambiar(p.prod_id, 1) },
      h("b", null, p.prod_nombre),
      h("span", { class: "suave" }, p.disponibles === 0 ? "Agotado" : p.disponibles === null ? p.cate_nombre : `Alcanza para ${p.disponibles}`),
      h("span", { class: "precio" }, dinero(p.prod_precio_venta)))));
    if (!visibles.length) rejilla.replaceChildren(h("div", { class: "suave" }, "No hay productos activos aquí. Créalos en Productos."));
    lista.replaceChildren(...[...carrito].map(([id, c]) => h("div", { class: "linea" },
      h("div", null, porId.get(id).prod_nombre),
      h("div", { class: "cant" }, boton("−", () => cambiar(id, -1)), h("b", null, c), boton("+", () => cambiar(id, 1))),
      h("div", { class: "num" }, dinero(porId.get(id).prod_precio_venta * c)))));
    if (!carrito.size) lista.replaceChildren(h("div", { class: "suave" }, "Toca un producto para agregarlo."));
    total.replaceChildren(h("span", null, "Total"), h("span", null, dinero(suma())));
    bCobrar.disabled = !carrito.size || !actual.caja;
    bPedido.disabled = !carrito.size;
  }
  pintar();
  cont.append(encabezado("Vender", actual.caja ? h("span", { class: "chip ok" }, `Caja #${actual.caja.caja_id} abierta`)
      : h("a", { href: "#caja", class: "chip mal" }, "Caja cerrada: ábrela para cobrar")),
    h("div", { class: "pos" }, h("section", null, filtros, rejilla),
      h("aside", { class: "tarjeta pedido" }, h("div", { class: "campo" }, "Cliente", selector.nodo), lista, total, bCobrar,
        S.modulos.includes("pedidos") ? bPedido : null)));
}

export async function historialVentas(cont, recargar) {
  const cajeros = S.admin ? await api("usuarios") : [];
  const lista = listaConFiltros({
    ruta: "ventas", vacio: "No hay ventas con esos filtros.",
    filtros: [
      { n: "desde", t: "Desde", tipo: "fecha" }, { n: "hasta", t: "Hasta", tipo: "fecha" },
      { n: "clie_id", t: "Cliente", tipo: "cliente" },
      S.admin ? { n: "usua_id", t: "Cajero", tipo: "select", vacio: "Todos los cajeros", opciones: cajeros.map((u) => [u.usua_id, `${u.usua_nombre} ${u.usua_apellido}`]) } : null,
      { n: "estado", t: "Estado", tipo: "select", opciones: [[S.E.VENTA_COMPLETADA, "Completada"], [S.E.VENTA_ANULADA, "Anulada"]] },
      { n: "numero", t: "N.º de venta", tipo: "numero" },
    ].filter(Boolean),
    columnas: [
      { t: "N.º", v: (v) => v.vent_id }, { t: "Fecha", v: (v) => fechaHora(v.vent_fecha_venta) },
      { t: "Cliente", v: (v) => v.clie_nombre || "Mostrador" }, { t: "Atendió", v: (v) => v.usua_username },
      { t: "Total", num: true, v: (v) => dinero(v.vent_total_venta) }, { t: "Estado", v: (v) => chip(v.vent_estado) },
      { t: "", v: (v) => h("div", { class: "acciones" },
        boton("Ver", () => intentar(() => comprobante(v.vent_id)), "chico"),
        boton("Historial", () => intentar(() => historial("ventas", v.vent_id, `venta #${v.vent_id}`)), "chico"),
        S.admin && v.vent_estado === S.E.VENTA_COMPLETADA ? boton("Anular", () => confirmar(
          `¿Anular la venta #${v.vent_id}? Los insumos volverán al inventario.`,
          async () => { await api(`ventas/${v.vent_id}/anular`, {}); avisar("Venta anulada: sp_anular_venta devolvió los insumos y quedó en auditoría."); await lista.cargar(); }, "Anular venta"), "chico peligro") : null) },
    ],
  });
  await lista.cargar();
  cont.append(encabezado("Historial de ventas"), lista.nodo);
}

export async function pedidos(cont, recargar) {
  const [lista, metodos] = await Promise.all([api("pedidos"), api("metodos-pago")]);
  const E = S.E;
  const abierto = (p) => ![E.PED_ENTREGADO, E.PED_CANCELADO].includes(p.ppen_estado);
  const mover = (p, estado) => intentar(async () => { await api(`pedidos/${p.ppen_id}/estado`, { estado }); await recargar(); }, "Pedido actualizado.");
  const { buscar, zona } = conBuscador([
    { t: "N.º", v: (p) => p.ppen_id },
    { t: "Cliente", v: (p) => h("div", null, p.clie_nombre, h("div", { class: "suave" }, p.clie_telefono || "")) },
    { t: "Productos", v: (p) => h("div", null, p.detalles.map((d) => h("div", null, `${d.dppe_cantidad} × ${d.prod_nombre}`)), h("div", { class: "suave" }, p.ppen_observaciones || "")) },
    { t: "Entrega", v: (p) => fechaHora(p.ppen_fecha_estimada) },
    { t: "Total", num: true, v: (p) => dinero(p.ppen_total_estimado) },
    { t: "Estado", v: (p) => chip(p.ppen_estado) },
    { t: "", v: (p) => !abierto(p) ? "" : h("div", { class: "acciones" },
      p.ppen_estado === E.PED_PENDIENTE ? boton("Preparar", () => mover(p, E.PED_PREPARACION), "chico") : null,
      boton("Cobrar", () => cobrar(p.ppen_total_estimado, metodos, async (pagos) => {
        const r = await api("ventas", { ppen_id: p.ppen_id, pagos });
        avisar("Pedido entregado y cobrado.");
        await recargar();
        comprobante(r.id);
      }), "chico primario"),
      boton("Cancelar", () => confirmar(`¿Cancelar el pedido #${p.ppen_id}?`, async () => { await api(`pedidos/${p.ppen_id}/estado`, { estado: E.PED_CANCELADO }); recargar(); }, "Cancelar pedido"), "chico peligro")) },
  ], lista, "No hay pedidos. Se crean desde la pantalla Vender.");
  cont.append(encabezado("Pedidos", buscar, h("a", { href: "#vender", class: "btn primario", style: "text-decoration:none" }, "Nuevo pedido")), zona);
}
