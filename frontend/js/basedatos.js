// Pantalla «Base de datos» (administrador): muestra y deja probar cada tema de la asignatura
// usando los objetos REALES de la base: tablas, funciones, procedimientos, transacciones,
// triggers, auditoría, índices y respaldos.
import { S, api, h, dinero, cantidad, fechaHora, chip, boton, tabla, encabezado, campo, dialogo, intentar, avisar } from "./ui.js";

let pestanaActual = "resumen";

const num = (n) => Number(n ?? 0).toLocaleString("es-CO");
const codigo = (texto) => h("pre", { class: "codigo" }, texto);
const kb = (b) => (b < 1024 ? b + " B" : b < 1048576 ? (b / 1024).toFixed(1) + " KB" : (b / 1048576).toFixed(1) + " MB");

// Cada pestaña abre con una analogía y después la definición formal.
const intro = (titulo, analogia, formal, dondeEnApp) => h("div", { class: "tarjeta intro" },
  h("h2", null, titulo),
  h("p", null, h("b", null, "Piénsalo así: "), analogia),
  h("p", null, h("b", null, "Definición: "), formal),
  dondeEnApp ? h("p", { class: "donde" }, h("b", null, "En esta aplicación: "), dondeEnApp) : null);

function pasosVista(pasos) {
  return h("ol", { class: "pasos" }, pasos.map((p) => h("li", { class: "paso " + (p.tipo || "sql") },
    h("code", null, p.sql),
    p.nota ? h("div", { class: "nota" }, p.nota) : null,
    p.resultado ? h("div", { class: "resultado" }, "→ " + p.resultado) : null,
    p.plan ? planVista(p.plan) : null)));
}

const planVista = (p) => h("div", null,
  h("div", { class: "suave" }, `${p.ms ?? "?"} ms · ${p.usa_indice ? "usa índice" : "recorre toda la tabla"}`), codigo(p.plan.join("\n")));

function formulario(r, ej, alEjecutar, textoBoton) {
  const entradas = r.parametros.map((p) => h("label", { class: "campo" }, `${p.nombre} (${p.tipo})`,
    h("input", { "data-n": p.nombre, placeholder: p.tipo === "character varying" ? "texto" : "número", autocomplete: "off" })));
  const rellenar = () => {
    const mapa = { p_clie_id: ej.clie_id, p_usua_id: ej.usua_id, p_caja_id: ej.caja_id, p_prod_id: ej.prod_id, p_insu_id: ej.insu_id,
      p_vent_id: ej.vent_id, p_meto_id: ej.meto_id, p_cate_id: ej.cate_id, p_cantidad: 1, p_cantidad_adicional: 10, p_monto: 1000,
      p_precio: 6500, p_nombre: "Helado de prueba", p_sabor: "Vainilla" };
    entradas.forEach((l) => { const i = l.querySelector("input"); if (mapa[i.dataset.n] != null) i.value = mapa[i.dataset.n]; });
  };
  if (ej) rellenar();
  const valores = () => entradas.map((l) => l.querySelector("input").value);
  return { nodo: h("div", { class: "form-prueba" }, h("div", { class: "rejilla-campos" }, entradas),
    h("div", { class: "acciones" }, ej ? boton("Datos de ejemplo", rellenar, "chico") : null,
      boton(textoBoton, () => alEjecutar(valores()), "primario chico"))), valores };
}

/* ------------------------------------------------------------------ Resumen */
async function pestanaResumen(zona, ir) {
  const r = await api("bd/resumen");
  const tarj = (t, v, n) => h("div", { class: "tarjeta" }, h("div", { class: "suave" }, t), h("div", { class: "cifra" }, v), h("div", { class: "suave" }, n || ""));
  zona.append(
    h("p", { class: "suave" }, `${r.version.split(",")[0]} · base «${r.base}» · ${r.tamano}`),
    h("div", { class: "rejilla" },
      tarj("Tablas", r.tablas, `+ ${r.tablas_auditoria} de auditoría · ${r.vistas} vistas`),
      tarj("Restricciones", r.claves_primarias + r.claves_foraneas + r.unicas + r.checks, `${r.claves_primarias} PK · ${r.claves_foraneas} FK · ${r.unicas} UNIQUE · ${r.checks} CHECK`),
      tarj("Lógica en la base", r.funciones + r.procedimientos + r.triggers, `${r.funciones} funciones · ${r.procedimientos} procedimientos · ${r.triggers} triggers`)),
    h("h2", { style: "margin:8px 0 10px" }, "Los ocho temas y dónde se ven"),
    tabla([
      { t: "Tema", v: (f) => h("b", null, f[0]) },
      { t: "En la base de datos", v: (f) => f[1] },
      { t: "Cómo lo usa la aplicación", v: (f) => f[2] },
      { t: "", v: (f) => boton("Probar", () => ir(f[3]), "chico") },
    ], [
      ["Tablas, relaciones y restricciones", `${r.tablas} tablas, ${r.claves_foraneas} claves foráneas, ${r.checks} CHECK, ${r.unicas} UNIQUE`,
        "Los formularios validan y, si algo viola una restricción, la base lo rechaza y la app muestra el motivo.", "estructura"],
      ["Funciones", `${r.funciones} funciones`, "Inicio muestra fn_total_ventas_registradas(); el comprobante compara fn_valor_total_venta_productos() con fn_total_pagos_venta().", "funciones"],
      ["Procedimientos almacenados", `${r.procedimientos} procedimientos`, "Cobrar llama a sp_registrar_pago; Anular venta llama a sp_anular_venta.", "procedimientos"],
      ["COMMIT y ROLLBACK", "Transacciones ACID", "Cada venta, compra o anulación es una sola transacción: si algo falla se deshace todo. El laboratorio lo muestra paso a paso.", "transacciones"],
      ["Triggers", `${r.triggers} triggers (${r.funciones_trigger} funciones de trigger)`, "Vender, comprar o ajustar inventario dispara el descuento de stock, los totales y la auditoría sin código extra en la app.", "triggers"],
      ["Tablas de auditoría", `${r.tablas_auditoria} tablas aud_*`, "Cada cambio guarda quién (usuario de la app), cuándo y los valores anteriores y nuevos.", "auditoria"],
      ["Índices y optimización", `${r.indices} índices`, "Las consultas de ventas, pagos e inventario los usan. Aquí se comparan planes con EXPLAIN ANALYZE.", "indices"],
      ["Respaldo y restauración", `${r.respaldos} respaldo(s) en la carpeta respaldos`, "Crea y restaura copias con pg_dump y pg_restore desde la app.", "respaldo"],
    ]),
    h("div", { class: "tarjeta", style: "margin-top:16px" },
      h("b", null, "Objetos adicionales de la aplicación: "), h("span", { class: "chip " + (r.mejoras ? "ok" : "aviso") }, r.mejoras ? "Instalados" : "Faltan"),
      h("p", { class: "suave" }, "Incluyen la auditoría con el usuario real, la corrección de sp_registrar_venta (duplicaba total y stock porque los triggers ya lo hacen) y los procedimientos sp_registrar_pago y sp_anular_venta (archivo database/mejoras.sql)."),
      r.mejoras ? null : boton("Instalar ahora", () => intentar(async () => { await api("bd/mejoras", {}); S.recargarBd(); }, "Instalados."), "primario chico")));
}

/* ----------------------------------------------------- Tablas y restricciones */
async function pestanaEstructura(zona) {
  const est = await api("bd/estructura");
  const detalle = h("div");
  const sel = h("select", { "aria-label": "Tabla" }, est.tablas.map((t) => h("option", { value: t.nombre }, `${t.nombre} (${num(t.filas)} filas)`)));
  const color = { "PRIMARY KEY": "ok", "FOREIGN KEY": "aviso", UNIQUE: "", CHECK: "mal" };
  const mostrar = () => {
    const t = est.tablas.find((x) => x.nombre === sel.value);
    detalle.replaceChildren(
      h("h3", null, "Columnas"),
      tabla([
        { t: "Columna", v: (c) => h("b", null, c.nombre) }, { t: "Tipo", v: (c) => c.tipo },
        { t: "Obligatoria", v: (c) => (c.obligatoria ? "Sí" : "No") },
        { t: "Valor por defecto / calculado", v: (c) => c.generada ? "Calculada: " + c.expresion : c.identidad ? "Identidad (autonumérica)" : c.defecto || "—" },
      ], t.columnas),
      h("h3", { style: "margin-top:16px" }, "Restricciones de integridad"),
      tabla([
        { t: "Tipo", v: (r) => h("span", { class: "chip " + (color[r.tipo] || "") }, r.tipo) },
        { t: "Nombre", v: (r) => r.nombre }, { t: "Regla", v: (r) => h("code", null, r.definicion) },
      ], t.restricciones, "Sin restricciones."));
  };
  sel.onchange = mostrar;
  const vistas = h("div");
  zona.append(
    intro("Tablas, relaciones y restricciones",
      "Una tabla es una hoja de cálculo con reglas: cada fila necesita un número de cédula único (clave primaria), cada venta debe apuntar a un cliente que exista (clave foránea) y un precio no puede ser negativo (CHECK).",
      "Las restricciones de integridad son reglas declaradas en el esquema (PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK) que PostgreSQL hace cumplir siempre, sin importar desde qué programa se escriba.",
      "Si en Vender intentas algo que viole una regla, el mensaje que ves viene de la restricción correspondiente."),
    h("div", { class: "encabezado" }, h("h2", null, "Explorador de tablas"), h("div", { class: "acciones" }, sel)),
    detalle,
    h("h2", { style: "margin:22px 0 10px" }, `Relaciones entre tablas (${est.relaciones.length} claves foráneas)`),
    tabla([{ t: "Tabla", v: (r) => r.tabla }, { t: "Referencia a", v: (r) => r.referencia }, { t: "Definición", v: (r) => h("code", null, r.definicion) }], est.relaciones),
    h("h2", { style: "margin:22px 0 10px" }, "Vistas"),
    tabla([
      { t: "Vista", v: (v) => h("b", null, v.nombre) },
      { t: "Consulta", v: (v) => h("code", null, v.definicion.replace(/\s+/g, " ").trim()) },
      { t: "", v: (v) => boton("Ver datos", () => intentar(async () => {
        const d = await api("bd/vista?nombre=" + v.nombre);
        vistas.replaceChildren(h("h3", null, v.nombre), tabla(d.columnas.map((c) => ({ t: c, v: (f) => String(f[c] ?? "—") })), d.filas));
      }), "chico") },
    ], est.vistas), vistas);
  mostrar();
}

/* ------------------------------------------------------------------ Funciones */
async function pestanaFunciones(zona) {
  const [rutinas, ej] = await Promise.all([api("bd/rutinas"), api("bd/ejemplos")]);
  zona.append(intro("Funciones",
    "Una función es como la fórmula de una hoja de cálculo: le das datos, hace el cálculo siempre igual y te devuelve un valor, sin cambiar nada.",
    "Una función (CREATE FUNCTION) recibe parámetros y devuelve un resultado que se puede usar dentro de un SELECT. Aquí se llaman desde SQL con SELECT fn_xxx(...).",
    "Inicio usa fn_total_ventas_registradas(); el comprobante de venta usa fn_valor_total_venta_productos() y fn_total_pagos_venta(); sp_registrar_pago las usa para no aceptar pagos de más."));
  for (const r of rutinas.filter((x) => x.categoria === "funcion")) {
    const salida = h("div");
    const f = formulario(r, ej, (args) => intentar(async () => {
      const d = await api("bd/funcion", { nombre: r.nombre, args });
      salida.replaceChildren(codigo(d.sql), h("div", { class: "resultado grande" }, "→ " + (typeof d.resultado === "number" ? num(d.resultado) : String(d.resultado)), h("span", { class: "suave" }, `  (${d.ms} ms)`)));
    }), "Ejecutar");
    zona.append(h("div", { class: "tarjeta rutina" },
      h("h3", null, `${r.nombre}(${r.argumentos})`), h("div", { class: "suave" }, "Devuelve " + r.retorna),
      f.nodo, salida, h("details", null, h("summary", null, "Ver código"), codigo(r.codigo))));
  }
}

/* ---------------------------------------------------------------- Procedimientos */
async function pestanaProcedimientos(zona) {
  const [rutinas, ej] = await Promise.all([api("bd/rutinas"), api("bd/ejemplos")]);
  zona.append(intro("Procedimientos almacenados",
    "Un procedimiento es una receta de cocina escrita en la base: «registrar venta» incluye validar, crear la venta, el detalle y descontar insumos, todo en un solo llamado.",
    "Un procedimiento almacenado (CREATE PROCEDURE) se ejecuta con CALL, puede modificar datos y agrupa varias sentencias. A diferencia de una función no devuelve un valor para usar en un SELECT.",
    "Cobrar llama a sp_registrar_pago por cada pago; Anular venta llama a sp_anular_venta. Aquí puedes probarlos y decidir si el resultado se guarda (COMMIT) o se deshace (ROLLBACK)."));
  if (!ej.caja_id) zona.append(h("div", { class: "error" }, "Para probar sp_registrar_venta abre tu caja primero (menú Caja)."));
  for (const r of rutinas.filter((x) => x.categoria === "procedimiento")) {
    const salida = h("div");
    const final = h("select", { "aria-label": "Cómo terminar" },
      h("option", { value: "ROLLBACK" }, "Probar sin guardar (ROLLBACK)"), h("option", { value: "COMMIT" }, "Guardar el resultado (COMMIT)"));
    const f = formulario(r, ej, (args) => intentar(async () => {
      const d = await api("bd/procedimiento", { nombre: r.nombre, args, final: final.value });
      salida.replaceChildren(codigo(d.sql),
        d.ok ? h("div", { class: "resultado" }, "Ejecutado sin errores. Dentro de la transacción cambió:") : h("div", { class: "error" }, "La base rechazó el llamado: " + d.error),
        d.ok ? tabla([{ t: "Qué", v: (x) => x.concepto }, { t: "Antes", num: true, v: (x) => num(x.antes) }, { t: "Dentro de la transacción", num: true, v: (x) => num(x.despues) }], d.efectos, "No cambió ningún contador.") : null,
        h("div", { class: "resultado" }, `Final: ${d.final}. ` + (d.despues.length ? "Cambios que quedaron guardados: " + d.despues.map((x) => `${x.concepto} ${num(x.antes)} → ${num(x.despues)}`).join(", ") : "No quedó ningún cambio en la base.")));
    }), "Ejecutar");
    f.nodo.querySelector(".acciones").prepend(final);
    zona.append(h("div", { class: "tarjeta rutina" }, h("h3", null, `${r.nombre}(${r.argumentos})`), f.nodo, salida,
      h("details", null, h("summary", null, "Ver código"), codigo(r.codigo))));
  }
  zona.append(h("p", { class: "suave" }, "Nota: sp_actualizar_inventario suma stock directamente en insumo, sin dejar un movimiento en el kardex; para movimientos con historial usa el módulo Inventario."));
}

/* ------------------------------------------------------------------ Transacciones */
async function pestanaTransacciones(zona) {
  const lab = await api("bd/laboratorio");
  zona.append(intro("Control de transacciones: COMMIT y ROLLBACK",
    "Es como transferir dinero entre dos cuentas: o se descuenta de una Y se suma a la otra, o no pasa nada. Nunca queda a medias. COMMIT es «firmar» el cambio; ROLLBACK es «romper el borrador».",
    "Una transacción agrupa sentencias bajo las propiedades ACID. COMMIT confirma todo de forma permanente; ROLLBACK lo deshace; SAVEPOINT marca un punto al que se puede volver sin perder lo anterior. Si una sentencia falla, PostgreSQL aborta toda la transacción.",
    "Cada venta, compra, pedido o anulación se ejecuta en una sola transacción (COMMIT si todo sale bien, ROLLBACK si falla). Aquí lo ves paso a paso."));
  const final = (nombre) => h("select", { name: nombre, "aria-label": "Cómo terminar" },
    h("option", { value: "ROLLBACK" }, "Terminar con ROLLBACK (deshacer)"), h("option", { value: "COMMIT" }, "Terminar con COMMIT (guardar)"));
  const insumos = lab.insumos.map((i) => h("option", { value: i.insu_id }, `${i.insu_nombre} (${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida})`));
  const productos = lab.productos.map((p) => h("option", { value: p.prod_id, "data-disp": p.disponibles }, `${p.prod_nombre} (alcanza para ${p.disponibles})`));

  const tarjeta = (titulo, texto, controles, escenario, params) => {
    const salida = h("div");
    const fin = final();
    zona.append(h("div", { class: "tarjeta rutina" }, h("h3", null, titulo), h("p", null, texto),
      h("div", { class: "rejilla-campos" }, controles), h("div", { class: "acciones" }, fin,
        boton("Ejecutar escenario", () => intentar(async () => {
          const r = await api("bd/transaccion", { escenario, final: fin.value, params: params() });
          salida.replaceChildren(pasosVista(r.pasos),
            r.error ? h("div", { class: "error" }, "Error de la base: " + r.error) : null,
            r.etiqueta ? h("div", { class: "veredicto" }, h("b", null, r.etiqueta + ": "), r.visible) : null);
        }), "primario chico")), salida));
  };

  const a = { insu: h("select", null, insumos), cant: h("input", { type: "number", value: 25, step: "0.001", min: 0 }), tipo: h("select", null,
    [S.E.MOV_AJUSTE_MAS, S.E.MOV_AJUSTE_MENOS, S.E.MOV_MERMA].map((t) => h("option", { value: t }, t))) };
  tarjeta("1 · Un trigger cambia el stock… y ROLLBACK lo devuelve",
    "Se inserta un movimiento de inventario. El trigger actualiza el stock dentro de la transacción; según cómo termines, el cambio se guarda o desaparece.",
    [h("label", { class: "campo" }, "Insumo", a.insu), h("label", { class: "campo" }, "Cantidad", a.cant), h("label", { class: "campo" }, "Tipo", a.tipo)],
    "ajuste", () => ({ insu_id: a.insu.value, cantidad: a.cant.value, tipo: a.tipo.value }));

  const v = { prod: h("select", null, productos), cant: h("input", { type: "number", min: 1, step: 1, value: 1 }) };
  const sugerir = () => { const o = v.prod.selectedOptions[0]; if (o) v.cant.value = Number(o.dataset.disp) + 5; };
  v.prod.onchange = sugerir; sugerir();
  tarjeta("2 · Una venta sin stock suficiente falla completa",
    "Se intenta vender más de lo que alcanza. El trigger lanza una excepción, PostgreSQL deshace la transacción y la venta no existe ni siquiera a medias. Baja la cantidad para ver una venta válida y terminar con COMMIT o ROLLBACK."
    + (lab.caja_abierta ? "" : " (Necesitas tu caja abierta para esta prueba.)"),
    [h("label", { class: "campo" }, "Producto", v.prod), h("label", { class: "campo" }, "Cantidad", v.cant)],
    "venta", () => ({ prod_id: v.prod.value, cantidad: v.cant.value }));

  const s = { insu: h("select", null, insumos.map((o) => o.cloneNode(true))), cant: h("input", { type: "number", value: 5, step: "0.001", min: 0 }) };
  tarjeta("3 · SAVEPOINT: deshacer solo una parte",
    "Una compra de dos líneas donde la segunda es inválida. Con un SAVEPOINT se deshace solo esa línea y la compra con la primera sigue su camino hasta el COMMIT o ROLLBACK final.",
    [h("label", { class: "campo" }, "Insumo de la línea 1", s.insu), h("label", { class: "campo" }, "Cantidad", s.cant)],
    "savepoint", () => ({ insu_id: s.insu.value, cantidad: s.cant.value }));
}

/* --------------------------------------------------------------------- Triggers */
async function pestanaTriggers(zona) {
  const lista = await api("bd/triggers");
  let filtro = "negocio";
  const cont = h("div");
  const pintar = () => cont.replaceChildren(tabla([
    { t: "Trigger", v: (t) => h("b", null, t.nombre) }, { t: "Tabla", v: (t) => t.tabla },
    { t: "Cuándo", v: (t) => `${t.momento} ${t.eventos.join(" / ")}${t.por_fila ? " · por fila" : ""}` },
    { t: "Función", v: (t) => t.funcion },
    { t: "Código", v: (t) => h("details", null, h("summary", null, "Ver"), codigo(t.codigo)) },
  ], lista.filter((t) => filtro === "todos" || t.categoria === filtro)));
  const filtros = h("div", { class: "pestanas" }, [["negocio", "Lógica de negocio"], ["auditoría", "Auditoría"], ["todos", "Todos"]].map(([k, t]) =>
    h("button", { class: "btn" + (k === filtro ? " activo" : ""), onclick: (e) => { filtro = k; filtros.querySelectorAll("button").forEach((b) => b.classList.remove("activo")); e.target.classList.add("activo"); pintar(); } }, t)));
  zona.append(intro("Disparadores (triggers)",
    "Un trigger es como el sensor de una puerta automática: nadie lo llama, se activa solo cuando alguien pasa. Aquí, cuando alguien inserta una venta, se descuentan los insumos sin que la aplicación lo pida.",
    "Un trigger asocia una función a un evento (INSERT, UPDATE, DELETE) de una tabla, BEFORE o AFTER, por fila o por sentencia. Ejecuta la lógica dentro de la misma transacción que el evento.",
    "Es lo que hace funcionar Vender, Compras e Inventario: la aplicación solo inserta filas y los triggers hacen el resto."),
    h("div", { class: "tarjeta" }, h("h3", null, "Cadena que se dispara al vender"),
      codigo("INSERT detalle_venta\n  └─ tg_dven_salida_insumos   → INSERT movimiento_inventario (una salida por insumo de la receta) y suma el subtotal al total de la venta\n       └─ tg_minv_actualiza_stock → UPDATE insumo.insu_stock_actual (si no alcanza: RAISE EXCEPTION y ROLLBACK)\n            └─ trg_aud_*          → INSERT en las tablas aud_* (quién, cuándo, valores antes y después)\n\nINSERT detalle_compra  → tg_dcom_entrada_insumo → movimiento «Entrada» → stock + último costo + total de la compra\nINSERT detalle_pedido_pendiente → tg_dppe_total → total estimado del pedido")),
    filtros, cont);
  pintar();
}

/* --------------------------------------------------------------------- Auditoría */
async function pestanaAuditoria(zona) {
  const resumen = await api("bd/auditoria");
  const filas = h("div");
  const ver = async (t, f = {}) => {
    const q = new URLSearchParams({ tabla: t, ...f });
    const d = await api("bd/auditoria-filas?" + q);
    const op = { I: "Insertó", U: "Modificó", D: "Eliminó" };
    filas.replaceChildren(h("h3", { style: "margin:18px 0 8px" }, `${t} (últimos ${d.filas.length})`),
      h("div", { class: "acciones", style: "margin-bottom:10px" },
        h("select", { id: "f-op", "aria-label": "Operación" }, h("option", { value: "" }, "Todas las operaciones"), ["I", "U", "D"].map((o) => h("option", { value: o, selected: f.operacion === o }, op[o]))),
        h("input", { id: "f-usuario", placeholder: "Usuario", value: f.usuario || "" }),
        h("input", { id: "f-id", placeholder: "Id de la fila", type: "number", value: f.id || "" }),
        boton("Filtrar", () => intentar(() => ver(t, Object.fromEntries([["operacion", document.getElementById("f-op").value], ["usuario", document.getElementById("f-usuario").value], ["id", document.getElementById("f-id").value]].filter(([, v]) => v)))), "chico")),
      tabla(d.columnas.map((c) => ({ t: c, v: (x) => c === "operacion" ? op[x[c]] : c.startsWith("fecha") ? fechaHora(x[c]) : String(x[c] ?? "—") })), d.filas, "No hay registros con ese filtro."));
  };
  zona.append(intro("Tablas de auditoría",
    "Es la caja negra de un avión o el libro de firmas de una oficina: cada vez que alguien cambia algo queda anotado quién fue, cuándo y qué valores había antes.",
    "Una tabla de auditoría (aud_*) guarda una copia de cada fila afectada junto con la operación (I, U, D), la fecha y el usuario. La llenan triggers, así que nadie puede olvidarse de registrar el cambio.",
    "Las ventas, pagos, inventario y demás cambios hechos desde la app quedan con el nombre del usuario que inició sesión (gracias a database/mejoras.sql)."),
    tabla([
      { t: "Tabla", v: (r) => h("b", null, r.tabla) }, { t: "Registros", num: true, v: (r) => num(r.total) },
      { t: "Inserciones", num: true, v: (r) => num(r.inserciones) }, { t: "Modificaciones", num: true, v: (r) => num(r.actualizaciones) },
      { t: "Eliminaciones", num: true, v: (r) => num(r.eliminaciones) }, { t: "Última", v: (r) => fechaHora(r.ultima) },
      { t: "", v: (r) => boton("Ver", () => intentar(() => ver(r.tabla)), "chico") },
    ], resumen), filas);
}

/* ------------------------------------------------------------------------ Índices */
async function pestanaIndices(zona) {
  const [indices, consultas] = await Promise.all([api("bd/indices"), api("bd/consultas")]);
  const comparacion = h("div"), demo = h("div");
  const sql = h("textarea", { rows: 3, placeholder: "SELECT … (solo lectura)", "aria-label": "Consulta propia" });
  const sel = h("select", { "aria-label": "Consulta de ejemplo" }, h("option", { value: "" }, "— Elige una consulta de ejemplo —"),
    consultas.map((c) => h("option", { value: c.id }, c.titulo)));
  sel.onchange = () => { const c = consultas.find((x) => x.id === sel.value); if (c) sql.value = c.sql; };
  const comparar = () => intentar(async () => {
    const c = consultas.find((x) => x.id === sel.value);
    const d = await api("bd/explain", c && sql.value === c.sql ? { id: c.id } : { sql: sql.value });
    const x = d.sin_indices.ms / d.con_indices.ms;
    comparacion.replaceChildren(
      h("div", { class: "veredicto" }, c && sql.value === c.sql ? `Índice esperado: ${c.indice}. ` : "", `Con índices: ${d.con_indices.ms} ms · sin índices: ${d.sin_indices.ms} ms` + (isFinite(x) && x > 1.2 ? ` (${x.toFixed(1)} veces más lento sin índice)` : " (en tablas pequeñas PostgreSQL puede preferir recorrer la tabla)")),
      h("div", { class: "dos" }, h("div", null, h("h3", null, "Plan normal"), planVista(d.con_indices)), h("div", null, h("h3", null, "Forzando a no usar índices"), planVista(d.sin_indices))));
  });
  const probar = (final) => intentar(async () => {
    const d = await api("bd/indice-demo", { final });
    demo.replaceChildren(pasosVista(d.pasos), h("div", { class: "veredicto" }, `Sin índice: ${d.antes.ms} ms → con índice: ${d.despues.ms} ms. `, d.indice_existe ? "El índice quedó creado (abre de nuevo la pestaña para verlo en la lista)." : "El índice se deshizo con ROLLBACK."));
  });
  zona.append(intro("Índices y optimización de consultas",
    "Un índice es el índice alfabético de un libro: para encontrar «helado de fresa» no lees las 500 páginas, vas directo a la página. A cambio, el libro ocupa más y hay que mantener ese índice al día.",
    "Un índice es una estructura (normalmente un árbol B) que permite localizar filas por una o varias columnas sin recorrer toda la tabla. EXPLAIN ANALYZE muestra el plan que elige el optimizador y el tiempo real de ejecución.",
    "Las consultas de ventas por fecha, pagos de una venta, movimientos de un insumo y clientes por correo se apoyan en estos índices."),
    h("h2", { style: "margin:8px 0 10px" }, "Plan de ejecución: con índices vs. sin índices"),
    h("div", { class: "tarjeta filas" }, sel, sql, h("div", null, boton("Comparar con EXPLAIN ANALYZE", comparar, "primario chico")), comparacion),
    h("h2", { style: "margin:22px 0 10px" }, "Índice temporal en aud_venta"),
    h("div", { class: "tarjeta filas" }, h("p", null, "aud_venta no tiene índice por vent_id: buscar el historial de una venta recorre toda la tabla. Se crea el índice, se compara y se termina con ROLLBACK (PostgreSQL permite deshacer hasta un CREATE INDEX) o con COMMIT para conservarlo."),
      h("div", { class: "acciones" }, boton("Probar y deshacer (ROLLBACK)", () => probar("ROLLBACK"), "primario chico"), boton("Probar y conservar (COMMIT)", () => probar("COMMIT"), "chico")), demo),
    h("h2", { style: "margin:22px 0 10px" }, `Índices existentes (${indices.length})`),
    tabla([
      { t: "Índice", v: (i) => h("b", null, i.nombre) }, { t: "Tabla", v: (i) => i.tabla },
      { t: "Tipo", v: (i) => i.primario ? chip("Primario") : i.unico ? h("span", { class: "chip" }, "Único") : "Normal" },
      { t: "Definición", v: (i) => h("code", null, i.definicion.replace(/^CREATE (UNIQUE )?INDEX \S+ ON public\./, "")) },
      { t: "Tamaño", num: true, v: (i) => i.tamano }, { t: "Usos", num: true, v: (i) => num(i.usos) },
      { t: "Aviso", v: (i) => i.repetido_de ? h("span", { class: "chip aviso" }, "Repite a " + i.repetido_de) : "" },
    ], indices));
}

/* ----------------------------------------------------------------------- Respaldo */
async function pestanaRespaldo(zona, ir) {
  const d = await api("bd/respaldos");
  const crear = (formato) => intentar(async () => {
    const r = await api("bd/respaldos/crear", { formato });
    avisar(`Respaldo creado: ${r.nombre} (${kb(r.bytes)}).`);
    ir("respaldo");
  });
  const restaurar = (a) => dialogo(`Restaurar ${a.nombre}`, [
    h("p", null, "Se reemplazarán TODOS los datos actuales por los del respaldo. Antes se crea automáticamente una copia de seguridad «antes_de_restaurar». Si algo falla, la base no cambia (la restauración corre en una sola transacción)."),
    campo({ n: "confirmar", t: "Escribe RESTAURAR para confirmar", req: true }),
  ], async (v) => {
    const r = await api("bd/respaldos/restaurar", { archivo: a.nombre, confirmar: v.confirmar });
    avisar(`Base restaurada. Copia previa: ${r.copia_de_seguridad}.`);
    ir("respaldo");
  }, { textoGuardar: "Restaurar" });
  zona.append(intro("Respaldo y restauración",
    "Es una fotografía completa de la heladería en un instante: si mañana alguien borra por error las ventas, vuelves a la foto de ayer.",
    "Un respaldo lógico (pg_dump) exporta esquema y datos a un archivo; la restauración (pg_restore o psql) los reconstruye. El formato personalizado (.backup) es comprimido; el SQL (.sql) es texto legible.",
    "Los archivos se guardan en la carpeta respaldos del proyecto. Puedes copiar ahí un .backup propio y restaurarlo desde esta lista."),
    h("div", { class: "tarjeta filas" },
      h("div", { class: "acciones" }, boton("Crear respaldo (.backup)", () => crear("custom"), "primario chico"), boton("Crear respaldo SQL (.sql)", () => crear("sql"), "chico")),
      h("div", { class: "suave" }, `Carpeta: ${d.carpeta}`),
      h("div", { class: "suave" }, d.pg_dump ? `Herramientas: ${d.pg_dump}` : "No encontré pg_dump. Instala PostgreSQL o escribe pg_bin = C:\\Program Files\\PostgreSQL\\16\\bin en config.ini.")),
    h("h2", { style: "margin:22px 0 10px" }, "Respaldos disponibles"),
    tabla([
      { t: "Archivo", v: (a) => h("b", null, a.nombre) }, { t: "Formato", v: (a) => a.formato },
      { t: "Tamaño", num: true, v: (a) => kb(a.bytes) }, { t: "Fecha", v: (a) => fechaHora(a.fecha) },
      { t: "", v: (a) => boton("Restaurar", () => restaurar(a), "chico peligro") },
    ], d.archivos, "Aún no hay respaldos. Crea el primero."));
}

/* ------------------------------------------------------------------------- Pantalla */
const PESTANAS = [
  ["resumen", "Resumen", pestanaResumen], ["estructura", "Tablas y restricciones", pestanaEstructura],
  ["funciones", "Funciones", pestanaFunciones], ["procedimientos", "Procedimientos", pestanaProcedimientos],
  ["transacciones", "Transacciones", pestanaTransacciones], ["triggers", "Triggers", pestanaTriggers],
  ["auditoria", "Auditoría", pestanaAuditoria], ["indices", "Índices", pestanaIndices], ["respaldo", "Respaldo", pestanaRespaldo],
];

export async function basedatos(cont, recargar) {
  S.recargarBd = recargar;
  const zona = h("div");
  const barra = h("div", { class: "pestanas" });
  const abrir = async (clave) => {
    pestanaActual = clave;
    barra.querySelectorAll("button").forEach((b) => b.classList.toggle("activo", b.dataset.k === clave));
    zona.replaceChildren();
    try { await PESTANAS.find((p) => p[0] === clave)[2](zona, abrir.bind(null)); }
    catch (e) { zona.replaceChildren(h("div", { class: "error" }, e.message)); }
  };
  PESTANAS.forEach(([k, t]) => barra.append(h("button", { type: "button", class: "btn", "data-k": k, onclick: () => abrir(k) }, t)));
  cont.append(encabezado("Base de datos"), barra, zona);
  await abrir(pestanaActual);
}
