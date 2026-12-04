-- Esquema reconstruido a partir del diagrama ERD (heladeria.pgerd).
-- Úsalo SOLO en una base de datos vacía. Si ya tienes tus tablas, no lo ejecutes:
-- corre "python herramientas/verificar_bd.py" para compararlas.

CREATE TABLE rol (
    role_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_nombre      varchar(100) NOT NULL UNIQUE,
    role_descripcion varchar(255)
);

CREATE TABLE usuario (
    usua_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usua_role_id        integer NOT NULL REFERENCES rol,
    usua_nombre         varchar(100) NOT NULL,
    usua_apellido       varchar(100) NOT NULL,
    usua_email          varchar(150) UNIQUE,
    usua_username       varchar(100) NOT NULL UNIQUE,
    usua_password_hash  varchar(255) NOT NULL,
    usua_estado         varchar(20) NOT NULL DEFAULT 'ACTIVO',
    usua_fecha_creacion timestamp NOT NULL DEFAULT now()
);

CREATE TABLE cliente (
    clie_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    clie_nombre         varchar(150) NOT NULL,
    clie_telefono       varchar(20),
    clie_email          varchar(150),
    clie_direccion      varchar(255),
    clie_fecha_registro timestamp NOT NULL DEFAULT now()
);

CREATE TABLE proveedor (
    prov_id        integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prov_nombre    varchar(100) NOT NULL,
    prov_telefono  varchar(20),
    prov_email     varchar(150),
    prov_direccion varchar(255),
    prov_contacto  varchar(100),
    prov_estado    varchar(20) NOT NULL DEFAULT 'ACTIVO'
);

CREATE TABLE categoria_producto (
    cate_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cate_nombre      varchar(100) NOT NULL UNIQUE,
    cate_descripcion varchar(255)
);

CREATE TABLE producto (
    prod_id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prod_cate_id      integer NOT NULL REFERENCES categoria_producto,
    prod_nombre       varchar(100) NOT NULL UNIQUE,
    prod_descripcion  varchar(255),
    prod_precio_venta numeric(12,2) NOT NULL CHECK (prod_precio_venta >= 0),
    prod_estado       varchar(20) NOT NULL DEFAULT 'ACTIVO'
);

CREATE TABLE insumo (
    insu_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    insu_nombre         varchar(100) NOT NULL UNIQUE,
    insu_unidad_medida  varchar(20) NOT NULL,
    insu_stock_actual   numeric(12,3) NOT NULL DEFAULT 0 CHECK (insu_stock_actual >= 0),
    insu_stock_minimo   numeric(12,3) NOT NULL DEFAULT 0,
    insu_costo_unitario numeric(12,2) NOT NULL DEFAULT 0,
    insu_estado         varchar(20) NOT NULL DEFAULT 'ACTIVO'
);

CREATE TABLE producto_insumo (
    pins_id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pins_prod_id            integer NOT NULL REFERENCES producto ON DELETE CASCADE,
    pins_insu_id            integer NOT NULL REFERENCES insumo,
    pins_cantidad_requerida numeric(12,3) NOT NULL CHECK (pins_cantidad_requerida > 0),
    UNIQUE (pins_prod_id, pins_insu_id)
);

CREATE TABLE metodo_pago (
    meto_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    meto_nombre      varchar(50) NOT NULL UNIQUE,
    meto_descripcion varchar(255)
);

CREATE TABLE caja (
    caja_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    caja_usua_id        integer NOT NULL REFERENCES usuario,
    caja_fecha_apertura timestamp NOT NULL DEFAULT now(),
    caja_monto_inicial  numeric(12,2) NOT NULL DEFAULT 0,
    caja_fecha_cierre   timestamp,
    caja_monto_final    numeric(12,2),
    caja_estado         varchar(20) NOT NULL DEFAULT 'ABIERTA'
);

CREATE TABLE pedido_pendiente (
    ppen_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ppen_clie_id        integer REFERENCES cliente,
    ppen_usua_id        integer NOT NULL REFERENCES usuario,
    ppen_fecha_pedido   timestamp NOT NULL DEFAULT now(),
    ppen_fecha_estimada timestamp,
    ppen_total_estimado numeric(12,2) NOT NULL DEFAULT 0,
    ppen_estado         varchar(20) NOT NULL DEFAULT 'PENDIENTE',
    ppen_observaciones  varchar(255)
);

CREATE TABLE detalle_pedido_pendiente (
    dppe_id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dppe_ppen_id         integer NOT NULL REFERENCES pedido_pendiente ON DELETE CASCADE,
    dppe_prod_id         integer NOT NULL REFERENCES producto,
    dppe_cantidad        integer NOT NULL CHECK (dppe_cantidad > 0),
    dppe_precio_unitario numeric(12,2) NOT NULL,
    dppe_subtotal        numeric(12,2) NOT NULL
);

CREATE TABLE venta (
    vent_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vent_clie_id     integer REFERENCES cliente,
    vent_usua_id     integer NOT NULL REFERENCES usuario,
    vent_caja_id     integer NOT NULL REFERENCES caja,
    vent_ppen_id     integer UNIQUE REFERENCES pedido_pendiente,
    vent_fecha_venta timestamp NOT NULL DEFAULT now(),
    vent_total_venta numeric(12,2) NOT NULL,
    vent_estado      varchar(20) NOT NULL DEFAULT 'COMPLETADA'
);

CREATE TABLE detalle_venta (
    dven_id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dven_vent_id         integer NOT NULL REFERENCES venta ON DELETE CASCADE,
    dven_prod_id         integer NOT NULL REFERENCES producto,
    dven_cantidad        integer NOT NULL CHECK (dven_cantidad > 0),
    dven_precio_unitario numeric(12,2) NOT NULL,
    dven_subtotal        numeric(12,2) NOT NULL
);

CREATE TABLE pago (
    pago_id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pago_vent_id    integer NOT NULL REFERENCES venta ON DELETE CASCADE,
    pago_meto_id    integer NOT NULL REFERENCES metodo_pago,
    pago_monto      numeric(12,2) NOT NULL CHECK (pago_monto > 0),
    pago_fecha_pago timestamp NOT NULL DEFAULT now(),
    pago_referencia varchar(100)
);

CREATE TABLE compra (
    comp_id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    comp_prov_id      integer NOT NULL REFERENCES proveedor,
    comp_usua_id      integer NOT NULL REFERENCES usuario,
    comp_fecha_compra date NOT NULL DEFAULT current_date,
    comp_total_compra numeric(12,2) NOT NULL DEFAULT 0,
    comp_estado       varchar(20) NOT NULL DEFAULT 'PENDIENTE'
);

CREATE TABLE detalle_compra (
    dcom_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dcom_comp_id        integer NOT NULL REFERENCES compra ON DELETE CASCADE,
    dcom_insu_id        integer NOT NULL REFERENCES insumo,
    dcom_cantidad       numeric(12,3) NOT NULL CHECK (dcom_cantidad > 0),
    dcom_costo_unitario numeric(12,2) NOT NULL,
    dcom_subtotal       numeric(12,2) NOT NULL
);

CREATE TABLE movimiento_inventario (
    minv_id               integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    minv_insu_id          integer NOT NULL REFERENCES insumo,
    minv_usua_id          integer NOT NULL REFERENCES usuario,
    minv_tipo_movimiento  varchar(20) NOT NULL,
    minv_cantidad         numeric(12,3) NOT NULL CHECK (minv_cantidad > 0),
    minv_motivo           varchar(255),
    minv_fecha_movimiento timestamp NOT NULL DEFAULT now(),
    minv_dcom_id          integer REFERENCES detalle_compra,
    minv_dven_id          integer REFERENCES detalle_venta
);
