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
