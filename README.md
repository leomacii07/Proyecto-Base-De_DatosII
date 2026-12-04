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
    backend/modulos/        lógica de cada módulo
    backend/estados.py      textos de estados y tipos
    backend/permisos.py     módulos por rol
    frontend/               index.html, css/ y js/
    database/               schema.sql y datos iniciales
    herramientas/           inicializar, verificar y crear administrador
    tests/                  pruebas de extremo a extremo

Flujo: interfaz (JavaScript) → API en `127.0.0.1` (Python) → PostgreSQL.

## Reglas de negocio (supuestos: confírmalos con tu equipo)

- Para vender hay que tener la caja abierta. Cada usuario tiene la suya.
- Vender descuenta los insumos según la receta. Si falta stock, no se guarda nada.
- El pago puede repartirse en varios métodos y debe sumar el total exacto. No hay abonos parciales.
- Un pedido no descuenta inventario hasta que se cobra, y conserva el precio acordado.
- Solo un administrador anula ventas, y solo si la caja de esa venta sigue abierta.
  Al anular vuelven los insumos; si venía de un pedido, este queda cancelado.
- Al recibir una compra entra el stock y el costo del insumo se promedia.
- El efectivo esperado es el monto inicial más las ventas pagadas con el método llamado "Efectivo".

| Rol | Acceso |
|---|---|
| Administrador | Todo |
| Cajero | Inicio, vender, ventas, pedidos, caja, clientes |
| Inventario | Inicio, productos, inventario, compras, proveedores |

Un rol con otro nombre solo ve Inicio; agrégalo en `backend/permisos.py`.

## Pruebas

Crea una base cuyo nombre contenga `prueba`, apunta `config.ini` a ella, inicialízala,
crea el usuario `admin` con clave `admin123` y ejecuta `python -m unittest discover tests`.
