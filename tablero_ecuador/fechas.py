"""Conversión de los meses en español que usan las fuentes a fechas."""

import re
from datetime import date

from tablero_ecuador.esquema import FormatoInesperadoError

MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

_PERIODO_ABREVIADO = re.compile(r"([a-z]{3})-(\d{2})")


def numero_de_mes(nombre: str) -> int:
    """Devuelve el número (1 a 12) de un mes escrito completo o abreviado a tres letras."""
    clave = nombre.strip().lower()
    for numero, mes in enumerate(MESES, start=1):
        if clave in (mes, mes[:3]):
            return numero
    raise FormatoInesperadoError(f"Mes no reconocido: {nombre!r}")


def fecha_de_periodo_abreviado(periodo: str) -> date:
    """Convierte un periodo como 'may-26' en el primer día de ese mes.

    Los años de dos dígitos se interpretan como 20xx: la serie de la ENEMDU empieza en 2007.
    """
    coincidencia = _PERIODO_ABREVIADO.fullmatch(periodo.strip().lower())
    if coincidencia is None:
        raise FormatoInesperadoError(f"Periodo no reconocido: {periodo!r}")
    mes, anio = coincidencia.groups()
    return date(2000 + int(anio), numero_de_mes(mes), 1)
