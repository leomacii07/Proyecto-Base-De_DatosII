-- Objetos adicionales que usa la aplicación. Se pueden ejecutar varias veces sin problema
-- (la aplicación los instala sola al arrancar si faltan; ver main.py y la pestaña Base de datos).
--
-- 1. Auditoría con el usuario real de la aplicación (antes quedaba siempre "postgres").
-- 2. Corrección de sp_registrar_venta (duplicaba el total y el descuento de stock porque los
--    triggers de detalle_venta ya hacen ese trabajo).
-- 3. Procedimientos nuevos: sp_registrar_pago y sp_anular_venta.

-- ---------------------------------------------------------------------------------------------
-- 1. Las funciones fn_aud_* guardan quién hizo el cambio. La aplicación ejecuta, al inicio de cada
--    transacción, SELECT set_config('app.usuario', <usuario>, true). Si no hay valor (por ejemplo
--    al trabajar desde pgAdmin) se sigue usando CURRENT_USER como antes.
-- ---------------------------------------------------------------------------------------------
DO $$
DECLARE
    f record;
    definicion text;
BEGIN
    FOR f IN SELECT p.oid, p.proname
               FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
              WHERE n.nspname = 'public' AND p.proname LIKE 'fn\_aud\_%'
    LOOP
        definicion := pg_get_functiondef(f.oid);
        IF definicion NOT LIKE '%app.usuario%' THEN
            EXECUTE replace(definicion, 'CURRENT_USER',
                            $r$COALESCE(NULLIF(current_setting('app.usuario', true), ''), CURRENT_USER)$r$);
        END IF;
    END LOOP;
END $$;

-- ---------------------------------------------------------------------------------------------
-- 2. sp_registrar_venta corregido. La venta nace con total 0: el trigger tg_dven_salida_insumos
--    suma cada subtotal y registra las salidas de inventario; tg_minv_actualiza_stock descuenta
--    el stock (y rechaza la venta si no alcanza). Mismos parámetros que la versión original.
-- ---------------------------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE public.sp_registrar_venta(
    IN p_clie_id integer, IN p_usua_id integer, IN p_caja_id integer,
    IN p_prod_id integer, IN p_cantidad integer)
LANGUAGE plpgsql
AS $$
DECLARE
    v_precio  NUMERIC;
    v_estado  VARCHAR;
    v_vent_id INT;
BEGIN
    IF p_cantidad IS NULL OR p_cantidad <= 0 THEN
        RAISE EXCEPTION 'La cantidad debe ser mayor que cero';
    END IF;

    SELECT prod_precio_venta, prod_estado INTO v_precio, v_estado
      FROM public.producto WHERE prod_id = p_prod_id;
    IF v_precio IS NULL OR v_estado <> 'Activo' THEN
        RAISE EXCEPTION 'El producto % no existe o está inactivo', p_prod_id;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM public.caja WHERE caja_id = p_caja_id AND caja_estado = 'Abierta') THEN
        RAISE EXCEPTION 'La caja % no existe o no está abierta', p_caja_id;
    END IF;

    INSERT INTO public.venta (vent_clie_id, vent_usua_id, vent_caja_id, vent_total_venta, vent_estado)
    VALUES (p_clie_id, p_usua_id, p_caja_id, 0, 'Completada')
    RETURNING vent_id INTO v_vent_id;

    -- El subtotal es una columna generada; los triggers hacen el resto.
    INSERT INTO public.detalle_venta (dven_vent_id, dven_prod_id, dven_cantidad, dven_precio_unitario)
    VALUES (v_vent_id, p_prod_id, p_cantidad, v_precio);
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 3a. sp_registrar_pago: registra un pago y verifica con las funciones fn_valor_total_venta_productos
--     y fn_total_pagos_venta que no se cobre más de lo que vale la venta.
-- ---------------------------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE public.sp_registrar_pago(
    IN p_vent_id integer, IN p_meto_id integer, IN p_monto numeric,
    IN p_referencia character varying DEFAULT NULL)
LANGUAGE plpgsql
AS $$
DECLARE
    v_estado  VARCHAR;
    v_total   NUMERIC;
    v_pagado  NUMERIC;
BEGIN
    IF p_monto IS NULL OR p_monto <= 0 THEN
        RAISE EXCEPTION 'El monto del pago debe ser mayor que cero';
    END IF;

    SELECT vent_estado INTO v_estado FROM public.venta WHERE vent_id = p_vent_id FOR UPDATE;
    IF v_estado IS NULL THEN
        RAISE EXCEPTION 'La venta % no existe', p_vent_id;
    ELSIF v_estado <> 'Completada' THEN
        RAISE EXCEPTION 'La venta % está %: no admite pagos', p_vent_id, v_estado;
    END IF;

    v_total  := public.fn_valor_total_venta_productos(p_vent_id);
    v_pagado := public.fn_total_pagos_venta(p_vent_id);
    IF v_pagado + p_monto > v_total THEN
        RAISE EXCEPTION 'El pago de % excede el saldo de la venta % (total %, pagado %)',
            p_monto, p_vent_id, v_total, v_pagado;
    END IF;

    INSERT INTO public.pago (pago_vent_id, pago_meto_id, pago_monto, pago_referencia)
    VALUES (p_vent_id, p_meto_id, p_monto, p_referencia);
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 3b. sp_anular_venta: devuelve al inventario exactamente lo que salió (con movimientos de
--     «Entrada» que el trigger convierte en stock) y marca la venta como anulada.
-- ---------------------------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE public.sp_anular_venta(IN p_vent_id integer, IN p_usua_id integer)
LANGUAGE plpgsql
AS $$
DECLARE
    v_estado VARCHAR;
BEGIN
    SELECT vent_estado INTO v_estado FROM public.venta WHERE vent_id = p_vent_id FOR UPDATE;
    IF v_estado IS NULL THEN
        RAISE EXCEPTION 'La venta % no existe', p_vent_id;
    ELSIF v_estado = 'Anulada' THEN
        RAISE EXCEPTION 'La venta % ya está anulada', p_vent_id;
    END IF;

    INSERT INTO public.movimiento_inventario
           (minv_insu_id, minv_usua_id, minv_tipo_movimiento, minv_cantidad, minv_motivo, minv_dven_id)
    SELECT m.minv_insu_id, p_usua_id, 'Entrada', m.minv_cantidad,
           'Anulación venta #' || p_vent_id, m.minv_dven_id
      FROM public.movimiento_inventario m
      JOIN public.detalle_venta d ON d.dven_id = m.minv_dven_id
     WHERE d.dven_vent_id = p_vent_id AND m.minv_tipo_movimiento = 'Salida'
     ORDER BY m.minv_insu_id;

    UPDATE public.venta SET vent_estado = 'Anulada' WHERE vent_id = p_vent_id;
END;
$$;
<<<<<<< HEAD

-- ---------------------------------------------------------------------------------------------
-- 4. Índices de las tablas de auditoría. La aplicación muestra el «Historial» de cada registro
--    (WHERE <id del registro> = ...) y la actividad reciente (ORDER BY fecha_operacion DESC):
--    sin índices cada consulta recorrería toda la tabla aud_*, que crece con cada cambio.
-- ---------------------------------------------------------------------------------------------
DO $$
DECLARE
    t record;
    pk text;
    nombre text;
BEGIN
    -- 4a. Una columna de identificador por tabla aud_* (la primera: el id del registro original).
    FOR t IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
              WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname LIKE 'aud\_%'
    LOOP
        SELECT a.attname INTO pk FROM pg_attribute a
         WHERE a.attrelid = ('public.' || quote_ident(t.relname))::regclass AND a.attnum = 1;
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON public.%I (%I)', 'ix_' || t.relname || '_id', t.relname, pk);
    END LOOP;

    -- 4b. Las tablas de detalle se consultan por el id de su encabezado (venta, compra, pedido, producto).
    CREATE INDEX IF NOT EXISTS ix_aud_dven_vent ON public.aud_detalle_venta (dven_vent_id);
    CREATE INDEX IF NOT EXISTS ix_aud_pago_vent ON public.aud_pago (pago_vent_id);
    CREATE INDEX IF NOT EXISTS ix_aud_dcom_comp ON public.aud_detalle_compra (dcom_comp_id);
    CREATE INDEX IF NOT EXISTS ix_aud_dppe_ppen ON public.aud_detalle_pedido_pendiente (dppe_ppen_id);
    CREATE INDEX IF NOT EXISTS ix_aud_pins_prod ON public.aud_producto_insumo (pins_prod_id);

    -- 4c. «Actividad reciente»: los últimos cambios de las tablas principales.
    FOREACH nombre IN ARRAY ARRAY['aud_venta', 'aud_producto', 'aud_insumo', 'aud_cliente', 'aud_proveedor',
                                  'aud_compra', 'aud_usuario', 'aud_caja', 'aud_pedido_pendiente',
                                  'aud_categoria_producto', 'aud_rol', 'aud_metodo_pago']
    LOOP
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON public.%I (fecha_operacion)', 'ix_' || nombre || '_fecha', nombre);
    END LOOP;
END $$;
=======
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
