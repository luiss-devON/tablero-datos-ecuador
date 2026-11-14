"""Lectura y escritura de los CSV de data/procesados/."""

from pathlib import Path

import pandas as pd

from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError, validar_tabla

_COLUMNA_DE_DESCARGA = "fecha_descarga"


def leer_tabla(ruta: Path) -> pd.DataFrame:
    """Lee un CSV procesado conservando la precisión exacta de los valores."""
    try:
        tabla = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as error:
        raise FormatoInesperadoError(f"{ruta.name} está vacío") from error
    if list(tabla.columns) != COLUMNAS:
        raise FormatoInesperadoError(f"{ruta.name} no tiene las columnas del esquema")
    try:
        tabla["valor"] = tabla["valor"].map(float)
    except ValueError as error:
        raise FormatoInesperadoError(f"{ruta.name} tiene valores no numéricos") from error
    return tabla


def _leer_si_es_valida(ruta: Path) -> pd.DataFrame | None:
    """Tabla ya guardada, o None si no existe o está dañada y hay que reemplazarla."""
    if not ruta.exists():
        return None
    try:
        return leer_tabla(ruta)
    except FormatoInesperadoError:
        return None


def _validar_que_no_se_pierden_meses(anterior: pd.DataFrame, nueva: pd.DataFrame) -> None:
    claves = ["fecha", "indicador"]
    perdidas = anterior.merge(nueva[claves], on=claves, how="left", indicator=True)
    perdidas = perdidas[perdidas["_merge"] == "left_only"]
    if not perdidas.empty:
        ejemplo = perdidas.iloc[0]
        raise FormatoInesperadoError(
            f"Los datos nuevos pierden {len(perdidas)} meses ya guardados "
            f"(por ejemplo {ejemplo['indicador']} {ejemplo['fecha']})"
        )


def _contenido(tabla: pd.DataFrame) -> str:
    return tabla.drop(columns=_COLUMNA_DE_DESCARGA).to_csv(index=False)


def guardar_si_cambio(tabla: pd.DataFrame, ruta: Path) -> bool:
    """Guarda la tabla solo si sus datos difieren de los ya guardados.

    La fecha de descarga no cuenta como cambio: así una actualización sin datos nuevos
    no modifica el archivo. Devuelve True si se escribió.

    Si a los datos nuevos les faltan meses que ya estaban guardados se rechazan: las fuentes
    revisan valores, pero no retiran meses publicados.
    """
    validar_tabla(tabla)
    anterior = _leer_si_es_valida(ruta)
    if anterior is not None:
        if _contenido(anterior) == _contenido(tabla):
            return False
        _validar_que_no_se_pierden_meses(anterior, tabla)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    return True
