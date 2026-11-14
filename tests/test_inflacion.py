import io
import zipfile
from datetime import date

import pytest
from conftest import FECHA_DESCARGA, ClienteFalso

from tablero_ecuador import inflacion
from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError

RAIZ = "https://www.ecuadorencifras.gob.ec/documentos/web-inec/Inflacion"
BASE = f"{RAIZ}/2026"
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


def test_enlaces_del_mes_siguiente_prueba_minusculas_y_mayuscula_inicial():
    agosto = inflacion.EnlaceMensual(2026, 8, f"{BASE}/agosto/{ARCHIVO}")
    assert [e.url for e in inflacion.enlaces_del_mes_siguiente(agosto)] == [
        f"{BASE}/septiembre/{ARCHIVO}",
        f"{BASE}/Septiembre/{ARCHIVO}",
    ]
    capitalizado = inflacion.EnlaceMensual(2026, 8, f"{BASE}/Agosto/{ARCHIVO}")
    primero = inflacion.enlaces_del_mes_siguiente(capitalizado)[0]
    assert primero.url == f"{BASE}/Septiembre/{ARCHIVO}"


def test_enlaces_del_mes_siguiente_pasa_a_enero_del_anio_siguiente():
    diciembre = inflacion.EnlaceMensual(2026, 12, f"{BASE}/diciembre/{ARCHIVO}")
    primero = inflacion.enlaces_del_mes_siguiente(diciembre)[0]
    assert (primero.anio, primero.mes) == (2027, 1)
    assert primero.url == f"{RAIZ}/2027/enero/{ARCHIVO}"


def test_enlaces_del_mes_siguiente_prueba_tambien_el_nombre_habitual():
    irregular = inflacion.EnlaceMensual(2026, 8, f"{BASE}/agosto/Tabulado_y_series_CSV.zip")
    urls = [e.url for e in inflacion.enlaces_del_mes_siguiente(irregular)]
    assert urls[0] == f"{BASE}/septiembre/Tabulado_y_series_CSV.zip"
    assert f"{BASE}/septiembre/{ARCHIVO}" in urls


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


def test_descubrir_url_encuentra_enero_aunque_la_pagina_nueva_no_lo_enlace():
    diciembre = f'<a href="{BASE}/diciembre/{ARCHIVO}">CSV</a>'
    cliente = ClienteFalso({PAGINA_2026: diciembre, f"{RAIZ}/2027/enero/{ARCHIVO}": ""})
    assert inflacion.descubrir_url(cliente, date(2027, 2, 10)) == f"{RAIZ}/2027/enero/{ARCHIVO}"


def test_descubrir_url_encuentra_el_mes_siguiente_con_mayuscula_inicial():
    cliente = ClienteFalso({PAGINA_2026: HTML_INDICE, f"{BASE}/Septiembre/{ARCHIVO}": ""})
    assert inflacion.descubrir_url(cliente, date(2026, 11, 13)) == f"{BASE}/Septiembre/{ARCHIVO}"


def test_extraer_enlaces_ignora_carpetas_que_no_son_meses():
    html = HTML_INDICE + f'<a href="{BASE}/Anexos/Tabulados_anexos_CSV.zip">Anexos</a>'
    assert sorted(e.mes for e in inflacion.extraer_enlaces(html)) == [1, 7, 8]


def _fila(anio: str, meses: int = 12) -> str:
    celdas = ['"1.5"'] * meses + ['""'] * (12 - meses)
    return ",".join([f'"{anio}"', *celdas, '"1.5"', ""])


def _csv(*filas: str) -> str:
    cabecera = CSV_VALIDO.splitlines()[:3]
    return "\n".join([*cabecera, *filas, '"Promedio total","9",', '"Fuente: IPC",,']) + "\n"


def _zip(mensual: str, anual: str, codificacion: str = "utf-8-sig") -> bytes:
    """ZIP con la misma estructura anidada que publica el INEC."""
    interior = io.BytesIO()
    with zipfile.ZipFile(interior, "w") as archivo:
        archivo.writestr("DECON_01_x/2.Var_mens.csv", mensual.encode(codificacion))
        archivo.writestr("DECON_01_x/3.Var_anu.csv", anual.encode(codificacion))
    exterior = io.BytesIO()
    with zipfile.ZipFile(exterior, "w") as archivo:
        archivo.writestr("DECON_01_x.zip", interior.getvalue())
    return exterior.getvalue()


def test_limpiar_acepta_un_zip_bien_formado_construido_en_memoria():
    serie = _csv(_fila("2024"), _fila("2025", meses=6))
    tabla = inflacion.limpiar(_zip(serie, serie), FECHA_DESCARGA)
    assert len(tabla) == 2 * 18


def test_limpiar_rechaza_un_anio_faltante_en_medio_de_la_serie():
    con_hueco = _csv(_fila("2024"), _fila("2026", meses=6))
    with pytest.raises(FormatoInesperadoError, match="Faltan meses"):
        inflacion.limpiar(_zip(con_hueco, con_hueco), FECHA_DESCARGA)


def test_limpiar_rechaza_un_mes_vacio_en_medio_de_la_serie():
    con_hueco = _csv(_fila("2025")).replace('"2025","1.5","1.5","1.5"', '"2025","1.5","1.5",""')
    with pytest.raises(FormatoInesperadoError, match="Faltan meses"):
        inflacion.limpiar(_zip(con_hueco, con_hueco), FECHA_DESCARGA)


def test_limpiar_rechaza_series_que_terminan_en_meses_distintos():
    completa, recortada = _csv(_fila("2025")), _csv(_fila("2025", meses=6))
    with pytest.raises(FormatoInesperadoError, match="meses distintos"):
        inflacion.limpiar(_zip(completa, recortada), FECHA_DESCARGA)


def test_limpiar_rechaza_una_serie_sin_filas_de_datos():
    with pytest.raises(FormatoInesperadoError, match="no tiene datos"):
        inflacion.limpiar(_zip(_csv(_fila("2025")), _csv()), FECHA_DESCARGA)


def test_limpiar_serie_rechaza_etiquetas_de_anio_con_marcas():
    with pytest.raises(FormatoInesperadoError, match="Etiqueta de año"):
        inflacion.limpiar_serie(_csv(_fila("2025"), _fila("2026*", meses=3)), "x")


def test_limpiar_rechaza_la_codificacion_del_formato_anterior():
    serie = _csv(_fila("2025")).replace("Título", "ÍNDICE")
    with pytest.raises(FormatoInesperadoError, match="UTF-8"):
        inflacion.limpiar(_zip(serie, serie, codificacion="cp1252"), FECHA_DESCARGA)


def test_limpiar_rechaza_un_zip_sin_el_archivo_nacional():
    exterior = io.BytesIO()
    with zipfile.ZipFile(exterior, "w") as archivo:
        archivo.writestr("DECON_02_x.zip", b"")
    with pytest.raises(FormatoInesperadoError, match="único archivo"):
        inflacion.limpiar(exterior.getvalue(), FECHA_DESCARGA)


def test_limpiar_rechaza_un_zip_interior_sin_las_series():
    interior = io.BytesIO()
    with zipfile.ZipFile(interior, "w") as archivo:
        archivo.writestr("DECON_01_x/1.Índice.csv", b"")
    exterior = io.BytesIO()
    with zipfile.ZipFile(exterior, "w") as archivo:
        archivo.writestr("DECON_01_x.zip", interior.getvalue())
    with pytest.raises(FormatoInesperadoError, match="único archivo"):
        inflacion.limpiar(exterior.getvalue(), FECHA_DESCARGA)
