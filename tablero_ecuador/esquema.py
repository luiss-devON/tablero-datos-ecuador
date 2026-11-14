"""Esquema común de los datos procesados y sus validaciones."""

from collections.abc import Iterable
from datetime import date
from typing import NamedTuple

import pandas as pd

COLUMNAS = ["fecha", "indicador", "valor", "unidad", "fuente", "fecha_descarga"]


class FormatoInesperadoError(ValueError):
    """El archivo de la fuente no tiene la estructura documentada en docs/fuentes.md."""


class Observacion(NamedTuple):
    """Un valor de un indicador en un mes."""

    fecha: date
    indicador: str
    valor: float


def construir_tabla(
    observaciones: Iterable[Observacion], unidad: str, fuente: str, fecha_descarga: date
) -> pd.DataFrame:
    """Convierte observaciones en una tabla con el esquema común, ordenada y validada."""
    tabla = pd.DataFrame(list(observaciones), columns=["fecha", "indicador", "valor"])
    if tabla.empty:
        raise FormatoInesperadoError(f"No se encontró ningún dato de {fuente}")
    tabla["fecha"] = tabla["fecha"].map(date.isoformat)
    tabla["unidad"] = unidad
    tabla["fuente"] = fuente
    tabla["fecha_descarga"] = fecha_descarga.isoformat()
    tabla = tabla[COLUMNAS].sort_values(["indicador", "fecha"]).reset_index(drop=True)
    validar_tabla(tabla)
    return tabla


def validar_tabla(tabla: pd.DataFrame) -> None:
    """Comprueba que una tabla cumple el esquema común; lanza un error si no."""
    if list(tabla.columns) != COLUMNAS:
        raise FormatoInesperadoError(f"Columnas inesperadas: {list(tabla.columns)}")
    if tabla.empty:
        raise FormatoInesperadoError("La tabla no tiene filas")
    if tabla.isna().any().any():
        raise FormatoInesperadoError("La tabla tiene celdas vacías")
    if tabla.duplicated(["fecha", "indicador"]).any():
        raise FormatoInesperadoError("Hay fechas repetidas para un mismo indicador")
    if not tabla["fecha"].str.fullmatch(r"\d{4}-\d{2}-01").all():
        raise FormatoInesperadoError("Las fechas deben ser el primer día de cada mes")
