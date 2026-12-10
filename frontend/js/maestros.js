// Catálogos, productos, insumos y usuarios.
import { S, api, h, dinero, cantidad, fechaHora, chip, boton, tabla, encabezado, conBuscador, campo, dialogo, confirmar, filasEditables, avisar, intentar, marca, botonHistorial, listaConFiltros } from "./ui.js";

const estados = () => [[S.E.ACTIVO, "Activo"], [S.E.INACTIVO, "Inactivo"]];

// Pantalla genérica: lista con buscador + formulario + eliminar + historial de auditoría.
export async function crud(cont, cfg, recargar, titulo = true) {
  const filas = await api(cfg.ruta);
  const editar = (fila) => {
    const campos = cfg.campos(fila);
    dialogo((fila ? "Editar " : "Agregar ") + cfg.uno, h("div", { class: "filas" }, campos.map((c) => campo(c, fila?.[c.n]))), async (datos) => {
      const r = await api(fila ? `${cfg.ruta}/${fila[cfg.pk]}` : cfg.ruta, datos, fila ? "PUT" : "POST");
      avisar("Guardado." + marca(r));
      recargar();
    });
  };
  const eliminar = (fila) => confirmar(`¿Eliminar ${cfg.uno} «${fila[cfg.nombre]}»?`, async () => {
    const r = await api(`${cfg.ruta}/${fila[cfg.pk]}`, null, "DELETE");
    avisar("Eliminado." + marca(r));
    recargar();
  }, "Eliminar");
  const columnas = [...cfg.columnas, { t: "", v: (f) => h("div", { class: "acciones" },
    boton("Editar", () => editar(f), "chico"),
    botonHistorial(cfg.ruta, f[cfg.pk], `${cfg.uno} «${f[cfg.nombre]}»`),
    cfg.sinEliminar ? null : boton("Eliminar", () => eliminar(f), "chico peligro")) }];

  if (cfg.remoto) {
    // Tabla con miles de filas: se muestran las últimas y se busca en el servidor.
    const zona = h("div", null, tabla(columnas, filas, "Todavía no hay registros."));
    const nota = h("div", { class: "suave nota-indice" }, `Se muestran los últimos ${filas.length}. Escribe para buscar en toda la base: un correo completo se resuelve con el índice idx_cliente_email; un nombre o teléfono recorre la tabla.`);
    let espera;
    const consulta = () => "?q=" + encodeURIComponent(buscar.value.trim());
    const buscar = h("input", { type: "search", placeholder: "Nombre, teléfono o correo completo…", "aria-label": "Buscar", oninput: () => {
      clearTimeout(espera);
      espera = setTimeout(() => intentar(async () => {
        const r = await api(cfg.ruta + consulta());
        zona.replaceChildren(tabla(columnas, r, "Nada coincide con la búsqueda."));
      }), 300);
    } });
    const plan = S.admin ? boton("Ver plan de ejecución", () => intentar(async () => {
      const r = await api(cfg.ruta + consulta() + "&explain=1");
      dialogo("Plan de ejecución de la búsqueda", h("div", { class: "filas" }, h("p", { class: "suave" }, "EXPLAIN ANALYZE de la búsqueda actual: «Index Scan» = usó un índice; «Seq Scan» = leyó toda la tabla."),
        h("pre", { class: "plan" }, r.plan.join("\n"))), null, { ancho: true });
    })) : null;
    cont.append(encabezado(titulo ? cfg.titulo : "", buscar, plan, boton("Agregar " + cfg.uno, () => editar(null), "primario")), nota, zona);
    return;
  }
  const { buscar, zona } = conBuscador(columnas, filas);
  cont.append(encabezado(titulo ? cfg.titulo : "", buscar, boton("Agregar " + cfg.uno, () => editar(null), "primario")), zona);
}

const col = (t, n) => ({ t, v: (f) => f[n] });

export const clientes = (cont, recargar) => crud(cont, {
  ruta: "clientes", pk: "clie_id", nombre: "clie_nombre", titulo: "Clientes", uno: "cliente", remoto: true,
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
  // Alta rápida con el procedimiento almacenado sp_registrar_helado; luego se define la receta.
  const heladoRapido = () => dialogo("Nuevo helado (rápido)", [
    h("p", { class: "suave" }, "Usa el procedimiento almacenado sp_registrar_helado, que valida que el precio sea mayor que cero y crea el producto. Después defines su receta."),
    h("div", { class: "dos" }, campo({ n: "nombre", t: "Nombre", req: true, max: 100 }), campo({ n: "sabor", t: "Sabor", req: true, max: 100 })),
    h("div", { class: "dos" }, campo({ n: "precio", t: "Precio de venta", req: true, tipo: "number", paso: "0.01" }),
      campo({ n: "cate_id", t: "Categoría", req: true, opciones: cats.map((c) => [c.cate_id, c.cate_nombre]) })),
  ], async (d) => {
    const r = await api("productos/helado", d);
    avisar("Helado creado con sp_registrar_helado." + marca(r));
    recargar();
    editar({ prod_id: r.id, prod_nombre: d.nombre, prod_cate_id: Number(d.cate_id), prod_precio_venta: d.precio,
      prod_descripcion: "Sabor: " + d.sabor, prod_estado: S.E.ACTIVO, receta: [] });
  }, { textoGuardar: "Crear helado" });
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
      const r = await api(p ? `productos/${p.prod_id}` : "productos", { ...datos, receta: receta.leer() }, p ? "PUT" : "POST");
      avisar("Producto guardado." + marca(r));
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
    { t: "", v: (p) => h("div", { class: "acciones" }, boton("Editar", () => editar(p), "chico"), botonHistorial("productos", p.prod_id, `producto «${p.prod_nombre}»`),
      boton("Eliminar", () => confirmar(`¿Eliminar «${p.prod_nombre}»?`, async () => { const r = await api("productos/" + p.prod_id, null, "DELETE"); avisar("Eliminado." + marca(r)); recargar(); }, "Eliminar"), "chico peligro")) },
  ], lista);
  cont.append(encabezado("Productos", buscar, boton("Nuevo helado (rápido)", heladoRapido), boton("Agregar producto", () => editar(null), "primario")), zona);
}

let pestanaInv = "insumos";
let kardexDe = null; // insumo elegido con el botón «Kardex»
export async function inventario(cont, recargar) {
  pestanas(cont, [["insumos", "Insumos"], ["movimientos", "Movimientos"]], pestanaInv, (k) => { pestanaInv = k; recargar(); });
  const insumos = await api("insumos");
  const tipos = [[S.E.MOV_ENTRADA, "Entrada"], [S.E.MOV_SALIDA, "Salida"], [S.E.MOV_AJUSTE_MAS, "Ajuste + (corrige hacia arriba)"], [S.E.MOV_AJUSTE_MENOS, "Ajuste − (corrige hacia abajo)"], [S.E.MOV_MERMA, "Merma (daño, vencimiento)"]];
  const ajustar = (refrescar) => dialogo("Registrar movimiento", [
    campo({ n: "insu_id", t: "Insumo", req: true, opciones: insumos.map((i) => [i.insu_id, `${i.insu_nombre} — hay ${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida}`]) }),
    h("div", { class: "dos" },
<<<<<<< HEAD
      campo({ n: "tipo", t: "Tipo", req: true, opciones: tipos }),
=======
      campo({ n: "tipo", t: "Tipo", req: true, opciones: [[S.E.MOV_ENTRADA, "Entrada"], [S.E.MOV_SALIDA, "Salida"], [S.E.MOV_AJUSTE_MAS, "Ajuste + (corrige hacia arriba)"], [S.E.MOV_AJUSTE_MENOS, "Ajuste − (corrige hacia abajo)"], [S.E.MOV_MERMA, "Merma (daño, vencimiento)"]] }),
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
      campo({ n: "cantidad", t: "Cantidad", req: true, tipo: "number", paso: "0.001", min: 0 })),
    campo({ n: "motivo", t: "Motivo", req: true, max: 255 }),
    h("p", { class: "suave" }, "Al guardar, el trigger tg_minv_actualiza_stock cambia el stock del insumo y un trigger de auditoría deja el registro en aud_movimiento_inventario."),
  ], async (d) => { await api("movimientos", d); avisar("Movimiento registrado."); refrescar(); });

  if (pestanaInv === "movimientos") {
    const lista = listaConFiltros({
      ruta: "movimientos", vacio: "No hay movimientos con esos filtros.", inicial: kardexDe ? { insu_id: kardexDe } : {},
      aviso: "Los movimientos de ventas y compras los crean automáticamente los triggers de la base de datos.",
      filtros: [{ n: "insu_id", t: "Insumo", tipo: "select", vacio: "Todos los insumos", opciones: insumos.map((i) => [i.insu_id, i.insu_nombre]) },
        { n: "tipo", t: "Tipo", tipo: "select", opciones: tipos }, { n: "desde", t: "Desde", tipo: "fecha" }, { n: "hasta", t: "Hasta", tipo: "fecha" }],
      columnas: [
        { t: "Fecha", v: (m) => fechaHora(m.minv_fecha_movimiento) }, col("Insumo", "insu_nombre"),
        { t: "Tipo", v: (m) => chip(m.minv_tipo_movimiento) },
        { t: "Cantidad", num: true, v: (m) => `${cantidad(m.minv_cantidad)} ${m.insu_unidad_medida}` },
        col("Motivo", "minv_motivo"), col("Usuario", "usua_username")],
    });
    kardexDe = null;
    await lista.cargar();
    cont.append(encabezado("Movimientos", boton("Registrar movimiento", () => ajustar(() => lista.cargar()), "primario")), lista.nodo);
    return;
  }

  // Conteo físico: muchos ajustes en UNA transacción (todo o nada).
  const conteo = () => {
    const entradas = new Map();
    const cuerpo = h("tbody", null, insumos.filter((i) => i.insu_estado === S.E.ACTIVO).map((i) => {
      const entrada = h("input", { type: "number", min: 0, step: "0.001", placeholder: "—", "aria-label": "Contado de " + i.insu_nombre });
      entradas.set(i.insu_id, entrada);
      return h("tr", { "data-q": i.insu_nombre.toLowerCase() }, h("td", null, i.insu_nombre),
        h("td", { class: "num" }, `${cantidad(i.insu_stock_actual)} ${i.insu_unidad_medida}`), h("td", null, entrada));
    }));
    const filtro = h("input", { type: "search", placeholder: "Filtrar insumos…", "aria-label": "Filtrar insumos",
      onkeydown: (ev) => ev.key === "Enter" && ev.preventDefault(),
      oninput: () => cuerpo.querySelectorAll("tr").forEach((tr) => { tr.hidden = !tr.dataset.q.includes(filtro.value.toLowerCase()); }) });
    dialogo("Conteo físico de inventario", [
      h("p", { class: "suave" }, "Escribe lo que contaste en bodega. Solo se ajustan los insumos donde pongas una cantidad distinta a la del sistema. Todo se guarda en una sola transacción: si algo falla, no se cambia nada (ROLLBACK)."),
      filtro,
      h("div", { class: "tabla alta" }, h("table", null, h("thead", null, h("tr", null, h("th", null, "Insumo"), h("th", { class: "num" }, "Sistema"), h("th", null, "Contado"))), cuerpo)),
      campo({ n: "motivo", t: "Motivo", max: 200, defecto: "Conteo físico" }),
    ], async (d) => {
      const lineas = [...entradas].filter(([, e]) => e.value !== "").map(([insu_id, e]) => ({ insu_id, contado: e.value }));
      if (!lineas.length) throw new Error("Escribe al menos una cantidad contada.");
      const r = await api("inventario/conteo", { lineas, motivo: d.motivo });
      avisar(r.ajustes.length ? `${r.ajustes.length} ajuste(s) aplicados en una sola transacción.` : "El conteo coincide con el sistema: no hubo ajustes.");
      recargar();
    }, { ancho: true, textoGuardar: "Aplicar ajustes" });
  };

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
      const r = await api(i ? `insumos/${i.insu_id}` : "insumos", d, i ? "PUT" : "POST");
      avisar("Insumo guardado." + marca(r));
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
      boton("Kardex", () => { kardexDe = i.insu_id; pestanaInv = "movimientos"; recargar(); }, "chico"),
      botonHistorial("insumos", i.insu_id, `insumo «${i.insu_nombre}»`),
      boton("Eliminar", () => confirmar(`¿Eliminar «${i.insu_nombre}»?`, async () => { const r = await api("insumos/" + i.insu_id, null, "DELETE"); avisar("Eliminado." + marca(r)); recargar(); }, "Eliminar"), "chico peligro")) },
  ], insumos);
  cont.append(encabezado("Inventario", buscar, boton("Conteo físico", conteo), boton("Registrar movimiento", () => ajustar(recargar)), boton("Agregar insumo", () => editar(null), "primario")), zona);
}

let pestanaUsu = "usuarios";
export async function usuarios(cont, recargar) {
  pestanas(cont, [["usuarios", "Usuarios"], ["roles", "Roles"], ["metodos", "Métodos de pago"], ["copias", "Copias de seguridad"]], pestanaUsu, (k) => { pestanaUsu = k; recargar(); });
  if (pestanaUsu === "copias") return copias(cont, recargar);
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

const tamano = (b) => b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB";

// Respaldo y restauración con pg_dump / pg_restore.
async function copias(cont, recargar) {
  const r = await api("respaldos");
  const faltan = ["pg_dump", "pg_restore", "psql"].filter((x) => !r[x]);
  const crear = (formato) => intentar(async () => {
    const c = await api("respaldos/crear", { formato });
    avisar(`Copia creada: ${c.nombre} (${tamano(c.bytes)}).`);
    recargar();
  });
  const restaurar = (a) => dialogo(`Restaurar «${a.nombre}»`, [
    h("p", null, "La base de datos volverá al estado de esa copia: lo registrado después se perderá."),
    h("p", { class: "suave" }, "Antes se crea una copia automática del estado actual («antes_de_restaurar…») y la restauración corre en UNA sola transacción: si falla, la base queda como estaba."),
    campo({ n: "confirmar", t: "Escribe RESTAURAR para confirmar", req: true }),
  ], async (d) => {
    const x = await api("respaldos/restaurar", { archivo: a.nombre, confirmar: d.confirmar });
    avisar(`Base restaurada. Copia de seguridad previa: ${x.copia_de_seguridad}.`);
    recargar();
  }, { textoGuardar: "Restaurar" });
  cont.append(encabezado("Copias de seguridad", boton("Crear copia (.backup)", () => crear("custom"), "primario"), boton("Crear copia SQL (.sql)", () => crear("sql"))),
    h("p", { class: "suave" }, `Se guardan en la carpeta ${r.carpeta}. El formato .backup se restaura con pg_restore; el .sql, con psql.`),
    faltan.length ? h("div", { class: "error" }, `No encontré ${faltan.join(", ")}. Instala PostgreSQL o escribe la carpeta bin en config.ini (pg_bin = C:\\Program Files\\PostgreSQL\\17\\bin).`) : null,
    tabla([
      { t: "Archivo", v: (a) => a.nombre }, { t: "Fecha", v: (a) => fechaHora(a.fecha) }, { t: "Formato", v: (a) => a.formato },
      { t: "Tamaño", num: true, v: (a) => tamano(a.bytes) },
      { t: "", v: (a) => boton("Restaurar", () => restaurar(a), "chico peligro") }], r.archivos, "Todavía no hay copias. Crea la primera."));
}
