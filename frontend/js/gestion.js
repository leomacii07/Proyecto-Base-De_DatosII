// Panel, caja, compras y reportes.
import { S, api, h, dinero, cantidad, fecha, fechaHora, chip, boton, tabla, encabezado, conBuscador, campo, dialogo, confirmar, filasEditables, avisar, redondear, intentar, historial, listaConFiltros } from "./ui.js";

const tarjeta = (titulo, valor, nota) => h("div", { class: "tarjeta" }, h("div", { class: "suave" }, titulo), h("div", { class: "cifra" }, valor), h("div", { class: "suave" }, nota || ""));

export async function panel(cont) {
  const p = await api("panel");
  cont.append(encabezado(`Hola, ${S.usuario.nombre}`),
    h("div", { class: "rejilla" },
      p.hoy ? tarjeta("Ventas de hoy", dinero(p.hoy.total), `${p.hoy.cantidad} venta(s)`) : null,
      p.pedidos !== undefined ? tarjeta("Pedidos por entregar", p.pedidos) : null,
      p.bajo_stock ? tarjeta("Insumos por reponer", p.bajo_stock.length, "Vista v_insumo_bajo_stock") : null,
<<<<<<< HEAD
      p.ventas_registradas !== undefined ? tarjeta("Ventas registradas", p.ventas_registradas.toLocaleString("es-CO"), "Función fn_total_ventas_registradas()") : null,
      p.es_admin ? h("a", { href: "#usuarios", class: "tarjeta enlace-tarjeta" }, h("div", { class: "suave" }, "Última copia de seguridad"),
        h("div", { class: "cifra" }, p.ultimo_respaldo ? fecha(p.ultimo_respaldo) : "Ninguna"),
        h("div", { class: "suave" }, p.ultimo_respaldo ? "Configuración › Copias de seguridad" : "Crea la primera en Configuración")) : null));
=======
      p.ventas_registradas !== undefined ? tarjeta("Ventas registradas", p.ventas_registradas.toLocaleString("es-CO"), "Función fn_total_ventas_registradas()") : null));
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
  if (p.bajo_stock) cont.append(h("h2", { style: "margin:8px 0 10px" }, "Insumos en el mínimo o por debajo"), tabla([
    { t: "Insumo", v: (i) => i.insu_nombre },
    { t: "Hay", num: true, v: (i) => `${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida}` },
    { t: "Mínimo", num: true, v: (i) => cantidad(i.insu_stock_minimo) },
  ], p.bajo_stock, "El inventario está al día."));
  if (p.es_admin) {
    const reciente = await api("auditoria/reciente");
    const NOMBRE = { I: "Creó", U: "Modificó", D: "Eliminó" };
    cont.append(h("h2", { style: "margin:22px 0 4px" }, "Actividad reciente en la base de datos"),
      h("div", { class: "suave", style: "margin-bottom:10px" }, "Lo que registran los triggers de auditoría (tablas aud_*) cada vez que alguien crea, modifica o elimina un dato."),
      tabla([
        { t: "Cuándo", v: (a) => fechaHora(a.fecha) }, { t: "Usuario", v: (a) => a.usuario },
        { t: "Acción", v: (a) => h("span", { class: "chip " + (a.operacion === "I" ? "ok" : a.operacion === "D" ? "mal" : "aviso") }, NOMBRE[a.operacion]) },
        { t: "Registro", v: (a) => boton(`${a.etiqueta} #${a.id}`, () => intentar(() => historial(a.entidad, a.id, `${a.etiqueta.toLowerCase()} #${a.id}`)), "chico") },
        { t: "Tabla", v: (a) => h("code", null, a.tabla) },
      ], reciente, "Todavía no hay actividad."));
  }
}

export async function caja(cont, recargar) {
  const [{ caja: c }, historial] = await Promise.all([api("caja/actual"), api("cajas")]);
  const abrir = () => dialogo("Abrir caja", campo({ n: "monto_inicial", t: "Dinero con el que inicia", req: true, tipo: "number", paso: "0.01", min: 0 }),
    async (d) => { await api("caja/abrir", d); avisar("Caja abierta."); recargar(); }, { textoGuardar: "Abrir caja" });
  const cerrar = (x) => dialogo(`Cerrar caja #${x.caja_id}`, [
    h("div", null, `Efectivo esperado: ${dinero(x.efectivo_esperado)}`),
    campo({ n: "monto_final", t: "Efectivo contado", req: true, tipo: "number", paso: "0.01", min: 0 }),
  ], async (d) => {
    const r = await api(`caja/${x.caja_id}/cerrar`, d);
    avisar(r.diferencia === 0 ? "Caja cerrada y cuadrada." : `Caja cerrada. ${r.diferencia > 0 ? "Sobran" : "Faltan"} ${dinero(Math.abs(r.diferencia))}.`, r.diferencia < 0);
    recargar();
  }, { textoGuardar: "Cerrar caja" });

  cont.append(encabezado("Caja", c ? boton("Cerrar mi caja", () => cerrar(c), "primario") : boton("Abrir caja", abrir, "primario")));
  if (c) cont.append(h("div", { class: "rejilla" },
    tarjeta("Monto inicial", dinero(c.caja_monto_inicial), "Abierta " + fechaHora(c.caja_fecha_apertura)),
    tarjeta("Ventas de este turno", dinero(c.total_ventas), c.pagos.map((p) => `${p.meto_nombre}: ${dinero(p.total)}`).join(" · ")),
    tarjeta("Efectivo que debe haber", dinero(c.efectivo_esperado), "Inicial más ventas en efectivo")));
  else cont.append(h("p", null, "No tienes una caja abierta."));
  cont.append(h("h2", { style: "margin:8px 0 10px" }, "Historial"), tabla([
    { t: "N.º", v: (x) => x.caja_id }, { t: "Usuario", v: (x) => x.usua_username },
    { t: "Apertura", v: (x) => fechaHora(x.caja_fecha_apertura) }, { t: "Cierre", v: (x) => fechaHora(x.caja_fecha_cierre) },
    { t: "Ventas", num: true, v: (x) => dinero(x.total_ventas) },
    { t: "Esperado", num: true, v: (x) => dinero(x.efectivo_esperado) },
    { t: "Contado", num: true, v: (x) => x.caja_monto_final === null ? "—" : dinero(x.caja_monto_final) },
    { t: "Diferencia", num: true, v: (x) => x.caja_monto_final === null ? "—" : dinero(redondear(x.caja_monto_final - x.efectivo_esperado)) },
    { t: "Estado", v: (x) => x.caja_estado === S.E.CAJA_ABIERTA && S.admin ? boton("Abierta · cerrar", () => cerrar(x), "chico") : chip(x.caja_estado) },
  ], historial));
}

export async function compras(cont, recargar) {
  const [proveedores, insumos] = await Promise.all([api("proveedores"), api("insumos")]);
  const nueva = () => {
    const total = h("div", { class: "total" });
    const sumar = () => total.replaceChildren(h("span", null, "Total"), h("span", null, dinero(filas.leer().reduce((s, f) => s + redondear(f.cantidad * f.costo), 0))));
    const filas = filasEditables([
      { n: "insu_id", t: "Insumo", opciones: insumos.filter((i) => i.insu_estado === S.E.ACTIVO).map((i) => [i.insu_id, `${i.insu_nombre} (${i.insu_unidad_medida})`]) },
      { n: "cantidad", t: "Cantidad", paso: "0.001" }, { n: "costo", t: "Costo por unidad", paso: "0.01" },
    ], [{}], "Agregar línea", "compra", () => sumar());
    sumar();
    const hoy = new Date().toLocaleDateString("sv-SE");
    dialogo("Registrar compra", [
      h("div", { class: "dos" },
        campo({ n: "prov_id", t: "Proveedor", req: true, opciones: proveedores.filter((p) => p.prov_estado === S.E.ACTIVO).map((p) => [p.prov_id, p.prov_nombre]) }),
        campo({ n: "fecha", t: "Fecha", tipo: "date", defecto: hoy })),
      filas.nodo, total,
<<<<<<< HEAD
      h("p", { class: "suave" }, "Al guardar, un trigger de la base de datos suma cada línea al inventario, actualiza el último costo y calcula el total. Todo ocurre en una transacción: si una línea falla, no se guarda la compra."),
=======
      h("p", { class: "suave" }, "Al guardar, un trigger de la base de datos suma cada línea al inventario, actualiza el último costo y calcula el total."),
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
    ], async (d) => {
      await api("compras", { ...d, lineas: filas.leer() });
      avisar("Compra registrada.");
      await lista.cargar();
    }, { ancho: true });
  };
<<<<<<< HEAD
  const anular = (c) => confirmar(`¿Anular la compra #${c.comp_id}? Se sacará del inventario lo que entró.`,
    async () => { await api(`compras/${c.comp_id}/anular`, {}); avisar("Compra anulada."); await lista.cargar(); }, "Anular");
  const lista = listaConFiltros({
    ruta: "compras", vacio: "No hay compras con esos filtros.",
    aviso: "El proveedor se filtra con el índice ix_comp_prov; la fecha y el estado afinan ese resultado.",
    filtros: [
      { n: "prov_id", t: "Proveedor", tipo: "select", vacio: "Todos los proveedores", opciones: proveedores.map((p) => [p.prov_id, p.prov_nombre]) },
      { n: "desde", t: "Desde", tipo: "fecha" }, { n: "hasta", t: "Hasta", tipo: "fecha" },
      { n: "estado", t: "Estado", tipo: "select", opciones: [[S.E.COMPRA_COMPLETADA, "Completada"], [S.E.COMPRA_ANULADA, "Anulada"]] },
    ],
    columnas: [
      { t: "N.º", v: (c) => c.comp_id }, { t: "Fecha", v: (c) => fecha(c.comp_fecha_compra) }, { t: "Proveedor", v: (c) => c.prov_nombre },
      { t: "Detalle", v: (c) => h("div", null, c.detalles.map((d) => h("div", null, `${cantidad(d.dcom_cantidad)} ${d.insu_unidad_medida} de ${d.insu_nombre}`))) },
      { t: "Total", num: true, v: (c) => dinero(c.comp_total_compra) }, { t: "Estado", v: (c) => chip(c.comp_estado) },
      { t: "", v: (c) => h("div", { class: "acciones" },
        boton("Historial", () => intentar(() => historial("compras", c.comp_id, `compra #${c.comp_id}`)), "chico"),
        c.comp_estado !== S.E.COMPRA_ANULADA ? boton("Anular", () => anular(c), "chico peligro") : null) },
    ],
  });
  await lista.cargar();
  cont.append(encabezado("Compras", boton("Registrar compra", nueva, "primario")), lista.nodo);
=======
  const accion = (c, verbo, ruta, pregunta) => boton(verbo, () => confirmar(pregunta, async () => { await api(`compras/${c.comp_id}/${ruta}`, {}); avisar("Compra actualizada."); recargar(); }, verbo), "chico" + (ruta === "anular" ? " peligro" : ""));
  const { buscar, zona } = conBuscador([
    { t: "N.º", v: (c) => c.comp_id }, { t: "Fecha", v: (c) => fecha(c.comp_fecha_compra) }, { t: "Proveedor", v: (c) => c.prov_nombre },
    { t: "Detalle", v: (c) => h("div", null, c.detalles.map((d) => h("div", null, `${cantidad(d.dcom_cantidad)} ${d.insu_unidad_medida} de ${d.insu_nombre}`))) },
    { t: "Total", num: true, v: (c) => dinero(c.comp_total_compra) }, { t: "Estado", v: (c) => chip(c.comp_estado) },
    { t: "", v: (c) => h("div", { class: "acciones" },
      c.comp_estado !== S.E.COMPRA_ANULADA ? accion(c, "Anular", "anular", `¿Anular la compra #${c.comp_id}? Se sacará del inventario lo que entró.`) : null) },
  ], lista, "Todavía no hay compras.");
  cont.append(encabezado("Compras", buscar, boton("Registrar compra", nueva, "primario")), zona);
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
}

let rango = {};
function descargarCsv(nombre, filas) {
  // Evita que una celda de texto se ejecute como fórmula al abrir el archivo en Excel.
  const celda = (v) => `"${String(v).replace(/^[=+\-@]/, "'$&").replaceAll('"', '""')}"`;
  const texto = [Object.keys(filas[0]), ...filas.map(Object.values)].map((f) => f.map(celda).join(";")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿" + texto], { type: "text/csv" }));
  h("a", { href: url, download: nombre + ".csv" }).click();
  URL.revokeObjectURL(url);
}

export async function reportes(cont, recargar) {
  const r = await api("reportes?" + new URLSearchParams(rango));
  const desde = h("input", { type: "date", value: r.desde, "aria-label": "Desde" });
  const hasta = h("input", { type: "date", value: r.hasta, "aria-label": "Hasta" });
  const total = r.por_dia.reduce((s, d) => s + d.total, 0);
  const num = r.por_dia.reduce((s, d) => s + d.ventas, 0);
  const maximo = Math.max(1, ...r.por_dia.map((d) => d.total));
  const seccion = (titulo, clave, columnas, filas) => [
    h("div", { class: "encabezado", style: "margin:22px 0 10px" }, h("h2", null, titulo),
      filas.length ? boton("Exportar CSV", () => descargarCsv(clave, filas), "chico") : null),
    tabla(columnas, filas, "Sin datos en este periodo.")];
  cont.append(encabezado("Reportes", desde, hasta, boton("Consultar", () => { rango = { desde: desde.value, hasta: hasta.value }; recargar(); }, "primario")),
    h("div", { class: "rejilla" }, tarjeta("Ventas del periodo", dinero(total), `${num} venta(s)`),
      tarjeta("Promedio por venta", dinero(num ? total / num : 0)), tarjeta("Compras recibidas", dinero(r.compras))),
    ...seccion("Ventas por día", "ventas_por_dia", [
      { t: "Día", v: (d) => fecha(d.dia) }, { t: "Ventas", num: true, v: (d) => d.ventas },
      { t: "Total", num: true, v: (d) => dinero(d.total) },
      { t: "", v: (d) => h("div", { class: "barra", style: `width:${(d.total / maximo) * 100}%` }) }], r.por_dia),
    ...seccion("Productos más vendidos", "productos", [
      { t: "Producto", v: (p) => p.producto }, { t: "Unidades", num: true, v: (p) => p.unidades }, { t: "Total", num: true, v: (p) => dinero(p.total) }], r.productos),
    ...seccion("Recaudo por método de pago", "metodos_de_pago", [
      { t: "Método", v: (m) => m.metodo }, { t: "Total", num: true, v: (m) => dinero(m.total) }], r.metodos));
}
