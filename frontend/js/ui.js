// Utilidades compartidas: API, construcción segura del DOM, tablas y diálogos.
export const S = { token: sessionStorage.getItem("token"), usuario: null, modulos: [], admin: false, E: {}, negocio: "Heladería" };

export async function api(ruta, datos, metodo) {
  let r;
  try {
    r = await fetch("/api/" + ruta, {
      method: metodo || (datos ? "POST" : "GET"),
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + (S.token || "") },
      body: datos ? JSON.stringify(datos) : undefined,
    });
  } catch {
    throw new Error("No hay conexión con la aplicación. ¿Se cerró el programa?");
  }
  const cuerpo = await r.json();
  if (!r.ok) {
    if (r.status === 401 && ruta !== "login") { sessionStorage.clear(); location.reload(); }
    throw new Error(cuerpo.error);
  }
  return cuerpo;
}

// h("div", {class: "x", onclick: fn}, hijos...) — el texto nunca se interpreta como HTML.
export function h(etiqueta, props, ...hijos) {
  const el = document.createElement(etiqueta);
  const diferidas = {};
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") diferidas.value = v;
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...hijos.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  if ("value" in diferidas) el.value = diferidas.value; // después de crear las <option>
  return el;
}

const moneda = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 2, minimumFractionDigits: 0 });
export const dinero = (n) => moneda.format(n || 0);
export const cantidad = (n) => Number(n || 0).toLocaleString("es-CO", { maximumFractionDigits: 3 });
export const fechaHora = (t) => t ? new Date(t).toLocaleString("es-CO", { dateStyle: "short", timeStyle: "short" }) : "—";
export const fecha = (t) => t ? t.slice(0, 10).split("-").reverse().join("/") : "—";
export const redondear = (n) => Math.round(n * 100) / 100;

export function chip(valor) {
  const E = S.E;
  const ok = [E.ACTIVO, E.CAJA_ABIERTA, E.VENTA_COMPLETADA, E.COMPRA_COMPLETADA, E.PED_ENTREGADO, E.MOV_ENTRADA, E.MOV_AJUSTE_MAS];
  const mal = [E.VENTA_ANULADA, E.PED_CANCELADO, E.INACTIVO, E.COMPRA_ANULADA];
  const aviso = [E.PED_PENDIENTE, E.PED_PREPARACION, E.MOV_SALIDA, E.MOV_AJUSTE_MENOS, E.MOV_MERMA];
  const clase = ok.includes(valor) ? "ok" : mal.includes(valor) ? "mal" : aviso.includes(valor) ? "aviso" : "";
  return h("span", { class: "chip " + clase }, String(valor ?? "—").replace("_", " ").toLowerCase().replace("preparacion", "preparación").replace(/^./, (c) => c.toUpperCase()));
}

export function avisar(mensaje, mal) {
  const el = h("div", { class: mal ? "mal" : "" }, mensaje);
  document.getElementById("avisos").append(el);
  setTimeout(() => el.remove(), mal ? 7000 : 3500);
}

export const boton = (texto, onclick, clase = "") => h("button", { type: "button", class: "btn " + clase, onclick }, texto);

// Ejecuta una acción mostrando el error si falla.
export async function intentar(fn, exito) {
  try { await fn(); if (exito) avisar(exito); } catch (e) { avisar(e.message, true); }
}

// columnas: [{t: "Título", v: fila => contenido, num: true}]
export function tabla(columnas, filas, vacio = "Todavía no hay registros.") {
  if (!filas.length) return h("div", { class: "tabla vacio" }, vacio);
  const clase = (c) => (c.num ? "num" : null);
  return h("div", { class: "tabla" }, h("table", null,
    h("thead", null, h("tr", null, columnas.map((c) => h("th", { class: clase(c) }, c.t)))),
    h("tbody", null, filas.map((f) => h("tr", null, columnas.map((c) => h("td", { class: clase(c) }, c.v(f) ?? "—")))))));
}

export const encabezado = (titulo, ...acciones) => h("div", { class: "encabezado" }, h("h1", null, titulo), h("div", { class: "acciones" }, acciones));

// Tabla con buscador sobre todos los valores de cada fila.
export function conBuscador(columnas, filas, vacio) {
  const zona = h("div", null, tabla(columnas, filas, vacio));
  const buscar = h("input", { type: "search", placeholder: "Buscar…", "aria-label": "Buscar", oninput: () => {
    const q = buscar.value.toLowerCase();
    zona.replaceChildren(tabla(columnas, filas.filter((f) => Object.values(f).join(" ").toLowerCase().includes(q)), q ? "Nada coincide con la búsqueda." : vacio));
  } });
  return { buscar, zona };
}

export function campo(c, valor) {
  let control;
  const comun = { name: c.n, required: c.req, maxlength: c.max };
  if (c.opciones) control = h("select", { ...comun, value: valor ?? c.defecto ?? "" },
    h("option", { value: "" }, c.vacio || "Seleccionar…"),
    c.opciones.map(([v, t]) => h("option", { value: v }, t)));
  else if (c.tipo === "area") control = h("textarea", { ...comun, value: valor ?? "" });
  else control = h("input", { ...comun, type: c.tipo || "text", step: c.paso, min: c.min, value: valor ?? c.defecto ?? "" });
  return h("label", { class: "campo" }, c.t + (c.req ? " *" : ""), control);
}

export const leer = (form) => Object.fromEntries(new FormData(form));

// Diálogo modal. alGuardar(datos) puede lanzar un Error: se muestra y no se cierra.
export function dialogo(titulo, contenido, alGuardar, { textoGuardar = "Guardar", ancho = false, extra = [] } = {}) {
  const error = h("div", { class: "error", role: "alert" });
  const guardar = alGuardar && h("button", { class: "btn primario" }, textoGuardar);
  const d = h("dialog", { class: ancho ? "ancho" : "", onclose: () => d.remove() });
  const form = h("form", { onsubmit: async (ev) => {
    ev.preventDefault();
    error.textContent = "";
    guardar.disabled = true;
    try { await alGuardar(leer(form)); d.close(); }
    catch (e) { error.textContent = e.message; guardar.disabled = false; }
  } }, h("h2", null, titulo), contenido, error,
    h("div", { class: "pie-dialogo" }, extra, boton(alGuardar ? "Cancelar" : "Cerrar", () => d.close()), guardar));
  d.append(form);
  document.body.append(d);
  d.showModal();
  return d;
}

export const confirmar = (mensaje, accion, texto = "Confirmar") => dialogo(mensaje, null, accion, { textoGuardar: texto });

// Lista editable de filas (receta, compra). Devuelve el nodo y una función que lee los valores.
export function filasEditables(columnas, iniciales, textoAgregar, clase = "", alCambiar = () => {}) {
  const zona = h("div", { class: "filas" });
  const agregar = (datos = {}) => {
    const fila = h("div", { class: "fila " + clase, oninput: () => alCambiar() },
      columnas.map((c) => c.opciones
        ? h("select", { "data-n": c.n, required: true, "aria-label": c.t, value: datos[c.n] ?? "" }, h("option", { value: "" }, c.t), c.opciones.map(([v, t]) => h("option", { value: v }, t)))
        : h("input", { "data-n": c.n, type: "number", step: c.paso, min: 0, required: true, placeholder: c.t, "aria-label": c.t, value: datos[c.n] ?? "" })),
      boton("Quitar", () => { fila.remove(); alCambiar(); }, "chico peligro"));
    zona.append(fila);
  };
  iniciales.forEach(agregar);
  const leerFilas = () => [...zona.children].map((f) => Object.fromEntries([...f.querySelectorAll("[data-n]")].map((i) => [i.dataset.n, i.value])));
  return { nodo: h("div", { class: "filas" }, zona, h("div", null, boton(textoAgregar, () => agregar(), "chico"))), leer: leerFilas, agregar };
}


// ---------------------------------------------------------------------------------------------
// Auditoría: cada cambio queda en una tabla aud_* (triggers de la base de datos).
// ---------------------------------------------------------------------------------------------
const OPERACION = { I: "Creó", U: "Modificó", D: "Eliminó" };

// Texto para añadir al aviso de «Guardado»: la respuesta trae la última fila de auditoría del registro.
export const marca = (r) => r?.auditoria ? ` Auditoría: ${OPERACION[r.auditoria.operacion].toLowerCase()} · ${r.auditoria.tabla} · ${r.auditoria.usuario}.` : "";

const nombreCampo = (c) => c.split("_").slice(1).join(" ");
function valorAud(v) {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "string" && /^\d{4}-\d\d-\d\dT/.test(v)) return fechaHora(v);
  if (typeof v === "string" && /^\d{4}-\d\d-\d\d$/.test(v)) return fecha(v);
  if (typeof v === "number") return cantidad(v);
  return String(v);
}

export async function historial(entidad, id, titulo) {
  const r = await api(`historial?entidad=${encodeURIComponent(entidad)}&id=${id}`);
  const eventos = r.eventos.map((e) => h("div", { class: "evento " + e.operacion },
    h("div", { class: "evento-cab" },
      h("span", { class: "chip " + (e.operacion === "I" ? "ok" : e.operacion === "D" ? "mal" : "aviso") }, OPERACION[e.operacion]),
      h("b", null, e.etiqueta + (e.tabla !== r.tabla ? " #" + e.registro : "")),
      h("span", { class: "suave" }, `${fechaHora(e.fecha)} · ${e.usuario}`)),
    e.operacion === "U"
      ? (e.cambios.length ? h("ul", null, e.cambios.map((c) => h("li", null, h("b", null, nombreCampo(c.campo) + ": "), `${valorAud(c.antes)} → ${valorAud(c.despues)}`)))
        : h("div", { class: "suave" }, "Se guardó sin cambiar ningún dato."))
      : h("div", { class: "suave" }, Object.entries(e.datos).slice(0, 8).map(([k, v]) => `${nombreCampo(k)}: ${valorAud(v)}`).join(" · "))));
  dialogo(`Historial · ${titulo}`, h("div", { class: "filas historial" },
    h("p", { class: "suave" }, `Cada creación, cambio o eliminación queda guardado por un trigger en la tabla ${r.tabla} (y en las de sus detalles), con la fecha y el usuario.`),
    eventos.length ? eventos : h("div", { class: "suave" }, "Este registro no tiene movimientos de auditoría.")), null, { ancho: true });
}

export const botonHistorial = (entidad, id, titulo) => boton("Historial", () => intentar(() => historial(entidad, id, titulo)), "chico");

// ---------------------------------------------------------------------------------------------
// Búsqueda de clientes (la base tiene miles: se busca por texto en vez de cargarlos todos).
// ---------------------------------------------------------------------------------------------
export function selectorCliente(textoVacio = "Mostrador (sin cliente)") {
  const sel = h("select", null, h("option", { value: "" }, textoVacio));
  const q = h("input", { type: "search", placeholder: "Buscar cliente…", "aria-label": "Buscar cliente" });
  let espera;
  q.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(async () => {
      const texto = q.value.trim();
      const r = texto.length >= 2 ? await api("clientes-buscar?q=" + encodeURIComponent(texto)).catch(() => []) : [];
      sel.replaceChildren(h("option", { value: "" }, textoVacio),
        r.map((c) => h("option", { value: c.clie_id }, c.clie_nombre + (c.clie_telefono ? " · " + c.clie_telefono : ""))));
      if (r.length) sel.value = r[0].clie_id;
    }, 250);
  });
  return { sel, nodo: h("div", { class: "filas" }, q, sel) };
}

// ---------------------------------------------------------------------------------------------
// Lista con filtros que se resuelven en la base de datos con sus índices.
// filtros: [{ n, t, tipo: "fecha" | "numero" | "select" | "cliente", opciones, vacio }]
// ---------------------------------------------------------------------------------------------
export function listaConFiltros({ ruta, filtros, columnas, vacio, aviso, inicial = {} }) {
  let pagina = 0, filas = [], hayMas = false, indices = [];
  const controles = filtros.map((f) => {
    if (f.tipo === "cliente") { const c = selectorCliente("Todos los clientes"); return { f, nodo: c.nodo, leer: () => c.sel.value, borrar: () => { c.sel.value = ""; }, poner: () => {} }; }
    const el = f.tipo === "select"
      ? h("select", null, h("option", { value: "" }, f.vacio || "Todos"), f.opciones.map(([v, t]) => h("option", { value: v }, t)))
      : h("input", { type: f.tipo === "fecha" ? "date" : "number", min: 1 });
    return { f, nodo: el, leer: () => el.value, borrar: () => { el.value = ""; }, poner: (v) => { el.value = v; } };
  });
  controles.forEach((c) => { if (inicial[c.f.n] !== undefined) c.poner(inicial[c.f.n]); });
  const consulta = (extra = {}) => new URLSearchParams({ ...Object.fromEntries(controles.filter((c) => c.leer() !== "").map((c) => [c.f.n, c.leer()])), pagina, ...extra });
  const zona = h("div"), mas = h("div", { class: "acciones" }), info = h("div", { class: "suave nota-indice" });

  function pintar() {
    zona.replaceChildren(tabla(columnas, filas, vacio));
    mas.replaceChildren(hayMas ? boton("Cargar más", () => { pagina++; intentar(() => cargar(false)); }) : "");
    info.replaceChildren(indices.length ? `Filtros resueltos con los índices: ${indices.join(", ")}.` : "Sin filtros: se leen las filas más recientes por su llave primaria.",
      ` ${filas.length} fila(s)${hayMas ? " mostradas; hay más." : "."}`, aviso ? " " + aviso : "");
  }
  async function cargar(reiniciar = true) {
    if (reiniciar) { pagina = 0; filas = []; }
    const r = await api(`${ruta}?${consulta()}`);
    filas = filas.concat(r.filas); hayMas = r.hay_mas; indices = r.indices;
    pintar();
  }
  const verPlan = () => intentar(async () => {
    const r = await api(`${ruta}?${consulta({ pagina: 0, explain: 1 })}`);
    dialogo("Plan de ejecución de esta lista", h("div", { class: "filas" },
      h("p", { class: "suave" }, "Es lo que hizo PostgreSQL con los filtros que elegiste (EXPLAIN ANALYZE). Busca «Index Scan» o «Bitmap Index Scan»: significa que usó un índice; «Seq Scan» es leer la tabla completa."),
      h("pre", { class: "plan" }, r.plan.join("\n"))), null, { ancho: true });
  });
  const barra = h("form", { class: "filtros-barra", onsubmit: (ev) => { ev.preventDefault(); intentar(() => cargar()); } },
    controles.map((c) => h("label", { class: "campo" }, c.f.t, c.nodo)),
    h("div", { class: "acciones" }, h("button", { class: "btn primario" }, "Filtrar"),
      boton("Limpiar", () => { controles.forEach((c) => c.borrar()); intentar(() => cargar()); }),
      S.admin ? boton("Ver plan de ejecución", verPlan) : null));
  return { nodo: h("div", null, barra, info, zona, mas), cargar };
}
