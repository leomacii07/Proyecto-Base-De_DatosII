# Heladería — aplicación de escritorio

Backend y lógica en **Python** (biblioteca estándar), interfaz en **HTML, CSS y JavaScript**,
datos en **PostgreSQL**. Sin frameworks. Única dependencia: `psycopg`, el conector de PostgreSQL.

## Instalación en Windows

Necesitas Python 3.10 o superior (marca "Add Python to PATH"), PostgreSQL, y Edge o Chrome.

1. Descomprime la carpeta y abre `instalar.bat`. Instala `psycopg` y abre `config.ini`.
2. En `config.ini` escribe el nombre de tu base, usuario y clave.
3. Abre una terminal en la carpeta y sigue **una** de estas dos opciones.

**A. Ya tienes las tablas creadas (tu caso, si trabajan sobre ellas).** Haz antes una copia de seguridad.

    python herramientas/verificar_bd.py

Compara columnas, y muestra restricciones CHECK y triggers. Si todo cuadra:

    python herramientas/inicializar_bd.py --solo-datos
    python herramientas/crear_admin.py

`--solo-datos` agrega los roles y métodos de pago que falten por nombre. Si ya tienes los tuyos
con otros nombres, omite ese comando.

**B. Base de datos vacía** (créala primero en pgAdmin):

    python herramientas/inicializar_bd.py
    python herramientas/crear_admin.py

4. Abre `iniciar.bat`. Al cerrar la ventana, el programa se detiene.

En Linux o macOS: `pip install -r requirements.txt`, copia `config.example.ini` a `config.ini`
y ejecuta `python main.py`.

## Cómo está organizado

    main.py                 arranca el servidor local y abre la ventana
    backend/servidor.py     servidor HTTP, sesiones, permisos y errores
    backend/db.py           conexión y transacciones
    backend/modulos/        lógica de cada módulo (basedatos.py = pantalla «Base de datos»)
    backend/estados.py      textos de estados y tipos (los mismos de los CHECK de tu base)
    backend/permisos.py     módulos por rol
    frontend/               index.html, css/ y js/ (js/basedatos.js = pantalla «Base de datos»)
    database/               schema.sql (esquema real), datos_iniciales.sql y mejoras.sql
    herramientas/           inicializar, verificar y crear administrador
    respaldos/              copias creadas desde la aplicación
    tests/                  pruebas de extremo a extremo

Flujo: interfaz (JavaScript) → API en `127.0.0.1` (Python) → PostgreSQL.

## Los temas de la asignatura dentro de la aplicación

El menú **Base de datos** (solo administrador) tiene una pestaña por tema, cada una con una
analogía, la definición formal y una prueba en vivo sobre tus objetos reales:

| Tema | Dónde se ve en la aplicación |
|---|---|
| Tablas, relaciones y restricciones | Base de datos → *Tablas y restricciones*: columnas, PK, FK, UNIQUE, CHECK, vistas |
| Funciones | *Funciones*: ejecutar `fn_*`. Inicio usa `fn_total_ventas_registradas()`; el comprobante usa `fn_valor_total_venta_productos()` y `fn_total_pagos_venta()` |
| Procedimientos | *Procedimientos*: `CALL` con COMMIT o ROLLBACK. Cobrar usa `sp_registrar_pago`; anular venta usa `sp_anular_venta` |
| COMMIT y ROLLBACK | *Transacciones*: tres escenarios paso a paso (trigger + ROLLBACK, venta sin stock, SAVEPOINT) |
| Triggers | *Triggers*: lista, código y la cadena que se dispara al vender |
| Auditoría | *Auditoría*: las 18 tablas `aud_*`, con filtros por operación, usuario y fila |
| Índices | *Índices*: lista (marca los repetidos), EXPLAIN ANALYZE con/sin índices, índice temporal con ROLLBACK |
| Respaldo y restauración | *Respaldo*: pg_dump (.backup o .sql) y pg_restore en una sola transacción |

Respaldos: hacen falta `pg_dump`, `pg_restore` y `psql`. La app los busca sola; si no, escribe en
`config.ini` (sección `[aplicacion]`) `pg_bin = C:\Program Files\PostgreSQL\16\bin`. Un `.backup` creado
con PostgreSQL 17 solo lo lee un `pg_restore` 17 o más nuevo.

### Cómo se apoya la app en la base de datos

Los triggers de tu base ya descuentan insumos, calculan totales y llenan la auditoría, así que la
app **solo inserta filas** y no repite ese trabajo. `database/mejoras.sql` (se instala solo al abrir
la app, y se puede repetir sin problema) agrega:

- Auditoría con el usuario real de la app (antes siempre quedaba `postgres`).
- Corrección de `sp_registrar_venta`: la versión original duplicaba el total y el descuento de stock.
- `sp_registrar_pago` y `sp_anular_venta`.

## Reglas de negocio (supuestos: confírmalos con tu equipo)

- Para vender hay que tener la caja abierta. Cada usuario tiene la suya.
- Vender descuenta los insumos según la receta (trigger). Si falta stock, no se guarda nada.
- Sin cliente, la venta usa el cliente genérico «Mostrador (sin cliente)» porque la base exige cliente.
- El pago puede repartirse en varios métodos y debe sumar el total exacto. No hay abonos parciales.
- Un pedido no descuenta inventario hasta que se cobra, y conserva el precio acordado.
  Estados de pedido: Pendiente, En preparacion, Entregado, Cancelado.
- Solo un administrador anula ventas, y solo si la caja de esa venta sigue abierta.
  Al anular vuelven los insumos; si venía de un pedido, este queda cancelado.
- Una compra nace «Completada»: al guardarla entra el stock y el insumo queda con el último costo.
  Anularla saca ese stock (si ya se vendió parte, la base lo impide).
- El efectivo esperado es el monto inicial más las ventas pagadas con el método llamado "Efectivo".
- Los usuarios de ejemplo de la base tienen contraseña en bcrypt y no pueden entrar; crea uno
  con `crear_admin.py` o desde Configuración.

| Rol | Acceso |
|---|---|
| Administrador | Todo |
| Cajero | Inicio, vender, ventas, pedidos, caja, clientes |
| Inventario | Inicio, productos, inventario, compras, proveedores |

Un rol con otro nombre solo ve Inicio; agrégalo en `backend/permisos.py`.

## Pruebas

Crea una base cuyo nombre contenga `prueba`, apunta `config.ini` a ella, inicialízala,
crea el usuario `admin` con clave `admin123` y ejecuta `python -m unittest discover tests`.
