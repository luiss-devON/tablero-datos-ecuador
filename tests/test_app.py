"""Pruebas de la interfaz con el simulador de Streamlit, sobre datos de prueba."""

from datetime import date
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from tablero_ecuador import tablero
from tablero_ecuador.almacen import guardar_si_cambio
from tablero_ecuador.esquema import Observacion, construir_tabla

APP = str(Path(__file__).parents[1] / "app.py")


@pytest.fixture(autouse=True)
def _sin_cache():
    """La app guarda los datos en caché; cada prueba debe partir de cero."""
    st.cache_data.clear()


def _guardar(directorio: Path, indicador: str, fuente: str) -> None:
    observaciones = [Observacion(date(2026, mes, 1), indicador, mes / 10) for mes in (1, 2, 3)]
    tabla = construir_tabla(observaciones, "%", fuente, date(2026, 11, 13))
    guardar_si_cambio(tabla, directorio / f"{indicador}.csv")


@pytest.fixture
def app(tmp_path, monkeypatch) -> AppTest:
    """La app leyendo un directorio temporal en lugar de data/procesados."""
    _guardar(tmp_path, "inflacion_mensual", "Fuente A")
    _guardar(tmp_path, "desempleo", "Fuente B")
    original = tablero.cargar_datos
    monkeypatch.setattr(tablero, "cargar_datos", lambda _directorio: original(tmp_path))
    return AppTest.from_file(APP, default_timeout=30)


def test_la_app_muestra_todas_las_secciones(app):
    app.run()
    assert not app.exception
    assert app.title[0].value == "Tablero de datos abiertos de Ecuador"
    assert [s.value for s in app.subheader] == [
        "Inflación mensual",
        "Datos",
        "Fuentes y última actualización",
    ]
    assert app.sidebar.selectbox[0].options == ["Inflación mensual", "Desempleo"]
    assert len(app.dataframe) == 1
    fuentes = [m.value for m in app.markdown if "Último dato" in m.value]
    assert len(fuentes) == 2
    assert "Último dato: 03/2026 · Fecha de descarga: 13/11/2026" in fuentes[0]
    assert len(app.dataframe[0].value) == 3


def test_comparar_indicadores_agrega_sus_datos(app):
    app.run()
    app.sidebar.multiselect[0].select("desempleo").run()
    assert not app.exception
    assert app.subheader[0].value == "Inflación mensual y Desempleo"
    assert set(app.dataframe[0].value["Indicador"]) == {"Inflación mensual", "Desempleo"}


def test_el_filtro_de_fechas_recorta_la_tabla(app):
    app.run()
    app.sidebar.date_input[0].set_value(date(2026, 2, 1)).run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 2


def test_un_rango_invertido_muestra_un_aviso(app):
    app.run()
    app.sidebar.date_input[0].set_value(date(2026, 3, 1))
    app.sidebar.date_input[1].set_value(date(2026, 1, 1)).run()
    assert not app.exception
    assert len(app.warning) == 1
    assert [s.value for s in app.subheader] == ["Fuentes y última actualización"]


def test_sin_datos_la_app_explica_como_generarlos(tmp_path, monkeypatch):
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    original = tablero.cargar_datos
    monkeypatch.setattr(tablero, "cargar_datos", lambda _directorio: original(vacio))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "actualizar_datos.py" in app.error[0].value


AVISO_TASAS = "tasas de interés del Banco Central del Ecuador no están disponibles"


def test_sin_tasas_la_app_avisa_que_se_generan_localmente(app):
    app.run()
    assert any(AVISO_TASAS in caption.value for caption in app.caption)


def test_con_tasas_la_app_no_muestra_el_aviso(app, tmp_path):
    _guardar(tmp_path, "tasa_activa_referencial", "Fuente C")
    app.run()
    assert not app.exception
    assert not any(AVISO_TASAS in caption.value for caption in app.caption)


def test_cambiar_el_indicador_principal_conserva_el_resto_de_la_comparacion(app, tmp_path):
    _guardar(tmp_path, "subempleo", "Fuente B")
    app.run()
    app.sidebar.multiselect[0].select("desempleo").select("subempleo").run()
    app.sidebar.selectbox[0].select("desempleo").run()
    assert not app.exception
    assert app.sidebar.multiselect[0].value == ["subempleo"]
    assert set(app.dataframe[0].value["Indicador"]) == {"Desempleo", "Subempleo"}
