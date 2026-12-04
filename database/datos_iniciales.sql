INSERT INTO rol (role_nombre, role_descripcion) VALUES
 ('Administrador','Acceso total'),
 ('Cajero','Ventas, caja, pedidos y clientes'),
 ('Inventario','Productos, insumos, compras y proveedores')
ON CONFLICT (role_nombre) DO NOTHING;

INSERT INTO metodo_pago (meto_nombre, meto_descripcion) VALUES
 ('Efectivo','Dinero en caja'),
 ('Tarjeta','Débito o crédito'),
 ('Transferencia','Nequi, Daviplata o banco')
ON CONFLICT (meto_nombre) DO NOTHING;
