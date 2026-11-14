from datetime import date

import pytest

from tablero_ecuador.esquema import (
    COLUMNAS,
    FormatoInesperadoError,
    Observacion,
    construir_tabla,
    validar_tabla,
)
from tablero_ecuador.fechas import fecha_de_periodo_abreviado, numero_de_mes

HOY = date(2026, 11, 13)


def _tabla(observaciones):
    return construir_tabla(observaciones, "%", "Fuente de prueba", HOY)


def test_construir_tabla_aplica_el_esquema_y_ordena():
    tabla = _tabla(
        [
            Observacion(date(2026, 2, 1), "b", 2.0),
            Observacion(date(2026, 1, 1), "b", 1.0),
            Observacion(date(2026, 1, 1), "a", 3.0),
        ]
    )
    assert list(tabla.columns) == COLUMNAS
    assert tabla["indicador"].tolist() == ["a", "b", "b"]
    assert tabla["fecha"].tolist() == ["2026-01-01", "2026-01-01", "2026-02-01"]
    assert set(tabla["fecha_descarga"]) == {"2026-11-13"}
    assert set(tabla["fuente"]) == {"Fuente de prueba"}


def test_construir_tabla_rechaza_datos_vacios():
    with pytest.raises(FormatoInesperadoError, match="ningún dato"):
        _tabla([])


def test_validar_tabla_rechaza_fechas_repetidas():
    repetida = Observacion(date(2026, 1, 1), "a", 1.0)
    with pytest.raises(FormatoInesperadoError, match="repetidas"):
        _tabla([repetida, repetida])


def test_validar_tabla_rechaza_fechas_que_no_son_primer_dia_de_mes():
    with pytest.raises(FormatoInesperadoError, match="primer día"):
        _tabla([Observacion(date(2026, 1, 15), "a", 1.0)])


def test_validar_tabla_rechaza_valores_vacios():
    with pytest.raises(FormatoInesperadoError, match="vacías"):
        _tabla([Observacion(date(2026, 1, 1), "a", float("nan"))])


def test_validar_tabla_rechaza_columnas_inesperadas():
    tabla = _tabla([Observacion(date(2026, 1, 1), "a", 1.0)])
    with pytest.raises(FormatoInesperadoError, match="Columnas"):
        validar_tabla(tabla.rename(columns={"valor": "dato"}))


@pytest.mark.parametrize(
    ("nombre", "numero"), [("Enero", 1), (" septiembre ", 9), ("dic", 12), ("MAY", 5)]
)
def test_numero_de_mes(nombre, numero):
    assert numero_de_mes(nombre) == numero


def test_numero_de_mes_rechaza_nombres_desconocidos():
    with pytest.raises(FormatoInesperadoError, match="Mes no reconocido"):
        numero_de_mes("sept")


def test_fecha_de_periodo_abreviado():
    assert fecha_de_periodo_abreviado("may-26") == date(2026, 5, 1)
    assert fecha_de_periodo_abreviado("dic-07") == date(2007, 12, 1)


@pytest.mark.parametrize("periodo", ["mayo-26", "may-2026", "26-may", "", "xyz-26"])
def test_fecha_de_periodo_abreviado_rechaza_formatos_desconocidos(periodo):
    with pytest.raises(FormatoInesperadoError):
        fecha_de_periodo_abreviado(periodo)
