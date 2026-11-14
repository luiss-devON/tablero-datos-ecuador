"""Lectura y escritura de los CSV de data/procesados/."""

from pathlib import Path

import pandas as pd

from tablero_ecuador.esquema import validar_tabla

_COLUMNA_DE_DESCARGA = "fecha_descarga"


def leer_tabla(ruta: Path) -> pd.DataFrame:
    """Lee un CSV procesado conservando la precisión exacta de los valores."""
    tabla = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    tabla["valor"] = tabla["valor"].map(float)
    return tabla


def _contenido(tabla: pd.DataFrame) -> str:
    return tabla.drop(columns=_COLUMNA_DE_DESCARGA).to_csv(index=False)


def guardar_si_cambio(tabla: pd.DataFrame, ruta: Path) -> bool:
    """Guarda la tabla solo si sus datos difieren de los ya guardados.

    La fecha de descarga no cuenta como cambio: así una actualización sin datos nuevos
    no modifica el archivo. Devuelve True si se escribió.
    """
    validar_tabla(tabla)
    if ruta.exists() and _contenido(leer_tabla(ruta)) == _contenido(tabla):
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    return True
