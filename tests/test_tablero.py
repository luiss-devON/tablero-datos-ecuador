from datetime import date

import pandas as pd
import pytest

from tablero_ecuador import tablero
from tablero_ecuador.almacen import guardar_si_cambio
from tablero_ecuador.esquema import COLUMNAS, Observacion, construir_tabla

DESCARGA = date(2026, 11, 13)


def _guardar(directorio, nombre, indicador, valores, fuente="Fuente A", unidad="%"):
    observaciones = [
        Observacion(date(2026, mes, 1), indicador, valor)
        for mes, valor in enumerate(valores, start=1)
    ]
    guardar_si_cambio(construir_tabla(observaciones, unidad, fuente, DESCARGA), directorio / nombre)


@pytest.fixture
def datos(tmp_path) -> pd.DataFrame:
    _guardar(tmp_path, "inflacion.csv", "inflacion_mensual", [0.1, 0.2, 0.3])
    _guardar(tmp_path, "empleo.csv", "desempleo", [3.5, 3.25], fuente="Fuente B")
    return tablero.cargar_datos(tmp_path)


def test_cargar_datos_une_los_csv_y_convierte_las_fechas(datos):
    assert list(datos.columns) == COLUMNAS
    assert len(datos) == 5
    assert set(datos["indicador"]) == {"inflacion_mensual", "desempleo"}
    assert datos["fecha"].min() == date(2026, 1, 1)
    assert set(datos["fecha_descarga"]) == {DESCARGA}


def test_cargar_datos_sin_archivos_devuelve_una_tabla_vacia(tmp_path):
    datos = tablero.cargar_datos(tmp_path)
    assert datos.empty
    assert list(datos.columns) == COLUMNAS


def test_indicadores_disponibles_sigue_el_orden_del_tablero(datos):
    assert tablero.indicadores_disponibles(datos) == ["inflacion_mensual", "desempleo"]


def test_etiqueta_devuelve_el_nombre_tecnico_si_no_conoce_el_indicador():
    assert tablero.etiqueta("desempleo") == "Desempleo"
    assert tablero.etiqueta("indicador_nuevo") == "indicador_nuevo"


def test_rango_de_fechas_depende_de_los_indicadores_elegidos(datos):
    assert tablero.rango_de_fechas(datos, ["desempleo"]) == (date(2026, 1, 1), date(2026, 2, 1))
    ambos = tablero.rango_de_fechas(datos, ["desempleo", "inflacion_mensual"])
    assert ambos == (date(2026, 1, 1), date(2026, 3, 1))


def test_inicio_sugerido_no_se_sale_de_los_datos():
    assert tablero.inicio_sugerido(date(1969, 2, 1), date(2026, 9, 1)) == date(2016, 9, 1)
    assert tablero.inicio_sugerido(date(2020, 9, 1), date(2026, 5, 1)) == date(2020, 9, 1)


def test_filtrar_incluye_los_extremos_del_rango(datos):
    filtrados = tablero.filtrar(datos, ["inflacion_mensual"], date(2026, 2, 1), date(2026, 3, 1))
    assert filtrados["valor"].tolist() == [0.2, 0.3]
    assert set(filtrados["indicador"]) == {"inflacion_mensual"}


def test_filtrar_puede_quedar_vacio(datos):
    filtrados = tablero.filtrar(datos, ["desempleo"], date(2026, 3, 1), date(2026, 3, 1))
    assert filtrados.empty


def test_crear_grafico_dibuja_una_linea_por_indicador_con_datos(datos):
    figura = tablero.crear_grafico(datos, ["inflacion_mensual", "desempleo", "subempleo"])
    assert [traza.name for traza in figura.data] == ["Inflación mensual", "Desempleo"]
    assert list(figura.data[0].y) == [0.1, 0.2, 0.3]
    assert figura.data[0].line.color != figura.data[1].line.color


def test_tabla_para_mostrar_usa_nombres_legibles_y_orden_reciente_primero(datos):
    tabla = tablero.tabla_para_mostrar(datos)
    assert list(tabla.columns) == [
        "Fecha",
        "Indicador",
        "Valor",
        "Unidad",
        "Fuente",
        "Fecha de descarga",
    ]
    assert tabla["Fecha"].iloc[0] == date(2026, 3, 1)
    assert set(tabla["Indicador"]) == {"Inflación mensual", "Desempleo"}


def test_a_csv_conserva_el_esquema_original(datos):
    contenido = tablero.a_csv(datos)
    assert contenido.startswith(b"\xef\xbb\xbf")
    texto = contenido.decode("utf-8-sig")
    lineas = texto.splitlines()
    assert lineas[0] == ",".join(COLUMNAS)
    assert len(lineas) == 1 + len(datos)
    assert "2026-01-01,inflacion_mensual,0.1,%,Fuente A,2026-11-13" in lineas


def test_resumen_de_fuentes_muestra_ultimo_dato_y_descarga(datos):
    resumen = tablero.resumen_de_fuentes(datos).set_index("Fuente")
    assert resumen.loc["Fuente A", "Indicadores"] == "Inflación mensual"
    assert resumen.loc["Fuente A", "Último dato"] == "03/2026"
    assert resumen.loc["Fuente B", "Último dato"] == "02/2026"
    assert resumen.loc["Fuente B", "Fecha de descarga"] == "13/11/2026"


def test_filtrar_incluye_el_mes_completo_aunque_desde_sea_a_mitad_de_mes(datos):
    filtrados = tablero.filtrar(datos, ["inflacion_mensual"], date(2026, 2, 15), date(2026, 3, 20))
    assert filtrados["fecha"].tolist() == [date(2026, 2, 1), date(2026, 3, 1)]
