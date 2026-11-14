import io
from datetime import date

import openpyxl
import pytest
from conftest import FECHA_DESCARGA, ClienteFalso

from tablero_ecuador import tasas
from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError

CATALOGO = "https://contenido.bce.fin.ec/documentos/PublicacionesNotas/Catalogo/IEMensual"
URL_INDICE = f"{CATALOGO}/Indices/m2096102026.html"
URL_ARCHIVO = f"{CATALOGO}/m2096/IEM-1101-e.xlsx"
HTML_PUBLICACIONES = """
<a href="/documentos/PublicacionesNotas/Catalogo/IEMensual/Indices/m2095092026.html">Sep</a>
<a href="/documentos/PublicacionesNotas/Catalogo/IEMensual/Indices/m2096102026.html">Oct</a>
<a href="/documentos/PublicacionesNotas/Catalogo/IEMensual/Indices/m1954122014.htm">Dic 2014</a>
"""
HTML_INDICE = f"""
<a href="{CATALOGO}/m2096/IEM-1102a-e.xlsx">Tasas por segmento</a>
<a href="{URL_ARCHIVO}">Tasas de Interés Referenciales Vigentes</a>
"""


def _modificar(xlsx: bytes, cambio) -> bytes:
    """Devuelve una copia del XLSX de muestra tras aplicar `cambio` a su hoja."""
    libro = openpyxl.load_workbook(io.BytesIO(xlsx))
    cambio(libro.active)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_limpiar_toma_una_fila_por_mes_y_arrastra_el_anio(xlsx_tasas):
    tabla = tasas.limpiar(xlsx_tasas, FECHA_DESCARGA)
    assert list(tabla.columns) == COLUMNAS
    pasiva = tabla[tabla["indicador"] == "tasa_pasiva_referencial"]
    assert pasiva["fecha"].tolist() == ["2024-11-01", "2024-12-01", "2025-01-01", "2025-02-01"]
    assert pasiva["valor"].tolist() == [1.11, 1.3, 1.5, 1.7]
    assert set(tabla["unidad"]) == {"% anual"}
    assert set(tabla["fuente"]) == {tasas.FUENTE}


def test_limpiar_redondea_a_dos_decimales(xlsx_tasas):
    def cambio(hoja):
        hoja["F10"] = 2.2249

    tabla = tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)
    activa = tabla[tabla["indicador"] == "tasa_activa_referencial"]
    assert activa["valor"].tolist() == [2.22, 2.45, 2.6, 2.8]


def test_limpiar_rechaza_cabecera_sin_las_tasas_esperadas(xlsx_tasas):
    def cambio(hoja):
        hoja["E9"] = "Captación (2)"

    with pytest.raises(FormatoInesperadoError, match="cabecera"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_meses_mal_escritos(xlsx_tasas):
    def cambio(hoja):
        hoja["B10"] = "Nov."

    with pytest.raises(FormatoInesperadoError, match="Mes no reconocido"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_mes_sin_anio(xlsx_tasas):
    def cambio(hoja):
        hoja["A10"] = None

    with pytest.raises(FormatoInesperadoError, match="Mes sin año"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_mes_sin_valor(xlsx_tasas):
    def cambio(hoja):
        hoja["E10"] = None

    with pytest.raises(FormatoInesperadoError, match="Valor vacío"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_una_hoja_sin_filas_de_datos(xlsx_tasas):
    def cambio(hoja):
        hoja.delete_rows(10, hoja.max_row)

    with pytest.raises(FormatoInesperadoError, match="ningún dato"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_archivo_que_no_es_xlsx():
    with pytest.raises(FormatoInesperadoError, match="No se pudo leer"):
        tasas.limpiar(b"<html>404</html>", FECHA_DESCARGA)


def test_extraer_indice_vigente_elige_el_boletin_con_numero_mas_alto():
    assert tasas.extraer_indice_vigente(HTML_PUBLICACIONES) == URL_INDICE


def test_descubrir_url_sigue_el_indice_hasta_el_archivo():
    cliente = ClienteFalso(
        {tasas.PAGINA_PUBLICACIONES: HTML_PUBLICACIONES, URL_INDICE: HTML_INDICE}
    )
    assert tasas.descubrir_url(cliente, date(2026, 11, 13)) == URL_ARCHIVO


def test_extraer_enlace_falla_si_el_boletin_no_trae_el_cuadro():
    with pytest.raises(FormatoInesperadoError, match="no enlaza"):
        tasas.extraer_enlace("<p>sin cuadros</p>", URL_INDICE)


def test_extraer_indice_vigente_falla_si_no_hay_boletines():
    with pytest.raises(FormatoInesperadoError, match="No se encontraron boletines"):
        tasas.extraer_indice_vigente("<p>vacío</p>")


def test_limpiar_rechaza_tasas_mensuales_sin_nombre_de_mes(xlsx_tasas):
    def cambio(hoja):
        hoja["B14"] = None

    with pytest.raises(FormatoInesperadoError, match="sin nombre de mes"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_mes_faltante(xlsx_tasas):
    def cambio(hoja):
        hoja.delete_rows(14, 4)

    with pytest.raises(FormatoInesperadoError, match="Faltan meses"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_cuadro_que_no_declara_porcentaje(xlsx_tasas):
    def cambio(hoja):
        hoja["A4"] = "Puntos básicos"

    with pytest.raises(FormatoInesperadoError, match="unidad"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_columnas_de_tasas_repetidas(xlsx_tasas):
    def cambio(hoja):
        hoja["G9"] = "Activa (4)"

    with pytest.raises(FormatoInesperadoError, match="repetidas"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_valores_no_numericos(xlsx_tasas):
    def cambio(hoja):
        hoja["E10"] = "n.d."

    with pytest.raises(FormatoInesperadoError, match="no numérico"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)


def test_limpiar_ubica_las_tasas_aunque_cambien_de_columna(xlsx_tasas):
    def cambio(hoja):
        hoja.insert_cols(5)

    original = tasas.limpiar(xlsx_tasas, FECHA_DESCARGA)
    desplazado = tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)
    assert desplazado.equals(original)


def test_limpiar_acepta_el_anio_guardado_como_numero(xlsx_tasas):
    def cambio(hoja):
        hoja["A10"], hoja["A18"] = 2024, 2025

    original = tasas.limpiar(xlsx_tasas, FECHA_DESCARGA)
    assert tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA).equals(original)


def test_extraer_enlace_toma_el_cuadro_de_tasas_referenciales():
    assert tasas.extraer_enlace(HTML_INDICE, URL_INDICE) == URL_ARCHIVO


def test_limpiar_rechaza_numeros_guardados_como_texto(xlsx_tasas):
    def cambio(hoja):
        hoja["E10"] = "1.11"

    with pytest.raises(FormatoInesperadoError, match="no numérico"):
        tasas.limpiar(_modificar(xlsx_tasas, cambio), FECHA_DESCARGA)
