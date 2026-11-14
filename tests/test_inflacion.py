from datetime import date

import pytest
from conftest import FECHA_DESCARGA, ClienteFalso

from tablero_ecuador import inflacion
from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError

BASE = "https://www.ecuadorencifras.gob.ec/documentos/web-inec/Inflacion/2026"
ARCHIVO = "Tabulados_y_series_historicas_CSV.zip"
PAGINA_2026 = inflacion.PAGINA_INDICE.format(anio=2026)
HTML_INDICE = f"""
<a href="{BASE}/julio/Tabulados_y_series_historicas_Excel.zip">Excel</a>
<a href="{BASE}/julio/{ARCHIVO}">CSV</a>
<a href="{BASE}/agosto/{ARCHIVO}">CSV</a>
<a href="{BASE}/enero/{ARCHIVO}">CSV</a>
"""

CSV_VALIDO = """"Título",,
"(Porcentaje)",,
"Periodo","Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre","Promedio",
"2025","1.5","-2.5E-1","","","","","","","","","","","0.6",
"Promedio total","9","9","","","","","","","","","","","",
"Fuente: IPC",,
"""


def _valor(tabla, indicador, fecha):
    fila = tabla[(tabla["indicador"] == indicador) & (tabla["fecha"] == fecha)]
    assert len(fila) == 1
    return fila["valor"].iloc[0]


def test_limpiar_conserva_los_valores_del_archivo_original(zip_inflacion):
    tabla = inflacion.limpiar(zip_inflacion, FECHA_DESCARGA)
    assert list(tabla.columns) == COLUMNAS
    assert set(tabla["indicador"]) == {"inflacion_mensual", "inflacion_anual"}
    assert _valor(tabla, "inflacion_mensual", "2026-09-01") == float("0.30072595527781998")
    assert _valor(tabla, "inflacion_mensual", "2026-07-01") == float("-8.9334187733680001E-2")
    assert _valor(tabla, "inflacion_anual", "2026-09-01") == float("1.33889432707719")
    assert _valor(tabla, "inflacion_anual", "2025-12-01") == float("1.9149303329576211")


def test_limpiar_omite_meses_sin_publicar_y_filas_de_promedios(zip_inflacion):
    tabla = inflacion.limpiar(zip_inflacion, FECHA_DESCARGA)
    mensual = tabla[tabla["indicador"] == "inflacion_mensual"]
    assert mensual["fecha"].min() == "2024-01-01"
    assert mensual["fecha"].max() == "2026-09-01"
    assert len(mensual) == 12 + 12 + 9
    assert set(tabla["unidad"]) == {"%"}
    assert set(tabla["fuente"]) == {inflacion.FUENTE}
    assert set(tabla["fecha_descarga"]) == {"2026-11-13"}


def test_limpiar_serie_interpreta_notacion_cientifica_y_celdas_vacias():
    observaciones = inflacion.limpiar_serie(CSV_VALIDO, "inflacion_mensual")
    assert [(o.fecha, o.valor) for o in observaciones] == [
        (date(2025, 1, 1), 1.5),
        (date(2025, 2, 1), -0.25),
    ]


def test_limpiar_serie_rechaza_cabecera_cambiada():
    with pytest.raises(FormatoInesperadoError, match="cabecera"):
        inflacion.limpiar_serie(CSV_VALIDO.replace('"Periodo"', '"MESES"'), "x")


def test_limpiar_serie_rechaza_meses_en_otro_orden():
    cambiado = CSV_VALIDO.replace('"Enero","Febrero"', '"Febrero","Enero"')
    with pytest.raises(FormatoInesperadoError, match="meses"):
        inflacion.limpiar_serie(cambiado, "x")


def test_limpiar_serie_rechaza_otra_unidad():
    with pytest.raises(FormatoInesperadoError, match="unidad"):
        inflacion.limpiar_serie(CSV_VALIDO.replace("(Porcentaje)", "(Número)"), "x")


def test_limpiar_serie_rechaza_valores_no_numericos():
    with pytest.raises(FormatoInesperadoError, match="no numérico"):
        inflacion.limpiar_serie(CSV_VALIDO.replace('"1.5"', '"n.d."'), "x")


def test_limpiar_serie_rechaza_anios_despues_del_fin_de_los_datos():
    desordenado = CSV_VALIDO.replace(
        '"Fuente: IPC",,', '"2026","1","","","","","","","","","","","","",'
    )
    with pytest.raises(FormatoInesperadoError, match="fuera de lugar"):
        inflacion.limpiar_serie(desordenado, "x")


def test_limpiar_rechaza_un_archivo_que_no_es_zip():
    with pytest.raises(FormatoInesperadoError, match="ZIP"):
        inflacion.limpiar(b"<html>mantenimiento</html>", FECHA_DESCARGA)


def test_extraer_enlaces_solo_toma_los_csv():
    enlaces = inflacion.extraer_enlaces(HTML_INDICE)
    assert sorted((e.anio, e.mes) for e in enlaces) == [(2026, 1), (2026, 7), (2026, 8)]
    assert all(e.url.endswith(ARCHIVO) for e in enlaces)


def test_enlace_del_mes_siguiente_respeta_minusculas_y_mayusculas():
    agosto = inflacion.EnlaceMensual(2026, 8, f"{BASE}/agosto/{ARCHIVO}")
    assert inflacion.enlace_del_mes_siguiente(agosto).url == f"{BASE}/septiembre/{ARCHIVO}"
    capitalizado = inflacion.EnlaceMensual(2025, 8, f"{BASE}/Agosto/{ARCHIVO}")
    assert inflacion.enlace_del_mes_siguiente(capitalizado).url == f"{BASE}/Septiembre/{ARCHIVO}"
    diciembre = inflacion.EnlaceMensual(2026, 12, f"{BASE}/diciembre/{ARCHIVO}")
    assert inflacion.enlace_del_mes_siguiente(diciembre) is None


def test_descubrir_url_usa_el_ultimo_enlace_publicado():
    cliente = ClienteFalso({PAGINA_2026: HTML_INDICE})
    assert inflacion.descubrir_url(cliente, date(2026, 11, 13)) == f"{BASE}/agosto/{ARCHIVO}"


def test_descubrir_url_avanza_si_existe_un_mes_no_enlazado():
    cliente = ClienteFalso({PAGINA_2026: HTML_INDICE, f"{BASE}/septiembre/{ARCHIVO}": ""})
    assert inflacion.descubrir_url(cliente, date(2026, 11, 13)) == f"{BASE}/septiembre/{ARCHIVO}"


def test_descubrir_url_recurre_al_anio_anterior_si_no_hay_pagina_del_actual():
    cliente = ClienteFalso({PAGINA_2026: HTML_INDICE})
    assert inflacion.descubrir_url(cliente, date(2027, 1, 5)) == f"{BASE}/agosto/{ARCHIVO}"


def test_descubrir_url_falla_si_no_hay_enlaces():
    cliente = ClienteFalso({PAGINA_2026: "<p>temporalmente en mantenimiento</p>"})
    with pytest.raises(FormatoInesperadoError, match="No se encontraron enlaces"):
        inflacion.descubrir_url(cliente, date(2026, 11, 13))
