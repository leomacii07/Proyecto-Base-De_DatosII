// Catálogos, productos, insumos y usuarios.
import { S, api, h, dinero, cantidad, fechaHora, chip, boton, tabla, encabezado, conBuscador, campo, dialogo, confirmar, filasEditables, avisar } from "./ui.js";

const estados = () => [[S.E.ACTIVO, "Activo"], [S.E.INACTIVO, "Inactivo"]];

// Pantalla genérica: lista con buscador + formulario + eliminar.
export async function crud(cont, cfg, recargar, titulo = true) {
  const filas = await api(cfg.ruta);
  const editar = (fila) => {
    const campos = cfg.campos(fila);
    dialogo((fila ? "Editar " : "Agregar ") + cfg.uno, h("div", { class: "filas" }, campos.map((c) => campo(c, fila?.[c.n]))), async (datos) => {
      await api(fila ? `${cfg.ruta}/${fila[cfg.pk]}` : cfg.ruta, datos, fila ? "PUT" : "POST");
      avisar("Guardado.");
      recargar();
    });
  };
  const eliminar = (fila) => confirmar(`¿Eliminar ${cfg.uno} «${fila[cfg.nombre]}»?`, async () => {
    await api(`${cfg.ruta}/${fila[cfg.pk]}`, null, "DELETE");
    avisar("Eliminado.");
    recargar();
  }, "Eliminar");
  const columnas = [...cfg.columnas, { t: "", v: (f) => h("div", { class: "acciones" },
    boton("Editar", () => editar(f), "chico"),
    cfg.sinEliminar ? null : boton("Eliminar", () => eliminar(f), "chico peligro")) }];
  const { buscar, zona } = conBuscador(columnas, filas);
  cont.append(encabezado(titulo ? cfg.titulo : "", buscar, boton("Agregar " + cfg.uno, () => editar(null), "primario")), zona);
}

const col = (t, n) => ({ t, v: (f) => f[n] });

export const clientes = (cont, recargar) => crud(cont, {
  ruta: "clientes", pk: "clie_id", nombre: "clie_nombre", titulo: "Clientes", uno: "cliente",
  columnas: [col("Nombre", "clie_nombre"), col("Teléfono", "clie_telefono"), col("Correo", "clie_email"), col("Dirección", "clie_direccion")],
  campos: () => [{ n: "clie_nombre", t: "Nombre", req: true, max: 150 }, { n: "clie_telefono", t: "Teléfono", max: 20 },
    { n: "clie_email", t: "Correo", tipo: "email", max: 150 }, { n: "clie_direccion", t: "Dirección", max: 255 }],
}, recargar);

export const proveedores = (cont, recargar) => crud(cont, {
  ruta: "proveedores", pk: "prov_id", nombre: "prov_nombre", titulo: "Proveedores", uno: "proveedor",
  columnas: [col("Nombre", "prov_nombre"), col("Contacto", "prov_contacto"), col("Teléfono", "prov_telefono"), col("Correo", "prov_email"), { t: "Estado", v: (f) => chip(f.prov_estado) }],
  campos: () => [{ n: "prov_nombre", t: "Nombre", req: true, max: 100 }, { n: "prov_contacto", t: "Persona de contacto", max: 100 },
    { n: "prov_telefono", t: "Teléfono", max: 20 }, { n: "prov_email", t: "Correo", tipo: "email", max: 150 },
    { n: "prov_direccion", t: "Dirección", max: 255 }, { n: "prov_estado", t: "Estado", opciones: estados(), defecto: S.E.ACTIVO }],
}, recargar);

function pestanas(cont, opciones, actual, elegir) {
  cont.append(h("div", { class: "pestanas" }, opciones.map(([k, t]) => boton(t, () => elegir(k), k === actual ? "activo" : ""))));
}

let pestanaProd = "productos";
export async function productos(cont, recargar) {
  pestanas(cont, [["productos", "Productos"], ["categorias", "Categorías"]], pestanaProd, (k) => { pestanaProd = k; recargar(); });
  if (pestanaProd === "categorias") return crud(cont, {
    ruta: "categorias", pk: "cate_id", nombre: "cate_nombre", titulo: "Categorías", uno: "categoría",
    columnas: [col("Nombre", "cate_nombre"), col("Descripción", "cate_descripcion")],
    campos: () => [{ n: "cate_nombre", t: "Nombre", req: true, max: 100 }, { n: "cate_descripcion", t: "Descripción", max: 255 }],
  }, recargar);

  const [lista, cats, insumos] = await Promise.all([api("productos"), api("categorias"), api("insumos")]);
  const editar = (p) => {
    const campos = [
      { n: "prod_nombre", t: "Nombre", req: true, max: 100 },
      { n: "prod_cate_id", t: "Categoría", req: true, opciones: cats.map((c) => [c.cate_id, c.cate_nombre]) },
      { n: "prod_precio_venta", t: "Precio de venta", req: true, tipo: "number", paso: "0.01", min: 0 },
      { n: "prod_estado", t: "Estado", opciones: estados(), defecto: S.E.ACTIVO },
    ];
    const receta = filasEditables([
      { n: "pins_insu_id", t: "Insumo", opciones: insumos.map((i) => [i.insu_id, `${i.insu_nombre} (${i.insu_unidad_medida})`]) },
      { n: "pins_cantidad_requerida", t: "Cantidad por unidad", paso: "0.001" },
    ], p?.receta || [], "Agregar insumo a la receta");
    dialogo(p ? "Editar producto" : "Agregar producto", [
      h("div", { class: "dos" }, campos.map((c) => campo(c, p?.[c.n]))),
      campo({ n: "prod_descripcion", t: "Descripción", max: 255 }, p?.prod_descripcion),
      h("h3", null, "Receta"), h("div", { class: "suave" }, "Lo que se descuenta del inventario al vender una unidad."), receta.nodo,
    ], async (datos) => {
      await api(p ? `productos/${p.prod_id}` : "productos", { ...datos, receta: receta.leer() }, p ? "PUT" : "POST");
      avisar("Producto guardado.");
      recargar();
    }, { ancho: true });
  };
  const { buscar, zona } = conBuscador([
    col("Producto", "prod_nombre"), col("Categoría", "cate_nombre"),
    { t: "Precio", num: true, v: (p) => dinero(p.prod_precio_venta) },
    { t: "Costo según receta", num: true, v: (p) => p.receta.length ? dinero(p.costo) : "Sin receta" },
    { t: "Margen", num: true, v: (p) => p.receta.length ? dinero(p.margen) : "—" },
    { t: "Alcanza para", num: true, v: (p) => p.disponibles },
    { t: "Estado", v: (p) => chip(p.prod_estado) },
    { t: "", v: (p) => h("div", { class: "acciones" }, boton("Editar", () => editar(p), "chico"),
      boton("Eliminar", () => confirmar(`¿Eliminar «${p.prod_nombre}»?`, async () => { await api("productos/" + p.prod_id, null, "DELETE"); recargar(); }, "Eliminar"), "chico peligro")) },
  ], lista);
  cont.append(encabezado("Productos", buscar, boton("Agregar producto", () => editar(null), "primario")), zona);
}

let pestanaInv = "insumos";
export async function inventario(cont, recargar) {
  pestanas(cont, [["insumos", "Insumos"], ["movimientos", "Movimientos"]], pestanaInv, (k) => { pestanaInv = k; recargar(); });
  const insumos = await api("insumos");
  const ajustar = () => dialogo("Registrar movimiento", [
    campo({ n: "insu_id", t: "Insumo", req: true, opciones: insumos.map((i) => [i.insu_id, `${i.insu_nombre} — hay ${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida}`]) }),
    h("div", { class: "dos" },
      campo({ n: "tipo", t: "Tipo", req: true, opciones: [[S.E.MOV_ENTRADA, "Entrada"], [S.E.MOV_SALIDA, "Salida"], [S.E.MOV_AJUSTE_MAS, "Ajuste + (corrige hacia arriba)"], [S.E.MOV_AJUSTE_MENOS, "Ajuste − (corrige hacia abajo)"], [S.E.MOV_MERMA, "Merma (daño, vencimiento)"]] }),
      campo({ n: "cantidad", t: "Cantidad", req: true, tipo: "number", paso: "0.001", min: 0 })),
    campo({ n: "motivo", t: "Motivo", req: true, max: 255 }),
  ], async (d) => { await api("movimientos", d); avisar("Movimiento registrado."); recargar(); });

  if (pestanaInv === "movimientos") {
    const movs = await api("movimientos");
    const { buscar, zona } = conBuscador([
      { t: "Fecha", v: (m) => fechaHora(m.minv_fecha_movimiento) }, col("Insumo", "insu_nombre"),
      { t: "Tipo", v: (m) => chip(m.minv_tipo_movimiento) },
      { t: "Cantidad", num: true, v: (m) => `${cantidad(m.minv_cantidad)} ${m.insu_unidad_medida}` },
      col("Motivo", "minv_motivo"), col("Usuario", "usua_username"),
    ], movs);
    cont.append(encabezado("Movimientos", buscar, boton("Registrar movimiento", ajustar, "primario")), zona);
    return;
  }

  const editar = (i) => {
    const campos = [
      { n: "insu_nombre", t: "Nombre", req: true, max: 100 },
      { n: "insu_unidad_medida", t: "Unidad (g, ml, unidad…)", req: true, max: 20 },
      i ? null : { n: "stock_inicial", t: "Stock inicial", tipo: "number", paso: "0.001", min: 0, defecto: 0 },
      { n: "insu_stock_minimo", t: "Stock mínimo", tipo: "number", paso: "0.001", min: 0, defecto: 0 },
      { n: "insu_costo_unitario", t: "Costo por unidad", tipo: "number", paso: "0.01", min: 0, defecto: 0 },
      { n: "insu_estado", t: "Estado", opciones: estados(), defecto: S.E.ACTIVO },
    ].filter(Boolean);
    dialogo(i ? "Editar insumo" : "Agregar insumo", h("div", { class: "dos" }, campos.map((c) => campo(c, i?.[c.n]))), async (d) => {
      await api(i ? `insumos/${i.insu_id}` : "insumos", d, i ? "PUT" : "POST");
      avisar("Insumo guardado.");
      recargar();
    });
  };
  const { buscar, zona } = conBuscador([
    col("Insumo", "insu_nombre"),
    { t: "Stock", num: true, v: (i) => `${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida}` },
    { t: "Mínimo", num: true, v: (i) => cantidad(i.insu_stock_minimo) },
    { t: "Nivel", v: (i) => h("span", { class: "chip " + (i.insu_stock_actual <= i.insu_stock_minimo ? "mal" : "ok") }, i.insu_stock_actual <= i.insu_stock_minimo ? "Reponer" : "Suficiente") },
    { t: "Costo unitario", num: true, v: (i) => dinero(i.insu_costo_unitario) },
    { t: "Estado", v: (i) => chip(i.insu_estado) },
    { t: "", v: (i) => h("div", { class: "acciones" }, boton("Editar", () => editar(i), "chico"),
      boton("Eliminar", () => confirmar(`¿Eliminar «${i.insu_nombre}»?`, async () => { await api("insumos/" + i.insu_id, null, "DELETE"); recargar(); }, "Eliminar"), "chico peligro")) },
  ], insumos);
  cont.append(encabezado("Inventario", buscar, boton("Registrar movimiento", ajustar), boton("Agregar insumo", () => editar(null), "primario")), zona);
}

let pestanaUsu = "usuarios";
export async function usuarios(cont, recargar) {
  pestanas(cont, [["usuarios", "Usuarios"], ["roles", "Roles"], ["metodos", "Métodos de pago"]], pestanaUsu, (k) => { pestanaUsu = k; recargar(); });
  if (pestanaUsu === "roles") return crud(cont, {
    ruta: "roles", pk: "role_id", nombre: "role_nombre", titulo: "Roles", uno: "rol",
    columnas: [col("Nombre", "role_nombre"), col("Descripción", "role_descripcion")],
    campos: () => [{ n: "role_nombre", t: "Nombre", req: true, max: 100 }, { n: "role_descripcion", t: "Descripción", max: 255 }],
  }, recargar);
  if (pestanaUsu === "metodos") return crud(cont, {
    ruta: "metodos-pago", pk: "meto_id", nombre: "meto_nombre", titulo: "Métodos de pago", uno: "método",
    columnas: [col("Nombre", "meto_nombre"), col("Descripción", "meto_descripcion")],
    campos: () => [{ n: "meto_nombre", t: "Nombre", req: true, max: 50 }, { n: "meto_descripcion", t: "Descripción", max: 255 }],
  }, recargar);
  const roles = await api("roles");
  return crud(cont, {
    ruta: "usuarios", pk: "usua_id", nombre: "usua_username", titulo: "Usuarios", uno: "usuario", sinEliminar: true,
    columnas: [{ t: "Nombre", v: (u) => `${u.usua_nombre} ${u.usua_apellido}` }, col("Usuario", "usua_username"), col("Rol", "role_nombre"), col("Correo", "usua_email"), { t: "Estado", v: (u) => chip(u.usua_estado) }],
    campos: (u) => [{ n: "usua_nombre", t: "Nombre", req: true, max: 100 }, { n: "usua_apellido", t: "Apellido", req: true, max: 100 },
      { n: "usua_username", t: "Usuario", req: true, max: 100 }, { n: "usua_email", t: "Correo", tipo: "email", max: 150 },
      { n: "usua_role_id", t: "Rol", req: true, opciones: roles.map((r) => [r.role_id, r.role_nombre]) },
      { n: "clave", t: u ? "Nueva contraseña (vacío = no cambiar)" : "Contraseña", req: !u, tipo: "password" },
      { n: "usua_estado", t: "Estado", opciones: estados(), defecto: S.E.ACTIVO }],
  }, recargar);
}
