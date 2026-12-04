"""Conversión y validación de los datos que llegan desde la interfaz."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAXIMO = Decimal("999999999")


class ErrorApp(Exception):
    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.codigo = codigo


def texto(d, campo, etiqueta, maximo, obligatorio=False):
    v = str(d.get(campo) or "").strip()
    if not v:
        if obligatorio:
            raise ErrorApp(f"El campo «{etiqueta}» es obligatorio.")
        return None
    if len(v) > maximo:
        raise ErrorApp(f"«{etiqueta}» admite máximo {maximo} caracteres.")
    return v


def numero(valor, etiqueta, decimales=2, minimo=Decimal(0), positivo=False):
    try:
        n = Decimal(str(valor).strip())
        if not n.is_finite() or abs(n) > MAXIMO:
            raise InvalidOperation
        n = n.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ErrorApp(f"«{etiqueta}» debe ser un número válido.")
    if positivo and n <= 0:
        raise ErrorApp(f"«{etiqueta}» debe ser mayor que cero.")
    if n < minimo:
        raise ErrorApp(f"«{etiqueta}» no puede ser menor que {minimo}.")
    return n


def entero(valor, etiqueta, obligatorio=True):
    if valor in (None, ""):
        if obligatorio:
            raise ErrorApp(f"Debes seleccionar o indicar «{etiqueta}».")
        return None
    n = numero(valor, etiqueta, decimales=3)
    if n != int(n) or n <= 0:
        raise ErrorApp(f"«{etiqueta}» debe ser un número entero mayor que cero.")
    return int(n)


def dinero(valor):
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def lineas(d, nombre="lineas"):
    v = d.get(nombre)
    if not isinstance(v, list) or not v or not all(isinstance(x, dict) for x in v):
        raise ErrorApp("Debes agregar al menos una línea.")
    return v


def fecha(valor, etiqueta, defecto=None):
    if not valor:
        return defecto
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        raise ErrorApp(f"«{etiqueta}» no es una fecha válida.")


def fecha_hora(valor, etiqueta):
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor)).replace(tzinfo=None)
    except ValueError:
        raise ErrorApp(f"«{etiqueta}» no es una fecha válida.")
