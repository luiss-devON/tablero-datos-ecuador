"""Tasas de interés referenciales: Información Estadística Mensual (IEM) del BCE.

La estructura de los archivos está descrita en docs/fuentes.md.
"""

import io
import re
from datetime import date
from urllib.parse import urljoin

import pandas as pd

from tablero_ecuador.cliente import Cliente
from tablero_ecuador.esquema import FormatoInesperadoError, Observacion, construir_tabla
from tablero_ecuador.fechas import numero_de_mes

FUENTE = "BCE - Información Estadística Mensual (IEM), cuadro 1.10.1"
UNIDAD = "% anual"
UNIDAD_DECLARADA = "Porcentaje"
PAGINA_PUBLICACIONES = "https://contenido.bce.fin.ec/iem-publicaciones/"
ARCHIVO = "IEM-1101-e.xlsx"
INDICADORES = {
    "activa": "tasa_activa_referencial",
    "pasiva": "tasa_pasiva_referencial",
}
DECIMALES = 2

_INDICE = re.compile(r"href=\"([^\"]*Indices/m(\d{4})\d{6}\.html?)\"")
_ENLACE = re.compile(rf"href=\"([^\"]*{re.escape(ARCHIVO)})\"")
_MARCA_DE_NOTA = re.compile(r"\(\d+\)")
_ANIO = re.compile(r"(\d{4})(\.0)?")


def extraer_indice_vigente(html: str) -> str:
    """Devuelve la URL del índice del boletín con el número más alto."""
    indices = [(int(numero), enlace) for enlace, numero in _INDICE.findall(html)]
    if not indices:
        raise FormatoInesperadoError("No se encontraron boletines de la IEM")
    return urljoin(PAGINA_PUBLICACIONES, max(indices)[1])


def extraer_enlace(html_indice: str, url_indice: str) -> str:
    """Devuelve la URL del cuadro de tasas referenciales dentro del índice de un boletín."""
    enlaces = _ENLACE.findall(html_indice)
    if not enlaces:
        raise FormatoInesperadoError(f"El boletín no enlaza el archivo {ARCHIVO}")
    return urljoin(url_indice, enlaces[0])


def descubrir_url(cliente: Cliente, hoy: date) -> str:
    """Localiza el cuadro de tasas referenciales del boletín vigente."""
    url_indice = extraer_indice_vigente(cliente.texto(PAGINA_PUBLICACIONES))
    return extraer_enlace(cliente.texto(url_indice), url_indice)


def leer_hoja(contenido: bytes) -> pd.DataFrame:
    """Lee la única hoja del cuadro sin interpretar cabeceras."""
    try:
        return pd.read_excel(io.BytesIO(contenido), sheet_name=0, header=None)
    except Exception as error:
        raise FormatoInesperadoError(f"No se pudo leer {ARCHIVO}: {error}") from error


def _nombre_de_columna(celda: object) -> str:
    return _MARCA_DE_NOTA.sub("", str(celda)).strip().lower()


def ubicar_columnas(hoja: pd.DataFrame) -> tuple[int, dict[str, int]]:
    """Encuentra la fila de cabecera y la columna de cada tasa de interés."""
    for posicion in range(len(hoja)):
        nombres = [_nombre_de_columna(celda) for celda in hoja.iloc[posicion]]
        if all(nombre in nombres for nombre in INDICADORES):
            if any(nombres.count(nombre) > 1 for nombre in INDICADORES):
                raise FormatoInesperadoError(f"Hay columnas de tasas repetidas: {nombres}")
            _validar_unidad(hoja.iloc[:posicion])
            columnas = {INDICADORES[nombre]: nombres.index(nombre) for nombre in INDICADORES}
            return posicion, columnas
    raise FormatoInesperadoError("No se encontró la cabecera con las tasas activa y pasiva")


def _validar_unidad(titulos: pd.DataFrame) -> None:
    celdas = {str(celda).strip() for celda in titulos.to_numpy().ravel()}
    if UNIDAD_DECLARADA not in celdas:
        raise FormatoInesperadoError(f"El cuadro no declara la unidad {UNIDAD_DECLARADA!r}")


def limpiar_hoja(hoja: pd.DataFrame) -> list[Observacion]:
    """Extrae las tasas mensuales: una fila por mes, con el año arrastrado hacia abajo."""
    cabecera, columnas = ubicar_columnas(hoja)
    observaciones: list[Observacion] = []
    anio: int | None = None
    for fila in hoja.iloc[cabecera + 1 :].itertuples(index=False):
        anio = _anio_de_celda(fila[0]) or anio
        if pd.isna(fila[1]) or not str(fila[1]).strip():
            if any(not pd.isna(fila[columna]) for columna in columnas.values()):
                raise FormatoInesperadoError(f"Hay tasas mensuales sin nombre de mes (año {anio})")
            continue
        if anio is None:
            raise FormatoInesperadoError(f"Mes sin año: {fila[1]!r}")
        fecha = date(anio, numero_de_mes(str(fila[1])), 1)
        observaciones.extend(_observaciones_del_mes(fecha, fila, columnas))
    return observaciones


def _anio_de_celda(celda: object) -> int | None:
    coincidencia = _ANIO.fullmatch(str(celda).strip())
    return int(coincidencia.group(1)) if coincidencia else None


def _observaciones_del_mes(fecha: date, fila: tuple, columnas: dict[str, int]) -> list[Observacion]:
    observaciones = []
    for indicador, columna in columnas.items():
        try:
            valor = float(fila[columna])
        except (TypeError, ValueError) as error:
            raise FormatoInesperadoError(f"Valor no numérico en {indicador} {fecha}") from error
        if pd.isna(valor):
            raise FormatoInesperadoError(f"Valor vacío en {indicador} {fecha}")
        observaciones.append(Observacion(fecha, indicador, round(valor, DECIMALES)))
    return observaciones


def limpiar(contenido: bytes, fecha_descarga: date) -> pd.DataFrame:
    """Transforma el XLSX de tasas referenciales en la tabla con el esquema común."""
    observaciones = limpiar_hoja(leer_hoja(contenido))
    return construir_tabla(observaciones, UNIDAD, FUENTE, fecha_descarga)
