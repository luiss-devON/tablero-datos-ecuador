"""Esquema común de los datos procesados y sus validaciones."""

import math
import numbers
from collections.abc import Iterable
from datetime import date, timedelta
from typing import NamedTuple

import pandas as pd

COLUMNAS = ["fecha", "indicador", "valor", "unidad", "fuente", "fecha_descarga"]
# Las tasas del BCE se publican unos días antes del mes en que rigen.
MARGEN_DE_FECHAS_FUTURAS = timedelta(days=45)


class FormatoInesperadoError(ValueError):
    """El archivo de la fuente no tiene la estructura documentada en docs/fuentes.md."""


class Observacion(NamedTuple):
    """Un valor de un indicador en un mes."""

    fecha: date
    indicador: str
    valor: float


def a_numero(celda: object, descripcion: str) -> float:
    """Convierte una celda numérica de una hoja de cálculo.

    Rechaza textos (aunque parezcan números), booleanos y celdas vacías: si la fuente deja
    de publicar números es un cambio de formato que hay que revisar.
    """
    if isinstance(celda, bool) or not isinstance(celda, numbers.Real):
        raise FormatoInesperadoError(f"Valor no numérico en {descripcion}: {celda!r}")
    if math.isnan(celda):
        raise FormatoInesperadoError(f"Valor vacío en {descripcion}")
    return float(celda)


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
    if not tabla["valor"].map(math.isfinite).all():
        raise FormatoInesperadoError("La tabla tiene valores infinitos")
    _validar_fechas_futuras(tabla)
    _validar_continuidad(tabla)


def _validar_fechas_futuras(tabla: pd.DataFrame) -> None:
    limite = date.fromisoformat(tabla["fecha_descarga"].max()) + MARGEN_DE_FECHAS_FUTURAS
    if tabla["fecha"].max() > limite.isoformat():
        raise FormatoInesperadoError(
            f"Hay fechas posteriores a la descarga: {tabla['fecha'].max()}"
        )


def _numero_de_mes_absoluto(fecha: str) -> int:
    return int(fecha[:4]) * 12 + int(fecha[5:7])


def _validar_continuidad(tabla: pd.DataFrame) -> None:
    """Cada indicador debe tener todos los meses entre el primero y el último.

    Además, todos los indicadores de una tabla deben terminar en el mismo mes: si uno se
    queda atrás es señal de que la fuente cambió y parte de los datos dejó de leerse.
    """
    for indicador, fechas in tabla.groupby("indicador")["fecha"]:
        esperados = (
            _numero_de_mes_absoluto(fechas.max()) - _numero_de_mes_absoluto(fechas.min()) + 1
        )
        if len(fechas) != esperados:
            raise FormatoInesperadoError(
                f"Faltan meses en {indicador}: hay {len(fechas)} y se esperaban {esperados}"
            )
    ultimos = tabla.groupby("indicador")["fecha"].max()
    if ultimos.nunique() != 1:
        raise FormatoInesperadoError(
            f"Los indicadores terminan en meses distintos: {dict(ultimos)}"
        )
