import io

import openpyxl
import pytest
from conftest import FECHA_DESCARGA

from tablero_ecuador import empleo
from tablero_ecuador.esquema import COLUMNAS, FormatoInesperadoError

BASE = "https://www.ecuadorencifras.gob.ec/documentos/web-inec/EMPLEO/2026"
HTML_INDICE = f"""
<a href="{BASE}/Abril_2026/202604_Tabulados_Mercado_Laboral_CSV.zip">CSV</a>
<a href="{BASE}/Febrero_2026/202602_Tabulados_Mercado_Laboral_EXCEL.xlsx">Excel</a>
<a href="{BASE}/Mayo_2026/202605_Tabulados_Mercado_Laboral_EXCEL.XLSX">Excel</a>
"""


def _modificar(xlsx: bytes, cambio) -> bytes:
    """Devuelve una copia del XLSX de muestra tras aplicar `cambio` al libro."""
    libro = openpyxl.load_workbook(io.BytesIO(xlsx))
    cambio(libro)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _valor(tabla, indicador, fecha):
    fila = tabla[(tabla["indicador"] == indicador) & (tabla["fecha"] == fecha)]
    assert len(fila) == 1
    return fila["valor"].iloc[0]


def test_limpiar_conserva_los_valores_del_archivo_original(xlsx_empleo):
    tabla = empleo.limpiar(xlsx_empleo, FECHA_DESCARGA)
    assert list(tabla.columns) == COLUMNAS
    assert set(tabla["indicador"]) == {"desempleo", "empleo_adecuado", "subempleo"}
    assert _valor(tabla, "desempleo", "2026-05-01") == pytest.approx(
        float("3.0605788153139284"), rel=1e-15
    )
    assert _valor(tabla, "desempleo", "2026-03-01") == pytest.approx(
        float("2.8898604079192594"), rel=1e-15
    )
    assert _valor(tabla, "empleo_adecuado", "2026-05-01") == pytest.approx(
        float("36.601553971996303"), rel=1e-15
    )
    assert _valor(tabla, "subempleo", "2026-05-01") == pytest.approx(
        float("18.321025159238332"), rel=1e-15
    )


def test_limpiar_descarta_los_periodos_anteriores_al_tramo_mensual(xlsx_empleo):
    tabla = empleo.limpiar(xlsx_empleo, FECHA_DESCARGA)
    fechas = sorted(set(tabla["fecha"]))
    assert fechas == ["2026-03-01", "2026-04-01", "2026-05-01"]
    assert set(tabla["unidad"]) == {"%"}
    assert set(tabla["fuente"]) == {empleo.FUENTE}


def test_limpiar_rechaza_un_libro_sin_la_hoja_de_tasas(xlsx_empleo):
    sin_hoja = _modificar(xlsx_empleo, lambda libro: libro.remove(libro[empleo.HOJA]))
    with pytest.raises(FormatoInesperadoError, match="No se pudo leer"):
        empleo.limpiar(sin_hoja, FECHA_DESCARGA)


def test_limpiar_rechaza_cabecera_cambiada(xlsx_empleo):
    def cambio(libro):
        libro[empleo.HOJA]["B2"] = "Mes"

    with pytest.raises(FormatoInesperadoError, match="Cabecera inesperada"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_periodos_mal_formados(xlsx_empleo):
    def cambio(libro):
        hoja = libro[empleo.HOJA]
        for fila in hoja.iter_rows(min_row=4):
            if fila[1].value == "may-26":
                fila[1].value = "2026/05"

    with pytest.raises(FormatoInesperadoError, match="Periodo no reconocido"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_valores_no_numericos(xlsx_empleo):
    def cambio(libro):
        hoja = libro[empleo.HOJA]
        for fila in hoja.iter_rows(min_row=4):
            if fila[1].value == "may-26" and fila[2].value == "Desempleo (%)":
                fila[3].value = "-"

    with pytest.raises(FormatoInesperadoError, match="no numérico"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_si_falta_un_indicador(xlsx_empleo):
    def cambio(libro):
        hoja = libro[empleo.HOJA]
        for fila in hoja.iter_rows(min_row=4):
            if fila[2].value == "Subempleo (%)":
                fila[2].value = "Subocupación (%)"

    with pytest.raises(FormatoInesperadoError, match="Faltan indicadores"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_una_hoja_sin_datos(xlsx_empleo):
    def cambio(libro):
        hoja = libro[empleo.HOJA]
        hoja.delete_rows(4, hoja.max_row)

    with pytest.raises(FormatoInesperadoError, match="no tiene datos"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_extraer_enlace_elige_el_excel_mas_reciente_aunque_cambie_la_extension():
    esperado = f"{BASE}/Mayo_2026/202605_Tabulados_Mercado_Laboral_EXCEL.XLSX"
    assert empleo.extraer_enlace(HTML_INDICE) == esperado


def test_extraer_enlace_falla_si_no_hay_tabulados():
    with pytest.raises(FormatoInesperadoError, match="No se encontraron tabulados"):
        empleo.extraer_enlace("<p>sin enlaces</p>")


def test_limpiar_rechaza_subcabecera_cambiada(xlsx_empleo):
    def cambio(libro):
        libro[empleo.HOJA]["D3"] = "Urbana"

    with pytest.raises(FormatoInesperadoError, match="Cabecera inesperada"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_valor_vacio(xlsx_empleo):
    def cambio(libro):
        for fila in libro[empleo.HOJA].iter_rows(min_row=4):
            if fila[1].value == "abr-26" and fila[2].value == "Desempleo (%)":
                fila[3].value = None

    with pytest.raises(FormatoInesperadoError, match="Valor vacío"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_indicador_renombrado_solo_en_el_ultimo_mes(xlsx_empleo):
    def cambio(libro):
        for fila in libro[empleo.HOJA].iter_rows(min_row=4):
            if fila[1].value == "may-26" and fila[2].value == "Desempleo (%)":
                fila[2].value = "Desempleo(%)"

    with pytest.raises(FormatoInesperadoError, match="meses distintos"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_un_mes_faltante(xlsx_empleo):
    def cambio(libro):
        hoja = libro[empleo.HOJA]
        filas = [f[0].row for f in hoja.iter_rows(min_row=4) if f[1].value == "abr-26"]
        for numero in reversed(filas):
            hoja.delete_rows(numero)

    with pytest.raises(FormatoInesperadoError, match="Faltan meses"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_limpiar_rechaza_periodos_muy_posteriores_a_la_descarga(xlsx_empleo):
    def cambio(libro):
        for fila in libro[empleo.HOJA].iter_rows(min_row=4):
            if fila[1].value in ("mar-26", "abr-26", "may-26"):
                fila[1].value = fila[1].value.replace("-26", "-99")

    with pytest.raises(FormatoInesperadoError, match="posteriores a la descarga"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)


def test_extraer_enlace_resuelve_rutas_relativas_y_nombres_con_sufijo():
    carpeta = "/documentos/web-inec/EMPLEO/2024/Octubre_2024"
    ruta = f"{carpeta}/202410_Tabulados_Mercado_Laboral_EXCEL_Final.xlsx"
    html = f'<a href="{ruta}">Excel</a>'
    assert empleo.extraer_enlace(html) == f"https://www.ecuadorencifras.gob.ec{ruta}"


def test_extraer_enlace_ordena_bien_el_cambio_de_anio():
    html = HTML_INDICE.replace("202602", "202701").replace("Febrero_2026", "Enero_2027")
    assert "202701_Tabulados" in empleo.extraer_enlace(html)


def test_limpiar_rechaza_numeros_guardados_como_texto(xlsx_empleo):
    def cambio(libro):
        for fila in libro[empleo.HOJA].iter_rows(min_row=4):
            if fila[1].value == "may-26" and fila[2].value == "Desempleo (%)":
                fila[3].value = "3.06"

    with pytest.raises(FormatoInesperadoError, match="no numérico"):
        empleo.limpiar(_modificar(xlsx_empleo, cambio), FECHA_DESCARGA)
