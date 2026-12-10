-- Roles y métodos de pago, con los mismos nombres de la base original.
INSERT INTO rol (role_nombre, role_descripcion) VALUES
 ('Administrador','Administracion del sistema'),
 ('Cajero','Ventas y manejo de caja'),
 ('Inventario','Compras y control de insumos')
ON CONFLICT (role_nombre) DO NOTHING;

INSERT INTO metodo_pago (meto_nombre, meto_descripcion) VALUES
 ('Efectivo','Pago en efectivo'),
 ('Tarjeta debito','Pago con tarjeta debito'),
 ('Tarjeta credito','Pago con tarjeta credito'),
 ('Nequi','Pago mediante billetera digital'),
 ('Daviplata','Pago mediante billetera digital'),
 ('Transferencia','Transferencia bancaria')
ON CONFLICT (meto_nombre) DO NOTHING;
