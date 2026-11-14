"""Inflación: Índice de Precios al Consumidor (IPC) del INEC.

La estructura de los archivos está descrita en docs/fuentes.md.
"""

import csv
import io
import re
import zipfile
from datetime import date
from typing import NamedTuple

import pandas as pd

from tablero_ecuador.cliente import Cliente
from tablero_ecuador.esquema import FormatoInesperadoError, Observacion, construir_tabla
from tablero_ecuador.fechas import MESES, numero_de_mes

FUENTE = "INEC - Índice de Precios al Consumidor (IPC)"
UNIDAD = "%"
PAGINA_INDICE = "https://www.ecuadorencifras.gob.ec/indice-de-precios-al-consumidor-{anio}/"
ARCHIVO_HABITUAL = "Tabulados_y_series_historicas_CSV.zip"
ZIP_NACIONAL = "DECON_01"
SERIES = {
    "2.Var_mens.csv": "inflacion_mensual",
    "3.Var_anu.csv": "inflacion_anual",
}

_ENLACE = re.compile(r"https?://[^\"'\s]*?/Inflacion/(\d{4})/([^/\"'\s]+)/Tabul[^\"'\s]*?CSV\.zip")
_ANIO = re.compile(r"(19|20)\d{2}")


class EnlaceMensual(NamedTuple):
    """Enlace al archivo del IPC de un mes de referencia."""

    anio: int
    mes: int
    url: str


def extraer_enlaces(html: str) -> list[EnlaceMensual]:
    """Extrae de la página índice anual los enlaces a los ZIP mensuales en CSV."""
    enlaces = []
    for coincidencia in _ENLACE.finditer(html):
        anio, carpeta = coincidencia.groups()
        nombre_mes = re.match(r"[^\W\d_]+", carpeta)
        try:
            mes = numero_de_mes(nombre_mes.group() if nombre_mes else "")
        except FormatoInesperadoError:
            continue  # carpetas que no son un mes (anexos, metodologías...)
        enlaces.append(EnlaceMensual(int(anio), mes, coincidencia.group()))
    return enlaces


def enlaces_del_mes_siguiente(enlace: EnlaceMensual) -> list[EnlaceMensual]:
    """Posibles enlaces del mes siguiente, del más al menos probable.

    El INEC no mantiene un patrón fijo, así que se prueban la carpeta en minúsculas y con
    mayúscula inicial, y el nombre de archivo del enlace conocido además del habitual.
    """
    anio, mes = (enlace.anio, enlace.mes + 1) if enlace.mes < 12 else (enlace.anio + 1, 1)
    raiz, _, carpeta_actual, archivo_actual = enlace.url.rsplit("/", 3)
    carpetas = [MESES[mes - 1], MESES[mes - 1].capitalize()]
    if not carpeta_actual.islower():
        carpetas.reverse()
    candidatos = []
    for archivo in dict.fromkeys([archivo_actual, ARCHIVO_HABITUAL]):
        for carpeta in carpetas:
            candidatos.append(EnlaceMensual(anio, mes, f"{raiz}/{anio}/{carpeta}/{archivo}"))
    return candidatos


def _siguiente_publicado(cliente: Cliente, enlace: EnlaceMensual) -> EnlaceMensual | None:
    for candidato in enlaces_del_mes_siguiente(enlace):
        if cliente.existe(candidato.url):
            return candidato
    return None


def descubrir_url(cliente: Cliente, hoy: date) -> str:
    """Localiza el ZIP más reciente del IPC.

    La página índice suele ir un mes por detrás, así que después de tomar el último
    enlace publicado se comprueba si ya existe el archivo del mes siguiente.
    """
    enlaces: list[EnlaceMensual] = []
    for anio in (hoy.year, hoy.year - 1):
        pagina = PAGINA_INDICE.format(anio=anio)
        if cliente.existe(pagina):
            enlaces = extraer_enlaces(cliente.texto(pagina))
        if enlaces:
            break
    if not enlaces:
        raise FormatoInesperadoError("No se encontraron enlaces del IPC en la página índice")
    ultimo = max(enlaces, key=lambda enlace: (enlace.anio, enlace.mes))
    while siguiente := _siguiente_publicado(cliente, ultimo):
        ultimo = siguiente
    return ultimo.url


def leer_series_del_zip(contenido: bytes) -> dict[str, str]:
    """Devuelve el texto de cada CSV de interés, indexado por nombre de indicador."""
    try:
        exterior = zipfile.ZipFile(io.BytesIO(contenido))
        nacional = _unico(exterior.namelist(), lambda nombre: ZIP_NACIONAL in nombre)
        interior = zipfile.ZipFile(io.BytesIO(exterior.read(nacional)))
    except zipfile.BadZipFile as error:
        raise FormatoInesperadoError("El archivo del IPC no es un ZIP válido") from error
    series = {}
    for archivo, indicador in SERIES.items():
        ruta = _unico(interior.namelist(), lambda nombre, a=archivo: nombre.endswith("/" + a))
        try:
            series[indicador] = interior.read(ruta).decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise FormatoInesperadoError(f"{archivo} no está codificado en UTF-8") from error
    return series


def _unico(nombres: list[str], condicion) -> str:
    coincidencias = [nombre for nombre in nombres if condicion(nombre)]
    if len(coincidencias) != 1:
        raise FormatoInesperadoError(
            f"Se esperaba un único archivo y hay {len(coincidencias)} entre {nombres}"
        )
    return coincidencias[0]


def limpiar_serie(texto: str, indicador: str) -> list[Observacion]:
    """Convierte un CSV ancho (años en filas, meses en columnas) en observaciones."""
    filas = list(csv.reader(io.StringIO(texto)))
    cabecera = _posicion_cabecera(filas)
    _validar_unidad(filas[:cabecera])
    observaciones: list[Observacion] = []
    fin_de_datos = False
    for fila in filas[cabecera + 1 :]:
        etiqueta = fila[0].strip() if fila else ""
        if not _ANIO.fullmatch(etiqueta):
            if etiqueta[:1].isdigit():
                raise FormatoInesperadoError(f"Etiqueta de año no reconocida: {etiqueta!r}")
            fin_de_datos = True
            continue
        if fin_de_datos:
            raise FormatoInesperadoError(f"Fila de datos fuera de lugar: {etiqueta!r}")
        observaciones.extend(_observaciones_del_anio(int(etiqueta), fila[1:13], indicador))
    return observaciones


def _posicion_cabecera(filas: list[list[str]]) -> int:
    for posicion, fila in enumerate(filas):
        if fila and fila[0].strip() == "Periodo":
            if [celda.strip().lower() for celda in fila[1:13]] != list(MESES):
                raise FormatoInesperadoError(f"Cabecera de meses inesperada: {fila}")
            return posicion
    raise FormatoInesperadoError("No se encontró la fila de cabecera 'Periodo'")


def _validar_unidad(titulos: list[list[str]]) -> None:
    if not any(celda.strip() == "(Porcentaje)" for fila in titulos for celda in fila):
        raise FormatoInesperadoError("El archivo no declara la unidad '(Porcentaje)'")


def _observaciones_del_anio(anio: int, celdas: list[str], indicador: str) -> list[Observacion]:
    observaciones = []
    for mes, celda in enumerate(celdas, start=1):
        if not celda.strip():
            continue
        try:
            valor = float(celda)
        except ValueError as error:
            raise FormatoInesperadoError(f"Valor no numérico en {anio}-{mes:02d}") from error
        observaciones.append(Observacion(date(anio, mes, 1), indicador, valor))
    return observaciones


def limpiar(contenido: bytes, fecha_descarga: date) -> pd.DataFrame:
    """Transforma el ZIP del IPC en la tabla con el esquema común."""
    observaciones: list[Observacion] = []
    for indicador, texto in leer_series_del_zip(contenido).items():
        serie = limpiar_serie(texto, indicador)
        if not serie:
            raise FormatoInesperadoError(f"La serie {indicador} no tiene datos")
        observaciones.extend(serie)
    return construir_tabla(observaciones, UNIDAD, FUENTE, fecha_descarga)
