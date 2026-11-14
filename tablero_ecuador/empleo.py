"""Empleo: tabulados de mercado laboral de la ENEMDU (INEC).

La estructura de los archivos está descrita en docs/fuentes.md.
"""

import io
import re
from datetime import date
from urllib.parse import urljoin

import pandas as pd

from tablero_ecuador.cliente import Cliente
from tablero_ecuador.esquema import FormatoInesperadoError, Observacion, construir_tabla
from tablero_ecuador.fechas import fecha_de_periodo_abreviado

FUENTE = "INEC - Encuesta Nacional de Empleo, Desempleo y Subempleo (ENEMDU)"
UNIDAD = "%"
PAGINA_INDICE = "https://www.ecuadorencifras.gob.ec/estadisticas-laborales-enemdu/"
HOJA = "2. Tasas"
# La serie mezcla periodos semestrales y trimestrales; es mensual desde septiembre de 2020.
INICIO_MENSUAL = date(2020, 9, 1)
INDICADORES = {
    "Desempleo (%)": "desempleo",
    "Empleo Adecuado/Pleno (%)": "empleo_adecuado",
    "Subempleo (%)": "subempleo",
}

_CABECERA = ["Encuesta", "Periodo", "Indicadores", "Nacional"]
_ENLACE = re.compile(
    r"href=\"([^\"]*?/(\d{6})_Tabulados_Mercado_Laboral_EXCEL[^\"/]*?\.xlsx)\"", re.IGNORECASE
)


def extraer_enlace(html: str) -> str:
    """Devuelve el enlace al XLSX más reciente de la página índice.

    La página mezcla enlaces de varios meses, así que se elige por el AAAAMM del nombre.
    """
    enlaces = [(periodo, url) for url, periodo in _ENLACE.findall(html)]
    if not enlaces:
        raise FormatoInesperadoError("No se encontraron tabulados de empleo en la página índice")
    return urljoin(PAGINA_INDICE, max(enlaces)[1])


def descubrir_url(cliente: Cliente, hoy: date) -> str:
    """Localiza el XLSX más reciente de los tabulados de mercado laboral."""
    return extraer_enlace(cliente.texto(PAGINA_INDICE))


def leer_hoja(contenido: bytes) -> pd.DataFrame:
    """Lee la hoja de tasas sin interpretar cabeceras y valida su estructura."""
    try:
        hoja = pd.read_excel(io.BytesIO(contenido), sheet_name=HOJA, header=None)
    except Exception as error:
        raise FormatoInesperadoError(f"No se pudo leer la hoja {HOJA!r}: {error}") from error
    if hoja.shape[0] < 4 or hoja.shape[1] < 4:
        raise FormatoInesperadoError(f"La hoja {HOJA!r} no tiene datos")
    cabecera = [str(celda).strip() for celda in hoja.iloc[1, :4]]
    if cabecera != _CABECERA or str(hoja.iloc[2, 3]).strip() != "Total":
        raise FormatoInesperadoError(f"Cabecera inesperada en {HOJA!r}: {cabecera}")
    return hoja.iloc[3:, :4]


def limpiar_hoja(datos: pd.DataFrame) -> list[Observacion]:
    """Extrae los indicadores nacionales de interés del tramo mensual."""
    observaciones = []
    for _, periodo, etiqueta, valor in datos.itertuples(index=False):
        indicador = INDICADORES.get(" ".join(str(etiqueta).split()))
        if indicador is None:
            continue
        fecha = fecha_de_periodo_abreviado(str(periodo))
        if fecha < INICIO_MENSUAL:
            continue
        observaciones.append(Observacion(fecha, indicador, _numero(valor, fecha, indicador)))
    _validar_indicadores(observaciones)
    return observaciones


def _numero(valor: object, fecha: date, indicador: str) -> float:
    try:
        numero = float(valor)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise FormatoInesperadoError(f"Valor no numérico en {indicador} {fecha}") from error
    if pd.isna(numero):
        raise FormatoInesperadoError(f"Valor vacío en {indicador} {fecha}")
    return numero


def _validar_indicadores(observaciones: list[Observacion]) -> None:
    encontrados = {observacion.indicador for observacion in observaciones}
    faltantes = set(INDICADORES.values()) - encontrados
    if faltantes:
        raise FormatoInesperadoError(f"Faltan indicadores de empleo: {sorted(faltantes)}")


def limpiar(contenido: bytes, fecha_descarga: date) -> pd.DataFrame:
    """Transforma el XLSX de tabulados en la tabla con el esquema común."""
    observaciones = limpiar_hoja(leer_hoja(contenido))
    return construir_tabla(observaciones, UNIDAD, FUENTE, fecha_descarga)
