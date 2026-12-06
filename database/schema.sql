-- Esquema REAL de la base «heladeria», extraído del respaldo heladeria.backup (PostgreSQL 17).
-- Úsalo SOLO en una base de datos vacía: python herramientas/inicializar_bd.py
-- Si ya tienes la base (tu caso), no lo ejecutes: la aplicación usa tus objetos tal como están.

-- ======================================================================
-- TABLAS (con restricciones CHECK y columnas generadas)
-- ======================================================================

CREATE TABLE public.caja (
    caja_id integer NOT NULL,
    caja_usua_id integer NOT NULL,
    caja_fecha_apertura timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    caja_monto_inicial numeric(12,2) NOT NULL,
    caja_fecha_cierre timestamp without time zone,
    caja_monto_final numeric(12,2),
    caja_estado character varying(20) DEFAULT 'Abierta'::character varying NOT NULL,
    CONSTRAINT ck_caja_cierre CHECK (((((caja_estado)::text = 'Abierta'::text) AND (caja_fecha_cierre IS NULL)) OR (((caja_estado)::text = 'Cerrada'::text) AND (caja_fecha_cierre IS NOT NULL)))),
    CONSTRAINT ck_caja_estado CHECK (((caja_estado)::text = ANY (ARRAY[('Abierta'::character varying)::text, ('Cerrada'::character varying)::text]))),
    CONSTRAINT ck_caja_fechas CHECK (((caja_fecha_cierre IS NULL) OR (caja_fecha_cierre >= caja_fecha_apertura))),
    CONSTRAINT ck_caja_montos CHECK (((caja_monto_inicial >= (0)::numeric) AND ((caja_monto_final IS NULL) OR (caja_monto_final >= (0)::numeric))))
);

CREATE TABLE public.categoria_producto (
    cate_id integer NOT NULL,
    cate_nombre character varying(100) NOT NULL,
    cate_descripcion character varying(255)
);

CREATE TABLE public.cliente (
    clie_id integer NOT NULL,
    clie_nombre character varying(150) NOT NULL,
    clie_telefono character varying(20),
    clie_email character varying(150),
    clie_direccion character varying(255),
    clie_fecha_registro timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public.compra (
    comp_id integer NOT NULL,
    comp_prov_id integer NOT NULL,
    comp_usua_id integer NOT NULL,
    comp_fecha_compra date DEFAULT CURRENT_DATE NOT NULL,
    comp_total_compra numeric(12,2) DEFAULT 0 NOT NULL,
    comp_estado character varying(20) DEFAULT 'Completada'::character varying NOT NULL,
    CONSTRAINT ck_comp_estado CHECK (((comp_estado)::text = ANY (ARRAY[('Pendiente'::character varying)::text, ('Completada'::character varying)::text, ('Anulada'::character varying)::text]))),
    CONSTRAINT ck_comp_total CHECK ((comp_total_compra >= (0)::numeric))
);

CREATE TABLE public.detalle_compra (
    dcom_id integer NOT NULL,
    dcom_comp_id integer NOT NULL,
    dcom_insu_id integer NOT NULL,
    dcom_cantidad numeric(12,3) NOT NULL,
    dcom_costo_unitario numeric(12,2) NOT NULL,
    dcom_subtotal numeric(12,2) GENERATED ALWAYS AS (round((dcom_cantidad * dcom_costo_unitario), 2)) STORED,
    CONSTRAINT ck_dcom_cantidad CHECK ((dcom_cantidad > (0)::numeric)),
    CONSTRAINT ck_dcom_costo CHECK ((dcom_costo_unitario >= (0)::numeric))
);

CREATE TABLE public.detalle_pedido_pendiente (
    dppe_id integer NOT NULL,
    dppe_ppen_id integer NOT NULL,
    dppe_prod_id integer NOT NULL,
    dppe_cantidad integer NOT NULL,
    dppe_precio_unitario numeric(12,2) NOT NULL,
    dppe_subtotal numeric(12,2) GENERATED ALWAYS AS (((dppe_cantidad)::numeric * dppe_precio_unitario)) STORED,
    CONSTRAINT ck_dppe_cantidad CHECK ((dppe_cantidad > 0)),
    CONSTRAINT ck_dppe_precio CHECK ((dppe_precio_unitario >= (0)::numeric))
);

CREATE TABLE public.detalle_venta (
    dven_id integer NOT NULL,
    dven_vent_id integer NOT NULL,
    dven_prod_id integer NOT NULL,
    dven_cantidad integer NOT NULL,
    dven_precio_unitario numeric(12,2) NOT NULL,
    dven_subtotal numeric(12,2) GENERATED ALWAYS AS (((dven_cantidad)::numeric * dven_precio_unitario)) STORED,
    CONSTRAINT ck_dven_cantidad CHECK ((dven_cantidad > 0)),
    CONSTRAINT ck_dven_precio CHECK ((dven_precio_unitario >= (0)::numeric))
);

CREATE TABLE public.insumo (
    insu_id integer NOT NULL,
    insu_nombre character varying(100) NOT NULL,
    insu_unidad_medida character varying(20) NOT NULL,
    insu_stock_actual numeric(12,3) DEFAULT 0 NOT NULL,
    insu_stock_minimo numeric(12,3) DEFAULT 0 NOT NULL,
    insu_costo_unitario numeric(12,2) DEFAULT 0 NOT NULL,
    insu_estado character varying(20) DEFAULT 'Activo'::character varying NOT NULL,
    CONSTRAINT ck_insu_costo CHECK ((insu_costo_unitario >= (0)::numeric)),
    CONSTRAINT ck_insu_estado CHECK (((insu_estado)::text = ANY (ARRAY[('Activo'::character varying)::text, ('Inactivo'::character varying)::text]))),
    CONSTRAINT ck_insu_stock CHECK (((insu_stock_actual >= (0)::numeric) AND (insu_stock_minimo >= (0)::numeric)))
);

CREATE TABLE public.metodo_pago (
    meto_id integer NOT NULL,
    meto_nombre character varying(50) NOT NULL,
    meto_descripcion character varying(255)
);

CREATE TABLE public.movimiento_inventario (
    minv_id integer NOT NULL,
    minv_insu_id integer NOT NULL,
    minv_usua_id integer NOT NULL,
    minv_tipo_movimiento character varying(20) NOT NULL,
    minv_cantidad numeric(12,3) NOT NULL,
    minv_motivo character varying(255),
    minv_fecha_movimiento timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    minv_dcom_id integer,
    minv_dven_id integer,
    CONSTRAINT ck_minv_cantidad CHECK ((minv_cantidad > (0)::numeric)),
    CONSTRAINT ck_minv_origen CHECK ((NOT ((minv_dcom_id IS NOT NULL) AND (minv_dven_id IS NOT NULL)))),
    CONSTRAINT ck_minv_tipo CHECK (((minv_tipo_movimiento)::text = ANY (ARRAY[('Entrada'::character varying)::text, ('Salida'::character varying)::text, ('Ajuste+'::character varying)::text, ('Ajuste-'::character varying)::text, ('Merma'::character varying)::text])))
);

CREATE TABLE public.pago (
    pago_id integer NOT NULL,
    pago_vent_id integer NOT NULL,
    pago_meto_id integer NOT NULL,
    pago_monto numeric(12,2) NOT NULL,
    pago_fecha_pago timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    pago_referencia character varying(100),
    CONSTRAINT ck_pago_monto CHECK ((pago_monto > (0)::numeric))
);

CREATE TABLE public.pedido_pendiente (
    ppen_id integer NOT NULL,
    ppen_clie_id integer NOT NULL,
    ppen_usua_id integer NOT NULL,
    ppen_fecha_pedido timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    ppen_fecha_estimada timestamp without time zone,
    ppen_total_estimado numeric(12,2) DEFAULT 0 NOT NULL,
    ppen_estado character varying(20) DEFAULT 'Pendiente'::character varying NOT NULL,
    ppen_observaciones character varying(255),
    CONSTRAINT ck_ppen_estado CHECK (((ppen_estado)::text = ANY (ARRAY[('Pendiente'::character varying)::text, ('En preparacion'::character varying)::text, ('Entregado'::character varying)::text, ('Cancelado'::character varying)::text]))),
    CONSTRAINT ck_ppen_fechas CHECK (((ppen_fecha_estimada IS NULL) OR (ppen_fecha_estimada >= ppen_fecha_pedido))),
    CONSTRAINT ck_ppen_total CHECK ((ppen_total_estimado >= (0)::numeric))
);

CREATE TABLE public.producto (
    prod_id integer NOT NULL,
    prod_cate_id integer NOT NULL,
    prod_nombre character varying(100) NOT NULL,
    prod_descripcion character varying(255),
    prod_precio_venta numeric(12,2) NOT NULL,
    prod_estado character varying(20) DEFAULT 'Activo'::character varying NOT NULL,
    CONSTRAINT ck_prod_estado CHECK (((prod_estado)::text = ANY (ARRAY[('Activo'::character varying)::text, ('Inactivo'::character varying)::text]))),
    CONSTRAINT ck_prod_precio CHECK ((prod_precio_venta >= (0)::numeric))
);

CREATE TABLE public.producto_insumo (
    pins_id integer NOT NULL,
    pins_prod_id integer NOT NULL,
    pins_insu_id integer NOT NULL,
    pins_cantidad_requerida numeric(12,3) NOT NULL,
    CONSTRAINT ck_pins_cantidad CHECK ((pins_cantidad_requerida > (0)::numeric))
);

CREATE TABLE public.proveedor (
    prov_id integer NOT NULL,
    prov_nombre character varying(100) NOT NULL,
    prov_telefono character varying(20),
    prov_email character varying(150),
    prov_direccion character varying(255),
    prov_contacto character varying(100),
    prov_estado character varying(20) DEFAULT 'Activo'::character varying NOT NULL,
    CONSTRAINT ck_prov_estado CHECK (((prov_estado)::text = ANY (ARRAY[('Activo'::character varying)::text, ('Inactivo'::character varying)::text])))
);

CREATE TABLE public.rol (
    role_id integer NOT NULL,
    role_nombre character varying(100) NOT NULL,
    role_descripcion character varying(255)
);

CREATE TABLE public.usuario (
    usua_id integer NOT NULL,
    usua_role_id integer NOT NULL,
    usua_nombre character varying(100) NOT NULL,
    usua_apellido character varying(100) NOT NULL,
    usua_email character varying(150) NOT NULL,
    usua_username character varying(100) NOT NULL,
    usua_password_hash character varying(255) NOT NULL,
    usua_estado character varying(20) DEFAULT 'Activo'::character varying NOT NULL,
    usua_fecha_creacion timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ck_usua_estado CHECK (((usua_estado)::text = ANY (ARRAY[('Activo'::character varying)::text, ('Inactivo'::character varying)::text])))
);

CREATE TABLE public.venta (
    vent_id integer NOT NULL,
    vent_clie_id integer NOT NULL,
    vent_usua_id integer NOT NULL,
    vent_caja_id integer NOT NULL,
    vent_ppen_id integer,
    vent_fecha_venta timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    vent_total_venta numeric(12,2) DEFAULT 0 NOT NULL,
    vent_estado character varying(20) DEFAULT 'Completada'::character varying NOT NULL,
    CONSTRAINT ck_vent_estado CHECK (((vent_estado)::text = ANY (ARRAY[('Completada'::character varying)::text, ('Anulada'::character varying)::text]))),
    CONSTRAINT ck_vent_total CHECK ((vent_total_venta >= (0)::numeric))
);

CREATE TABLE public.aud_caja (
    caja_id integer,
    caja_usua_id integer,
    caja_fecha_apertura timestamp without time zone,
    caja_monto_inicial numeric(12,2),
    caja_fecha_cierre timestamp without time zone,
    caja_monto_final numeric(12,2),
    caja_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_categoria_producto (
    cate_id integer,
    cate_nombre character varying(100),
    cate_descripcion character varying(255),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_cliente (
    clie_id integer,
    clie_nombre character varying(150),
    clie_telefono character varying(20),
    clie_email character varying(150),
    clie_direccion character varying(255),
    clie_fecha_registro timestamp without time zone,
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_compra (
    comp_id integer,
    comp_prov_id integer,
    comp_usua_id integer,
    comp_fecha_compra date,
    comp_total_compra numeric(12,2),
    comp_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_detalle_compra (
    dcom_id integer,
    dcom_comp_id integer,
    dcom_insu_id integer,
    dcom_cantidad numeric(12,3),
    dcom_costo_unitario numeric(12,2),
    dcom_subtotal numeric(12,2),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_detalle_pedido_pendiente (
    dppe_id integer,
    dppe_ppen_id integer,
    dppe_prod_id integer,
    dppe_cantidad integer,
    dppe_precio_unitario numeric(12,2),
    dppe_subtotal numeric(12,2),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_detalle_venta (
    dven_id integer,
    dven_vent_id integer,
    dven_prod_id integer,
    dven_cantidad integer,
    dven_precio_unitario numeric(12,2),
    dven_subtotal numeric(12,2),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_insumo (
    insu_id integer,
    insu_nombre character varying(100),
    insu_unidad_medida character varying(20),
    insu_stock_actual numeric(12,3),
    insu_stock_minimo numeric(12,3),
    insu_costo_unitario numeric(12,2),
    insu_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_metodo_pago (
    meto_id integer,
    meto_nombre character varying(50),
    meto_descripcion character varying(255),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_movimiento_inventario (
    minv_id integer,
    minv_insu_id integer,
    minv_usua_id integer,
    minv_tipo_movimiento character varying(20),
    minv_cantidad numeric(12,3),
    minv_motivo character varying(255),
    minv_fecha_movimiento timestamp without time zone,
    minv_dcom_id integer,
    minv_dven_id integer,
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_pago (
    pago_id integer,
    pago_vent_id integer,
    pago_meto_id integer,
    pago_monto numeric(12,2),
    pago_fecha_pago timestamp without time zone,
    pago_referencia character varying(100),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_pedido_pendiente (
    ppen_id integer,
    ppen_clie_id integer,
    ppen_usua_id integer,
    ppen_fecha_pedido timestamp without time zone,
    ppen_fecha_estimada timestamp without time zone,
    ppen_total_estimado numeric(12,2),
    ppen_estado character varying(20),
    ppen_observaciones character varying(255),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_producto (
    prod_id integer,
    prod_cate_id integer,
    prod_nombre character varying(100),
    prod_descripcion character varying(255),
    prod_precio_venta numeric(12,2),
    prod_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_producto_insumo (
    pins_id integer,
    pins_prod_id integer,
    pins_insu_id integer,
    pins_cantidad_requerida numeric(12,3),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_proveedor (
    prov_id integer,
    prov_nombre character varying(100),
    prov_telefono character varying(20),
    prov_email character varying(150),
    prov_direccion character varying(255),
    prov_contacto character varying(100),
    prov_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_rol (
    role_id integer,
    role_nombre character varying(100),
    role_descripcion character varying(255),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_usuario (
    usua_id integer,
    usua_role_id integer,
    usua_nombre character varying(100),
    usua_apellido character varying(100),
    usua_email character varying(150),
    usua_username character varying(100),
    usua_password_hash character varying(255),
    usua_estado character varying(20),
    usua_fecha_creacion timestamp without time zone,
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

CREATE TABLE public.aud_venta (
    vent_id integer,
    vent_clie_id integer,
    vent_usua_id integer,
    vent_caja_id integer,
    vent_ppen_id integer,
    vent_fecha_venta timestamp without time zone,
    vent_total_venta numeric(12,2),
    vent_estado character varying(20),
    fecha_operacion timestamp without time zone NOT NULL,
    usuario_operacion character varying(100) NOT NULL,
    operacion character varying(1) NOT NULL
);

-- ======================================================================
-- COLUMNAS DE IDENTIDAD
-- ======================================================================

ALTER TABLE public.caja ALTER COLUMN caja_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.caja_caja_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.categoria_producto ALTER COLUMN cate_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.categoria_producto_cate_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.cliente ALTER COLUMN clie_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.cliente_clie_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.compra ALTER COLUMN comp_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.compra_comp_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.detalle_compra ALTER COLUMN dcom_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_compra_dcom_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.detalle_pedido_pendiente ALTER COLUMN dppe_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_pedido_pendiente_dppe_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.detalle_venta ALTER COLUMN dven_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_venta_dven_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.insumo ALTER COLUMN insu_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.insumo_insu_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.metodo_pago ALTER COLUMN meto_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.metodo_pago_meto_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.movimiento_inventario ALTER COLUMN minv_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.movimiento_inventario_minv_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.pago ALTER COLUMN pago_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.pago_pago_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.pedido_pendiente ALTER COLUMN ppen_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.pedido_pendiente_ppen_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.producto_insumo ALTER COLUMN pins_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.producto_insumo_pins_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.producto ALTER COLUMN prod_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.producto_prod_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.proveedor ALTER COLUMN prov_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.proveedor_prov_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.rol ALTER COLUMN role_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.rol_role_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.usuario ALTER COLUMN usua_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.usuario_usua_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.venta ALTER COLUMN vent_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.venta_vent_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

-- ======================================================================
-- VISTAS
-- ======================================================================

CREATE VIEW public.v_insumo_bajo_stock AS
 SELECT insu_id,
    insu_nombre,
    insu_unidad_medida,
    insu_stock_actual,
    insu_stock_minimo
   FROM public.insumo
  WHERE (((insu_estado)::text = 'Activo'::text) AND (insu_stock_actual <= insu_stock_minimo));

CREATE VIEW public.v_producto_costo AS
 SELECT p.prod_id,
    p.prod_nombre,
    p.prod_precio_venta,
    round(COALESCE(sum((pi.pins_cantidad_requerida * i.insu_costo_unitario)), (0)::numeric), 2) AS costo_receta,
    round((p.prod_precio_venta - COALESCE(sum((pi.pins_cantidad_requerida * i.insu_costo_unitario)), (0)::numeric)), 2) AS margen
   FROM ((public.producto p
     LEFT JOIN public.producto_insumo pi ON ((pi.pins_prod_id = p.prod_id)))
     LEFT JOIN public.insumo i ON ((i.insu_id = pi.pins_insu_id)))
  GROUP BY p.prod_id, p.prod_nombre, p.prod_precio_venta;

CREATE VIEW public.v_producto_disponibilidad AS
 SELECT p.prod_id,
    p.prod_nombre,
    (COALESCE(min(floor((i.insu_stock_actual / pi.pins_cantidad_requerida))), (0)::numeric))::integer AS unidades_disponibles
   FROM ((public.producto p
     LEFT JOIN public.producto_insumo pi ON ((pi.pins_prod_id = p.prod_id)))
     LEFT JOIN public.insumo i ON ((i.insu_id = pi.pins_insu_id)))
  GROUP BY p.prod_id, p.prod_nombre;

-- ======================================================================
-- CLAVES PRIMARIAS Y RESTRICCIONES UNIQUE
-- ======================================================================

ALTER TABLE ONLY public.caja
    ADD CONSTRAINT caja_pkey PRIMARY KEY (caja_id);

ALTER TABLE ONLY public.categoria_producto
    ADD CONSTRAINT categoria_producto_cate_nombre_key UNIQUE (cate_nombre);

ALTER TABLE ONLY public.categoria_producto
    ADD CONSTRAINT categoria_producto_pkey PRIMARY KEY (cate_id);

ALTER TABLE ONLY public.cliente
    ADD CONSTRAINT cliente_pkey PRIMARY KEY (clie_id);

ALTER TABLE ONLY public.compra
    ADD CONSTRAINT compra_pkey PRIMARY KEY (comp_id);

ALTER TABLE ONLY public.detalle_compra
    ADD CONSTRAINT detalle_compra_pkey PRIMARY KEY (dcom_id);

ALTER TABLE ONLY public.detalle_pedido_pendiente
    ADD CONSTRAINT detalle_pedido_pendiente_pkey PRIMARY KEY (dppe_id);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT detalle_venta_pkey PRIMARY KEY (dven_id);

ALTER TABLE ONLY public.insumo
    ADD CONSTRAINT insumo_insu_nombre_key UNIQUE (insu_nombre);

ALTER TABLE ONLY public.insumo
    ADD CONSTRAINT insumo_pkey PRIMARY KEY (insu_id);

ALTER TABLE ONLY public.metodo_pago
    ADD CONSTRAINT metodo_pago_meto_nombre_key UNIQUE (meto_nombre);

ALTER TABLE ONLY public.metodo_pago
    ADD CONSTRAINT metodo_pago_pkey PRIMARY KEY (meto_id);

ALTER TABLE ONLY public.movimiento_inventario
    ADD CONSTRAINT movimiento_inventario_pkey PRIMARY KEY (minv_id);

ALTER TABLE ONLY public.pago
    ADD CONSTRAINT pago_pkey PRIMARY KEY (pago_id);

ALTER TABLE ONLY public.pedido_pendiente
    ADD CONSTRAINT pedido_pendiente_pkey PRIMARY KEY (ppen_id);

ALTER TABLE ONLY public.producto_insumo
    ADD CONSTRAINT producto_insumo_pkey PRIMARY KEY (pins_id);

ALTER TABLE ONLY public.producto
    ADD CONSTRAINT producto_pkey PRIMARY KEY (prod_id);

ALTER TABLE ONLY public.producto
    ADD CONSTRAINT producto_prod_nombre_key UNIQUE (prod_nombre);

ALTER TABLE ONLY public.proveedor
    ADD CONSTRAINT proveedor_pkey PRIMARY KEY (prov_id);

ALTER TABLE ONLY public.rol
    ADD CONSTRAINT rol_pkey PRIMARY KEY (role_id);

ALTER TABLE ONLY public.rol
    ADD CONSTRAINT rol_role_nombre_key UNIQUE (role_nombre);

ALTER TABLE ONLY public.detalle_compra
    ADD CONSTRAINT uq_dcom_comp_insu UNIQUE (dcom_comp_id, dcom_insu_id);

ALTER TABLE ONLY public.detalle_pedido_pendiente
    ADD CONSTRAINT uq_dppe_ped_prod UNIQUE (dppe_ppen_id, dppe_prod_id);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT uq_dven_vent_prod UNIQUE (dven_vent_id, dven_prod_id);

ALTER TABLE ONLY public.producto_insumo
    ADD CONSTRAINT uq_pins_prod_insu UNIQUE (pins_prod_id, pins_insu_id);

ALTER TABLE ONLY public.usuario
    ADD CONSTRAINT usuario_pkey PRIMARY KEY (usua_id);

ALTER TABLE ONLY public.usuario
    ADD CONSTRAINT usuario_usua_email_key UNIQUE (usua_email);

ALTER TABLE ONLY public.usuario
    ADD CONSTRAINT usuario_usua_username_key UNIQUE (usua_username);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT venta_pkey PRIMARY KEY (vent_id);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT venta_vent_ppen_id_key UNIQUE (vent_ppen_id);

-- ======================================================================
-- ÍNDICES
-- ======================================================================

CREATE INDEX idx_cliente_email ON public.cliente USING btree (clie_email);

CREATE INDEX idx_detalle_venta_vent_id ON public.detalle_venta USING btree (dven_vent_id);

CREATE INDEX idx_movinv_fecha ON public.movimiento_inventario USING btree (minv_fecha_movimiento);

CREATE INDEX idx_pago_vent_id ON public.pago USING btree (pago_vent_id);

CREATE INDEX idx_venta_fecha ON public.venta USING btree (vent_fecha_venta);

CREATE INDEX ix_comp_prov ON public.compra USING btree (comp_prov_id);

CREATE INDEX ix_comp_usua ON public.compra USING btree (comp_usua_id);

CREATE INDEX ix_dcom_insu ON public.detalle_compra USING btree (dcom_insu_id);

CREATE INDEX ix_dppe_prod ON public.detalle_pedido_pendiente USING btree (dppe_prod_id);

CREATE INDEX ix_dven_prod ON public.detalle_venta USING btree (dven_prod_id);

CREATE INDEX ix_minv_dcom ON public.movimiento_inventario USING btree (minv_dcom_id);

CREATE INDEX ix_minv_dven ON public.movimiento_inventario USING btree (minv_dven_id);

CREATE INDEX ix_minv_insu ON public.movimiento_inventario USING btree (minv_insu_id, minv_fecha_movimiento);

CREATE INDEX ix_minv_usua ON public.movimiento_inventario USING btree (minv_usua_id);

CREATE INDEX ix_pago_meto ON public.pago USING btree (pago_meto_id);

CREATE INDEX ix_pago_vent ON public.pago USING btree (pago_vent_id);

CREATE INDEX ix_pins_insu ON public.producto_insumo USING btree (pins_insu_id);

CREATE INDEX ix_ppen_clie ON public.pedido_pendiente USING btree (ppen_clie_id);

CREATE INDEX ix_ppen_usua ON public.pedido_pendiente USING btree (ppen_usua_id);

CREATE INDEX ix_prod_cate ON public.producto USING btree (prod_cate_id);

CREATE INDEX ix_usua_role ON public.usuario USING btree (usua_role_id);

CREATE INDEX ix_vent_caja ON public.venta USING btree (vent_caja_id);

CREATE INDEX ix_vent_clie ON public.venta USING btree (vent_clie_id);

CREATE INDEX ix_vent_fecha ON public.venta USING btree (vent_fecha_venta);

CREATE INDEX ix_vent_usua ON public.venta USING btree (vent_usua_id);

CREATE UNIQUE INDEX uq_caja_abierta_por_usuario ON public.caja USING btree (caja_usua_id) WHERE ((caja_estado)::text = 'Abierta'::text);

-- ======================================================================
-- FUNCIONES y funciones de TRIGGER (incluye las de auditoría fn_aud_*)
-- ======================================================================

CREATE FUNCTION public.fn_aud_caja() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_caja (caja_id, caja_usua_id, caja_fecha_apertura, caja_monto_inicial, caja_fecha_cierre, caja_monto_final, caja_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.caja_id, NEW.caja_usua_id, NEW.caja_fecha_apertura, NEW.caja_monto_inicial, NEW.caja_fecha_cierre, NEW.caja_monto_final, NEW.caja_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_caja (caja_id, caja_usua_id, caja_fecha_apertura, caja_monto_inicial, caja_fecha_cierre, caja_monto_final, caja_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.caja_id, NEW.caja_usua_id, NEW.caja_fecha_apertura, NEW.caja_monto_inicial, NEW.caja_fecha_cierre, NEW.caja_monto_final, NEW.caja_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_caja (caja_id, caja_usua_id, caja_fecha_apertura, caja_monto_inicial, caja_fecha_cierre, caja_monto_final, caja_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.caja_id, OLD.caja_usua_id, OLD.caja_fecha_apertura, OLD.caja_monto_inicial, OLD.caja_fecha_cierre, OLD.caja_monto_final, OLD.caja_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_categoria_producto() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_categoria_producto (cate_id, cate_nombre, cate_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.cate_id, NEW.cate_nombre, NEW.cate_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_categoria_producto (cate_id, cate_nombre, cate_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.cate_id, NEW.cate_nombre, NEW.cate_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_categoria_producto (cate_id, cate_nombre, cate_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.cate_id, OLD.cate_nombre, OLD.cate_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_cliente() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN 
IF TG_OP ='INSERT' THEN
INSERT INTO public.aud_cliente (clie_id, clie_nombre, clie_telefono, clie_email, clie_direccion, clie_fecha_registro, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.clie_id, NEW.clie_nombre, NEW.clie_telefono, NEW.clie_email, NEW.clie_direccion, NEW.clie_fecha_registro, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_cliente (clie_id, clie_nombre, clie_telefono, clie_email, clie_direccion, clie_fecha_registro, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.clie_id, NEW.clie_nombre, NEW.clie_telefono, NEW.clie_email, NEW.clie_direccion, NEW.clie_fecha_registro, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_cliente (clie_id, clie_nombre, clie_telefono, clie_email, clie_direccion, clie_fecha_registro, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.clie_id, OLD.clie_nombre, OLD.clie_telefono, OLD.clie_email, OLD.clie_direccion, OLD.clie_fecha_registro, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_compra() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_compra (comp_id, comp_prov_id, comp_usua_id, comp_fecha_compra, comp_total_compra, comp_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.comp_id, NEW.comp_prov_id, NEW.comp_usua_id, NEW.comp_fecha_compra, NEW.comp_total_compra, NEW.comp_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_compra (comp_id, comp_prov_id, comp_usua_id, comp_fecha_compra, comp_total_compra, comp_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.comp_id, NEW.comp_prov_id, NEW.comp_usua_id, NEW.comp_fecha_compra, NEW.comp_total_compra, NEW.comp_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_compra (comp_id, comp_prov_id, comp_usua_id, comp_fecha_compra, comp_total_compra, comp_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.comp_id, OLD.comp_prov_id, OLD.comp_usua_id, OLD.comp_fecha_compra, OLD.comp_total_compra, OLD.comp_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_detalle_compra() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_detalle_compra (dcom_id, dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario, dcom_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dcom_id, NEW.dcom_comp_id, NEW.dcom_insu_id, NEW.dcom_cantidad, NEW.dcom_costo_unitario, NEW.dcom_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_detalle_compra (dcom_id, dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario, dcom_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dcom_id, NEW.dcom_comp_id, NEW.dcom_insu_id, NEW.dcom_cantidad, NEW.dcom_costo_unitario, NEW.dcom_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_detalle_compra (dcom_id, dcom_comp_id, dcom_insu_id, dcom_cantidad, dcom_costo_unitario, dcom_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.dcom_id, OLD.dcom_comp_id, OLD.dcom_insu_id, OLD.dcom_cantidad, OLD.dcom_costo_unitario, OLD.dcom_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_detalle_pedido_pendiente() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_detalle_pedido_pendiente (dppe_id, dppe_ppen_id, dppe_prod_id, dppe_cantidad, dppe_precio_unitario, dppe_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dppe_id, NEW.dppe_ppen_id, NEW.dppe_prod_id, NEW.dppe_cantidad, NEW.dppe_precio_unitario, NEW.dppe_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_detalle_pedido_pendiente (dppe_id, dppe_ppen_id, dppe_prod_id, dppe_cantidad, dppe_precio_unitario, dppe_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dppe_id, NEW.dppe_ppen_id, NEW.dppe_prod_id, NEW.dppe_cantidad, NEW.dppe_precio_unitario, NEW.dppe_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_detalle_pedido_pendiente (dppe_id, dppe_ppen_id, dppe_prod_id, dppe_cantidad, dppe_precio_unitario, dppe_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.dppe_id, OLD.dppe_ppen_id, OLD.dppe_prod_id, OLD.dppe_cantidad, OLD.dppe_precio_unitario, OLD.dppe_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_detalle_venta() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_detalle_venta (dven_id, dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario, dven_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dven_id, NEW.dven_vent_id, NEW.dven_prod_id, NEW.dven_cantidad, NEW.dven_precio_unitario, NEW.dven_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_detalle_venta (dven_id, dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario, dven_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.dven_id, NEW.dven_vent_id, NEW.dven_prod_id, NEW.dven_cantidad, NEW.dven_precio_unitario, NEW.dven_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_detalle_venta (dven_id, dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario, dven_subtotal, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.dven_id, OLD.dven_vent_id, OLD.dven_prod_id, OLD.dven_cantidad, OLD.dven_precio_unitario, OLD.dven_subtotal, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_insumo() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_insumo (insu_id, insu_nombre, insu_unidad_medida, insu_stock_actual, insu_stock_minimo, insu_costo_unitario, insu_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.insu_id, NEW.insu_nombre, NEW.insu_unidad_medida, NEW.insu_stock_actual, NEW.insu_stock_minimo, NEW.insu_costo_unitario, NEW.insu_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_insumo (insu_id, insu_nombre, insu_unidad_medida, insu_stock_actual, insu_stock_minimo, insu_costo_unitario, insu_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.insu_id, NEW.insu_nombre, NEW.insu_unidad_medida, NEW.insu_stock_actual, NEW.insu_stock_minimo, NEW.insu_costo_unitario, NEW.insu_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_insumo (insu_id, insu_nombre, insu_unidad_medida, insu_stock_actual, insu_stock_minimo, insu_costo_unitario, insu_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.insu_id, OLD.insu_nombre, OLD.insu_unidad_medida, OLD.insu_stock_actual, OLD.insu_stock_minimo, OLD.insu_costo_unitario, OLD.insu_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_metodo_pago() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_metodo_pago (meto_id, meto_nombre, meto_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.meto_id, NEW.meto_nombre, NEW.meto_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_metodo_pago (meto_id, meto_nombre, meto_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.meto_id, NEW.meto_nombre, NEW.meto_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_metodo_pago (meto_id, meto_nombre, meto_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.meto_id, OLD.meto_nombre, OLD.meto_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_movimiento_inventario() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_movimiento_inventario (minv_id, minv_insu_id, minv_usua_id, minv_tipo_movimiento, minv_cantidad, minv_motivo, minv_fecha_movimiento, minv_dcom_id, minv_dven_id, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.minv_id, NEW.minv_insu_id, NEW.minv_usua_id, NEW.minv_tipo_movimiento, NEW.minv_cantidad, NEW.minv_motivo, NEW.minv_fecha_movimiento, NEW.minv_dcom_id, NEW.minv_dven_id, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_movimiento_inventario (minv_id, minv_insu_id, minv_usua_id, minv_tipo_movimiento, minv_cantidad, minv_motivo, minv_fecha_movimiento, minv_dcom_id, minv_dven_id, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.minv_id, NEW.minv_insu_id, NEW.minv_usua_id, NEW.minv_tipo_movimiento, NEW.minv_cantidad, NEW.minv_motivo, NEW.minv_fecha_movimiento, NEW.minv_dcom_id, NEW.minv_dven_id, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_movimiento_inventario (minv_id, minv_insu_id, minv_usua_id, minv_tipo_movimiento, minv_cantidad, minv_motivo, minv_fecha_movimiento, minv_dcom_id, minv_dven_id, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.minv_id, OLD.minv_insu_id, OLD.minv_usua_id, OLD.minv_tipo_movimiento, OLD.minv_cantidad, OLD.minv_motivo, OLD.minv_fecha_movimiento, OLD.minv_dcom_id, OLD.minv_dven_id, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_pago() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_pago (pago_id, pago_vent_id, pago_meto_id, pago_monto, pago_fecha_pago, pago_referencia, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.pago_id, NEW.pago_vent_id, NEW.pago_meto_id, NEW.pago_monto, NEW.pago_fecha_pago, NEW.pago_referencia, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_pago (pago_id, pago_vent_id, pago_meto_id, pago_monto, pago_fecha_pago, pago_referencia, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.pago_id, NEW.pago_vent_id, NEW.pago_meto_id, NEW.pago_monto, NEW.pago_fecha_pago, NEW.pago_referencia, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_pago (pago_id, pago_vent_id, pago_meto_id, pago_monto, pago_fecha_pago, pago_referencia, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.pago_id, OLD.pago_vent_id, OLD.pago_meto_id, OLD.pago_monto, OLD.pago_fecha_pago, OLD.pago_referencia, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_pedido_pendiente() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_pedido_pendiente (ppen_id, ppen_clie_id, ppen_usua_id, ppen_fecha_pedido, ppen_fecha_estimada, ppen_total_estimado, ppen_estado, ppen_observaciones, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.ppen_id, NEW.ppen_clie_id, NEW.ppen_usua_id, NEW.ppen_fecha_pedido, NEW.ppen_fecha_estimada, NEW.ppen_total_estimado, NEW.ppen_estado, NEW.ppen_observaciones, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_pedido_pendiente (ppen_id, ppen_clie_id, ppen_usua_id, ppen_fecha_pedido, ppen_fecha_estimada, ppen_total_estimado, ppen_estado, ppen_observaciones, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.ppen_id, NEW.ppen_clie_id, NEW.ppen_usua_id, NEW.ppen_fecha_pedido, NEW.ppen_fecha_estimada, NEW.ppen_total_estimado, NEW.ppen_estado, NEW.ppen_observaciones, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_pedido_pendiente (ppen_id, ppen_clie_id, ppen_usua_id, ppen_fecha_pedido, ppen_fecha_estimada, ppen_total_estimado, ppen_estado, ppen_observaciones, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.ppen_id, OLD.ppen_clie_id, OLD.ppen_usua_id, OLD.ppen_fecha_pedido, OLD.ppen_fecha_estimada, OLD.ppen_total_estimado, OLD.ppen_estado, OLD.ppen_observaciones, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_producto() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_producto (prod_id, prod_cate_id, prod_nombre, prod_descripcion, prod_precio_venta, prod_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prod_id, NEW.prod_cate_id, NEW.prod_nombre, NEW.prod_descripcion, NEW.prod_precio_venta, NEW.prod_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_producto (prod_id, prod_cate_id, prod_nombre, prod_descripcion, prod_precio_venta, prod_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prod_id, NEW.prod_cate_id, NEW.prod_nombre, NEW.prod_descripcion, NEW.prod_precio_venta, NEW.prod_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_producto (prod_id, prod_cate_id, prod_nombre, prod_descripcion, prod_precio_venta, prod_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.prod_id, OLD.prod_cate_id, OLD.prod_nombre, OLD.prod_descripcion, OLD.prod_precio_venta, OLD.prod_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_producto_insumo() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_producto_insumo (pins_id, pins_prod_id, pins_insu_id, pins_cantidad_requerida, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.pins_id, NEW.pins_prod_id, NEW.pins_insu_id, NEW.pins_cantidad_requerida, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_producto_insumo (pins_id, pins_prod_id, pins_insu_id, pins_cantidad_requerida, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.pins_id, NEW.pins_prod_id, NEW.pins_insu_id, NEW.pins_cantidad_requerida, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_producto_insumo (pins_id, pins_prod_id, pins_insu_id, pins_cantidad_requerida, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.pins_id, OLD.pins_prod_id, OLD.pins_insu_id, OLD.pins_cantidad_requerida, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_proveedor() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prov_id, NEW.prov_nombre, NEW.prov_telefono, NEW.prov_email, NEW.prov_direccion, NEW.prov_contacto, NEW.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prov_id, NEW.prov_nombre, NEW.prov_telefono, NEW.prov_email, NEW.prov_direccion, NEW.prov_contacto, NEW.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.prov_id, OLD.prov_nombre, OLD.prov_telefono, OLD.prov_email, OLD.prov_direccion, OLD.prov_contacto, OLD.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_proveeedor() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN 
IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prov_id, NEW.prov_nombre, NEW.prov_telefono, NEW.prov_email, NEW.prov_direccion, NEW.prov_contacto, NEW.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.prov_id, NEW.prov_nombre, NEW.prov_telefono, NEW.prov_email, NEW.prov_direccion, NEW.prov_contacto, NEW.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_proveedor (prov_id, prov_nombre, prov_telefono, prov_email, prov_direccion, prov_contacto, prov_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.prov_id, OLD.prov_nombre, OLD.prov_telefono, OLD.prov_email, OLD.prov_direccion, OLD.prov_contacto, OLD.prov_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_rol() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_rol (role_id, role_nombre, role_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.role_id, NEW.role_nombre, NEW.role_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_rol (role_id, role_nombre, role_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.role_id, NEW.role_nombre, NEW.role_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_rol (role_id, role_nombre, role_descripcion, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.role_id, OLD.role_nombre, OLD.role_descripcion, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_usuario() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_usuario (usua_id, usua_role_id, usua_nombre, usua_apellido, usua_email, usua_username, usua_password_hash, usua_estado, usua_fecha_creacion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.usua_id, NEW.usua_role_id, NEW.usua_nombre, NEW.usua_apellido, NEW.usua_email, NEW.usua_username, NEW.usua_password_hash, NEW.usua_estado, NEW.usua_fecha_creacion, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_usuario (usua_id, usua_role_id, usua_nombre, usua_apellido, usua_email, usua_username, usua_password_hash, usua_estado, usua_fecha_creacion, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.usua_id, NEW.usua_role_id, NEW.usua_nombre, NEW.usua_apellido, NEW.usua_email, NEW.usua_username, NEW.usua_password_hash, NEW.usua_estado, NEW.usua_fecha_creacion, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_usuario (usua_id, usua_role_id, usua_nombre, usua_apellido, usua_email, usua_username, usua_password_hash, usua_estado, usua_fecha_creacion, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.usua_id, OLD.usua_role_id, OLD.usua_nombre, OLD.usua_apellido, OLD.usua_email, OLD.usua_username, OLD.usua_password_hash, OLD.usua_estado, OLD.usua_fecha_creacion, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_aud_venta() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
	IF TG_OP = 'INSERT' THEN
		INSERT INTO public.aud_venta (vent_id, vent_clie_id, vent_usua_id, vent_caja_id, vent_ppen_id, vent_fecha_venta, vent_total_venta, vent_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.vent_id, NEW.vent_clie_id, NEW.vent_usua_id, NEW.vent_caja_id, NEW.vent_ppen_id, NEW.vent_fecha_venta, NEW.vent_total_venta, NEW.vent_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'I');
		RETURN NEW;
	ELSIF TG_OP = 'UPDATE' THEN
		INSERT INTO public.aud_venta (vent_id, vent_clie_id, vent_usua_id, vent_caja_id, vent_ppen_id, vent_fecha_venta, vent_total_venta, vent_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (NEW.vent_id, NEW.vent_clie_id, NEW.vent_usua_id, NEW.vent_caja_id, NEW.vent_ppen_id, NEW.vent_fecha_venta, NEW.vent_total_venta, NEW.vent_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'U');
		RETURN NEW;
	ELSIF TG_OP = 'DELETE' THEN
		INSERT INTO public.aud_venta (vent_id, vent_clie_id, vent_usua_id, vent_caja_id, vent_ppen_id, vent_fecha_venta, vent_total_venta, vent_estado, fecha_operacion, usuario_operacion, operacion)
		VALUES (OLD.vent_id, OLD.vent_clie_id, OLD.vent_usua_id, OLD.vent_caja_id, OLD.vent_ppen_id, OLD.vent_fecha_venta, OLD.vent_total_venta, OLD.vent_estado, CURRENT_TIMESTAMP, CURRENT_USER, 'D');
		RETURN OLD;
	END IF;
	RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_dcom_entrada_insumo() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    INSERT INTO movimiento_inventario (minv_insu_id, minv_usua_id, minv_tipo_movimiento,
                                       minv_cantidad, minv_motivo, minv_dcom_id)
    SELECT NEW.dcom_insu_id, c.comp_usua_id, 'Entrada', NEW.dcom_cantidad,
           'Compra #' || c.comp_id, NEW.dcom_id
      FROM compra c WHERE c.comp_id = NEW.dcom_comp_id;

    UPDATE insumo SET insu_costo_unitario = NEW.dcom_costo_unitario   -- último costo
     WHERE insu_id = NEW.dcom_insu_id;

    UPDATE compra SET comp_total_compra = comp_total_compra + NEW.dcom_subtotal
     WHERE comp_id = NEW.dcom_comp_id;
    RETURN NEW;
END;
$$;

CREATE FUNCTION public.fn_dppe_total() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    UPDATE pedido_pendiente
       SET ppen_total_estimado = (SELECT COALESCE(SUM(dppe_subtotal),0)
                                    FROM detalle_pedido_pendiente
                                   WHERE dppe_ppen_id = COALESCE(NEW.dppe_ppen_id, OLD.dppe_ppen_id))
     WHERE ppen_id = COALESCE(NEW.dppe_ppen_id, OLD.dppe_ppen_id);
    RETURN NULL;
END;
$$;

CREATE FUNCTION public.fn_dven_salida_insumos() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM producto_insumo WHERE pins_prod_id = NEW.dven_prod_id) THEN
        RAISE EXCEPTION 'El producto % no tiene receta (producto_insumo) registrada', NEW.dven_prod_id;
    END IF;

    INSERT INTO movimiento_inventario (minv_insu_id, minv_usua_id, minv_tipo_movimiento,
                                       minv_cantidad, minv_motivo, minv_dven_id)
    SELECT pi.pins_insu_id, v.vent_usua_id, 'Salida',
           pi.pins_cantidad_requerida * NEW.dven_cantidad,
           'Venta #' || v.vent_id, NEW.dven_id
      FROM producto_insumo pi
      JOIN venta v ON v.vent_id = NEW.dven_vent_id
     WHERE pi.pins_prod_id = NEW.dven_prod_id;

    UPDATE venta SET vent_total_venta = vent_total_venta + NEW.dven_subtotal
     WHERE vent_id = NEW.dven_vent_id;
    RETURN NEW;
END;
$$;

CREATE FUNCTION public.fn_minv_actualiza_stock() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF NEW.minv_tipo_movimiento IN ('Entrada','Ajuste+') THEN
        UPDATE insumo SET insu_stock_actual = insu_stock_actual + NEW.minv_cantidad
         WHERE insu_id = NEW.minv_insu_id;
    ELSE
        UPDATE insumo SET insu_stock_actual = insu_stock_actual - NEW.minv_cantidad
         WHERE insu_id = NEW.minv_insu_id
           AND insu_stock_actual >= NEW.minv_cantidad;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Stock insuficiente del insumo % (se requieren %)',
                (SELECT insu_nombre FROM insumo WHERE insu_id = NEW.minv_insu_id), NEW.minv_cantidad;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION public.fn_total_pagos_venta(p_vent_id integer) RETURNS numeric
    LANGUAGE plpgsql
    AS $$
DECLARE
    total_pagos NUMERIC;
BEGIN
    SELECT COALESCE(SUM(pago_monto), 0) INTO total_pagos
    FROM pago
    WHERE pago_vent_id = p_vent_id;
    
    RETURN total_pagos;
END;
$$;

CREATE FUNCTION public.fn_total_ventas_registradas() RETURNS integer
    LANGUAGE plpgsql
    AS $$
DECLARE 
    total_ventas INT;
BEGIN 
    SELECT COUNT(*) INTO total_ventas
    FROM venta;
    
    RETURN total_ventas;
END;
$$;

CREATE FUNCTION public.fn_valor_total_venta_productos(p_vent_id integer) RETURNS numeric
    LANGUAGE plpgsql
    AS $$
DECLARE
    total_calculado NUMERIC;
BEGIN
    SELECT COALESCE(SUM(dven_cantidad * dven_precio_unitario), 0) INTO total_calculado
    FROM detalle_venta
    WHERE dven_vent_id = p_vent_id;
    
    RETURN total_calculado;
END;
$$;

-- ======================================================================
-- PROCEDIMIENTOS ALMACENADOS
-- ======================================================================

CREATE PROCEDURE public.sp_actualizar_inventario(IN p_insu_id integer, IN p_cantidad_adicional numeric)
    LANGUAGE plpgsql
    AS $$
BEGIN

    IF p_cantidad_adicional <= 0 THEN
        RAISE EXCEPTION 'La cantidad adicional debe ser mayor que cero';
    END IF;


    IF NOT EXISTS (SELECT 1 FROM public.insumo WHERE insu_id = p_insu_id) THEN
        RAISE EXCEPTION 'El insumo con ID % no existe', p_insu_id;
    END IF;


    UPDATE public.insumo
    SET insu_stock_actual = insu_stock_actual + p_cantidad_adicional
    WHERE insu_id = p_insu_id;
END;
$$;

CREATE PROCEDURE public.sp_registrar_helado(IN p_nombre character varying, IN p_sabor character varying, IN p_precio numeric, IN p_cantidad numeric, IN p_cate_id integer)
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_prod_id INT;
BEGIN
    IF p_precio <= 0 THEN
        RAISE EXCEPTION 'El precio del helado debe ser mayor que cero. Valor recibido: %', p_precio;
    END IF;

    INSERT INTO public.producto (prod_cate_id, prod_nombre, prod_descripcion, prod_precio_venta, prod_estado)
    VALUES (p_cate_id, p_nombre, 'Sabor: ' || p_sabor, p_precio, 'Activo')
    RETURNING prod_id INTO v_prod_id;

END;
$$;

CREATE PROCEDURE public.sp_registrar_venta(IN p_clie_id integer, IN p_usua_id integer, IN p_caja_id integer, IN p_prod_id integer, IN p_cantidad integer)
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_precio NUMERIC;
    v_total NUMERIC;
    v_vent_id INT;
BEGIN
    -- Obtener el precio del producto
    SELECT prod_precio_venta INTO v_precio
    FROM public.producto
    WHERE prod_id = p_prod_id;

    IF v_precio IS NULL THEN
        RAISE EXCEPTION 'El producto no existe o no está disponible';
    END IF;

    v_total := p_cantidad * v_precio;

    INSERT INTO public.venta(vent_clie_id, vent_usua_id, vent_caja_id, vent_total_venta, vent_estado)
    VALUES (p_clie_id, p_usua_id, p_caja_id, v_total, 'Completada')
    RETURNING vent_id INTO v_vent_id;

    INSERT INTO public.detalle_venta(dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario)
    VALUES (v_vent_id, p_prod_id, p_cantidad, v_precio);


    UPDATE public.insumo i
    SET insu_stock_actual = insu_stock_actual - (pi.pins_cantidad_requerida * p_cantidad)
    FROM public.producto_insumo pi
    WHERE pi.pins_prod_id = p_prod_id AND pi.pins_insu_id = i.insu_id;

END;
$$;

-- ======================================================================
-- DISPARADORES (TRIGGERS)
-- ======================================================================

CREATE TRIGGER tg_dcom_entrada_insumo AFTER INSERT ON public.detalle_compra FOR EACH ROW EXECUTE FUNCTION public.fn_dcom_entrada_insumo();

CREATE TRIGGER tg_dppe_total AFTER INSERT OR DELETE OR UPDATE ON public.detalle_pedido_pendiente FOR EACH ROW EXECUTE FUNCTION public.fn_dppe_total();

CREATE TRIGGER tg_dven_salida_insumos AFTER INSERT ON public.detalle_venta FOR EACH ROW EXECUTE FUNCTION public.fn_dven_salida_insumos();

CREATE TRIGGER tg_minv_actualiza_stock AFTER INSERT ON public.movimiento_inventario FOR EACH ROW EXECUTE FUNCTION public.fn_minv_actualiza_stock();

CREATE TRIGGER trg_aud_caja AFTER INSERT OR DELETE OR UPDATE ON public.caja FOR EACH ROW EXECUTE FUNCTION public.fn_aud_caja();

CREATE TRIGGER trg_aud_categoria_producto AFTER INSERT OR DELETE OR UPDATE ON public.categoria_producto FOR EACH ROW EXECUTE FUNCTION public.fn_aud_categoria_producto();

CREATE TRIGGER trg_aud_cliente AFTER INSERT OR DELETE OR UPDATE ON public.cliente FOR EACH ROW EXECUTE FUNCTION public.fn_aud_cliente();

CREATE TRIGGER trg_aud_compra AFTER INSERT OR DELETE OR UPDATE ON public.compra FOR EACH ROW EXECUTE FUNCTION public.fn_aud_compra();

CREATE TRIGGER trg_aud_detalle_compra AFTER INSERT OR DELETE OR UPDATE ON public.detalle_compra FOR EACH ROW EXECUTE FUNCTION public.fn_aud_detalle_compra();

CREATE TRIGGER trg_aud_detalle_pedido_pendiente AFTER INSERT OR DELETE OR UPDATE ON public.detalle_pedido_pendiente FOR EACH ROW EXECUTE FUNCTION public.fn_aud_detalle_pedido_pendiente();

CREATE TRIGGER trg_aud_detalle_venta AFTER INSERT OR DELETE OR UPDATE ON public.detalle_venta FOR EACH ROW EXECUTE FUNCTION public.fn_aud_detalle_venta();

CREATE TRIGGER trg_aud_insumo AFTER INSERT OR DELETE OR UPDATE ON public.insumo FOR EACH ROW EXECUTE FUNCTION public.fn_aud_insumo();

CREATE TRIGGER trg_aud_metodo_pago AFTER INSERT OR DELETE OR UPDATE ON public.metodo_pago FOR EACH ROW EXECUTE FUNCTION public.fn_aud_metodo_pago();

CREATE TRIGGER trg_aud_movimiento_inventario AFTER INSERT OR DELETE OR UPDATE ON public.movimiento_inventario FOR EACH ROW EXECUTE FUNCTION public.fn_aud_movimiento_inventario();

CREATE TRIGGER trg_aud_pago AFTER INSERT OR DELETE OR UPDATE ON public.pago FOR EACH ROW EXECUTE FUNCTION public.fn_aud_pago();

CREATE TRIGGER trg_aud_pedido_pendiente AFTER INSERT OR DELETE OR UPDATE ON public.pedido_pendiente FOR EACH ROW EXECUTE FUNCTION public.fn_aud_pedido_pendiente();

CREATE TRIGGER trg_aud_producto AFTER INSERT OR DELETE OR UPDATE ON public.producto FOR EACH ROW EXECUTE FUNCTION public.fn_aud_producto();

CREATE TRIGGER trg_aud_producto_insumo AFTER INSERT OR DELETE OR UPDATE ON public.producto_insumo FOR EACH ROW EXECUTE FUNCTION public.fn_aud_producto_insumo();

CREATE TRIGGER trg_aud_proveedor AFTER INSERT OR DELETE OR UPDATE ON public.proveedor FOR EACH ROW EXECUTE FUNCTION public.fn_aud_proveedor();

CREATE TRIGGER trg_aud_rol AFTER INSERT OR DELETE OR UPDATE ON public.rol FOR EACH ROW EXECUTE FUNCTION public.fn_aud_rol();

CREATE TRIGGER trg_aud_usuario AFTER INSERT OR DELETE OR UPDATE ON public.usuario FOR EACH ROW EXECUTE FUNCTION public.fn_aud_usuario();

CREATE TRIGGER trg_aud_venta AFTER INSERT OR DELETE OR UPDATE ON public.venta FOR EACH ROW EXECUTE FUNCTION public.fn_aud_venta();

-- ======================================================================
-- CLAVES FORÁNEAS (relaciones)
-- ======================================================================

ALTER TABLE ONLY public.caja
    ADD CONSTRAINT fk_caja_usuario FOREIGN KEY (caja_usua_id) REFERENCES public.usuario(usua_id);

ALTER TABLE ONLY public.compra
    ADD CONSTRAINT fk_comp_proveedor FOREIGN KEY (comp_prov_id) REFERENCES public.proveedor(prov_id);

ALTER TABLE ONLY public.compra
    ADD CONSTRAINT fk_comp_usuario FOREIGN KEY (comp_usua_id) REFERENCES public.usuario(usua_id);

ALTER TABLE ONLY public.detalle_compra
    ADD CONSTRAINT fk_dcom_compra FOREIGN KEY (dcom_comp_id) REFERENCES public.compra(comp_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.detalle_compra
    ADD CONSTRAINT fk_dcom_insumo FOREIGN KEY (dcom_insu_id) REFERENCES public.insumo(insu_id);

ALTER TABLE ONLY public.detalle_pedido_pendiente
    ADD CONSTRAINT fk_dppe_pedido FOREIGN KEY (dppe_ppen_id) REFERENCES public.pedido_pendiente(ppen_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.detalle_pedido_pendiente
    ADD CONSTRAINT fk_dppe_producto FOREIGN KEY (dppe_prod_id) REFERENCES public.producto(prod_id);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT fk_dven_producto FOREIGN KEY (dven_prod_id) REFERENCES public.producto(prod_id);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT fk_dven_venta FOREIGN KEY (dven_vent_id) REFERENCES public.venta(vent_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.movimiento_inventario
    ADD CONSTRAINT fk_minv_dcom FOREIGN KEY (minv_dcom_id) REFERENCES public.detalle_compra(dcom_id) ON DELETE SET NULL;

ALTER TABLE ONLY public.movimiento_inventario
    ADD CONSTRAINT fk_minv_dven FOREIGN KEY (minv_dven_id) REFERENCES public.detalle_venta(dven_id) ON DELETE SET NULL;

ALTER TABLE ONLY public.movimiento_inventario
    ADD CONSTRAINT fk_minv_insumo FOREIGN KEY (minv_insu_id) REFERENCES public.insumo(insu_id);

ALTER TABLE ONLY public.movimiento_inventario
    ADD CONSTRAINT fk_minv_usuario FOREIGN KEY (minv_usua_id) REFERENCES public.usuario(usua_id);

ALTER TABLE ONLY public.pago
    ADD CONSTRAINT fk_pago_metodo FOREIGN KEY (pago_meto_id) REFERENCES public.metodo_pago(meto_id);

ALTER TABLE ONLY public.pago
    ADD CONSTRAINT fk_pago_venta FOREIGN KEY (pago_vent_id) REFERENCES public.venta(vent_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.producto_insumo
    ADD CONSTRAINT fk_pins_insumo FOREIGN KEY (pins_insu_id) REFERENCES public.insumo(insu_id);

ALTER TABLE ONLY public.producto_insumo
    ADD CONSTRAINT fk_pins_producto FOREIGN KEY (pins_prod_id) REFERENCES public.producto(prod_id) ON DELETE CASCADE;

ALTER TABLE ONLY public.pedido_pendiente
    ADD CONSTRAINT fk_ppen_cliente FOREIGN KEY (ppen_clie_id) REFERENCES public.cliente(clie_id);

ALTER TABLE ONLY public.pedido_pendiente
    ADD CONSTRAINT fk_ppen_usuario FOREIGN KEY (ppen_usua_id) REFERENCES public.usuario(usua_id);

ALTER TABLE ONLY public.producto
    ADD CONSTRAINT fk_prod_categoria FOREIGN KEY (prod_cate_id) REFERENCES public.categoria_producto(cate_id);

ALTER TABLE ONLY public.usuario
    ADD CONSTRAINT fk_usua_rol FOREIGN KEY (usua_role_id) REFERENCES public.rol(role_id);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT fk_vent_caja FOREIGN KEY (vent_caja_id) REFERENCES public.caja(caja_id);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT fk_vent_cliente FOREIGN KEY (vent_clie_id) REFERENCES public.cliente(clie_id);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT fk_vent_pedido FOREIGN KEY (vent_ppen_id) REFERENCES public.pedido_pendiente(ppen_id);

ALTER TABLE ONLY public.venta
    ADD CONSTRAINT fk_vent_usuario FOREIGN KEY (vent_usua_id) REFERENCES public.usuario(usua_id);
