// Ingreso, menú lateral y navegación entre pantallas.
import { S, api, h, boton, campo, dialogo, leer, avisar } from "./ui.js";
import { clientes, proveedores, productos, inventario, usuarios } from "./maestros.js";
import { vender, historialVentas, pedidos, vaciarCarrito } from "./ventas.js";
import { panel, caja, compras, reportes } from "./gestion.js";
import { basedatos } from "./basedatos.js";

const VISTAS = {
  panel: ["Inicio", panel, "🏠"], vender: ["Vender", vender, "🍦"], ventas: ["Ventas", historialVentas, "🧾"], pedidos: ["Pedidos", pedidos, "📋"],
  caja: ["Caja", caja, "💵"], clientes: ["Clientes", clientes, "👥"], productos: ["Productos", productos, "🍧"], inventario: ["Inventario", inventario, "📦"],
  compras: ["Compras", compras, "🛒"], proveedores: ["Proveedores", proveedores, "🚚"], reportes: ["Reportes", reportes, "📊"], usuarios: ["Configuración", usuarios, "⚙️"], basedatos: ["Base de datos", basedatos, "🗄️"],
};
const app = document.getElementById("app");
let turno = 0; // descarta respuestas de una pantalla que ya no se está viendo

async function mostrar() {
  const actual = ++turno;
  const nombre = location.hash.slice(1);
  const clave = S.modulos.includes(nombre) ? nombre : S.modulos[0];
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("activo", a.hash === "#" + clave));
  const main = document.querySelector("main");
  const cont = h("div", { class: "vista" });
  try {
    await VISTAS[clave][1](cont, mostrar);
  } catch (e) {
    cont.replaceChildren(h("div", { class: "error" }, e.message), boton("Reintentar", mostrar));
  }
  if (actual === turno) { main.replaceChildren(cont); main.scrollTop = 0; }
}

function cambiarClave() {
  dialogo("Cambiar mi contraseña", [
    campo({ n: "actual", t: "Contraseña actual", req: true, tipo: "password" }),
    campo({ n: "nueva", t: "Nueva contraseña (mínimo 6)", req: true, tipo: "password" }),
  ], async (d) => { await api("mi-clave", d); avisar("Contraseña actualizada."); });
}

async function salir() {
  try { await api("logout", {}); } finally { vaciarCarrito(); sessionStorage.clear(); location.hash = ""; location.reload(); }
}

function iniciar(sesion) {
  Object.assign(S, { usuario: sesion.usuario, modulos: sesion.modulos, admin: sesion.admin, E: sesion.estados, negocio: sesion.negocio });
  document.title = S.negocio;
  const iniciales = S.usuario.nombre.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  app.replaceChildren(h("div", { class: "marco" },
    h("nav", null, h("div", { class: "marca" }, h("span", { class: "logo" }, "🍨"), S.negocio),
      h("div", { class: "menu" }, S.modulos.map((m) => h("a", { href: "#" + m }, h("span", { class: "icono" }, VISTAS[m][2]), VISTAS[m][0]))),
      h("div", { class: "pie" },
        h("div", { class: "usuario" }, h("span", { class: "avatar" }, iniciales), h("div", null, h("b", null, S.usuario.nombre), h("div", { class: "rol" }, S.usuario.rol))),
        h("div", { class: "pie-botones" }, boton("Contraseña", cambiarClave, "chico"), boton("Salir", salir, "chico")))),
    h("main")));
  window.onhashchange = mostrar;
  mostrar();
}

async function ingreso(crear = false) {
  // Si el servidor no puede hablar con PostgreSQL, /api/info falla: el formulario se muestra igual
  // y el motivo real aparece arriba del botón.
  let fallo = "";
  const info = await api("info").catch((e) => { fallo = e.message; return { negocio: S.negocio, configurado: true }; });
  document.title = info.negocio;
  const sinUsuarios = info.configurado === false;
  const primera = sinUsuarios || crear; // formulario de alta de administrador
  const error = h("div", { class: "error", role: "alert" }, fallo);
  const entrar = h("button", { class: "btn primario ancho" }, primera ? "Crear administrador y entrar" : "Ingresar");
  const clave = h("input", { name: "clave", type: "password", required: true, minlength: primera ? 6 : null, autocomplete: primera ? "new-password" : "current-password" });
  const ver = h("button", { type: "button", class: "ver", "aria-label": "Mostrar u ocultar contraseña", onclick: () => {
    clave.type = clave.type === "password" ? "text" : "password"; ver.textContent = clave.type === "password" ? "Mostrar" : "Ocultar";
  } }, "Mostrar");
  const form = h("form", { onsubmit: async (ev) => {
    ev.preventDefault();
    error.textContent = "";
    entrar.disabled = true;
    try {
      const d = leer(form);
      if (primera && d.clave !== d.repetir) throw new Error("Las contraseñas no coinciden.");
      const sesion = await api(primera ? "configurar" : "login", d);
      S.token = sesion.token;
      sessionStorage.setItem("token", sesion.token);
      iniciar(sesion);
    } catch (e) { error.textContent = e.message; entrar.disabled = false; }
  } },
    h("h2", null, primera ? "Crear cuenta de administrador" : "Bienvenido de nuevo"),
    h("p", { class: "suave" }, sinUsuarios ? "Aún no hay usuarios. Crea la cuenta del administrador para comenzar."
      : primera ? "Necesitas el código de autorización definido en config.ini." : "Ingresa con tu usuario y contraseña."),
    primera ? h("div", { class: "dos" }, campo({ n: "nombre", t: "Nombre", req: true, max: 100 }), campo({ n: "apellido", t: "Apellido", req: true, max: 100 })) : null,
    primera ? campo({ n: "email", t: "Correo (opcional)", tipo: "email", max: 150 }) : null,
    h("label", { class: "campo" }, "Usuario", h("input", { name: "username", required: true, maxlength: 100, autocomplete: "username", autocapitalize: "none" })),
    h("label", { class: "campo" }, "Contraseña", h("div", { class: "con-ver" }, clave, ver)),
    primera ? campo({ n: "repetir", t: "Repite la contraseña", req: true, tipo: "password" }) : null,
    primera && !sinUsuarios ? campo({ n: "codigo", t: "Código de autorización", req: true, tipo: "password" }) : null,
    error, entrar,
    !sinUsuarios && info.con_codigo ? h("button", { type: "button", class: "enlace", onclick: () => ingreso(!crear) },
      crear ? "← Volver a ingresar" : "Crear cuenta de administrador") : null);
  app.replaceChildren(h("div", { class: "login" },
    h("section", { class: "login-marca" }, h("div", { class: "copas" }, h("i"), h("i"), h("i")),
      h("h1", null, info.negocio), h("p", null, "Ventas, pedidos, caja e inventario en un solo lugar.")),
    h("section", { class: "login-form" }, form)));
  form.querySelector("input").focus();
}

if (S.token) api("sesion").then(iniciar).catch(() => ingreso());
else ingreso();
