"""Lectura y escritura de los CSV de data/procesados/."""

from pathlib import Path

import pandas as pd

from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError, validar_tabla

_COLUMNA_DE_DESCARGA = "fecha_descarga"
FACTOR_MAXIMO_DE_REVISION = 2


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


def _validar_que_no_cambio_la_escala(anterior: pd.DataFrame, nueva: pd.DataFrame) -> None:
    """Detecta cambios de escala, como porcentajes que pasan a publicarse como fracción.

    Las fuentes revisan valores ya publicados, pero con cambios pequeños: si la mediana de la
    razón entre los valores nuevos y los guardados se aleja mucho de 1, no es una revisión.
    """
    comunes = anterior.merge(nueva, on=["fecha", "indicador"], suffixes=("_anterior", "_nueva"))
    comunes = comunes[comunes["valor_anterior"] != 0]
    if comunes.empty:
        return
    razon = (comunes["valor_nueva"] / comunes["valor_anterior"]).abs().median()
    if not 1 / FACTOR_MAXIMO_DE_REVISION <= razon <= FACTOR_MAXIMO_DE_REVISION:
        raise FormatoInesperadoError(
            f"Los valores ya guardados cambiaron de escala (mediana nuevo/anterior = {razon:.4g})"
        )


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
        _validar_que_no_cambio_la_escala(anterior, tabla)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    return True
