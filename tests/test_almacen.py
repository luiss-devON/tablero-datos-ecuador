from datetime import date

import pytest

from tablero_ecuador.almacen import guardar_si_cambio, leer_tabla
from tablero_ecuador.esquema import FormatoInesperadoError, Observacion, construir_tabla


def _tabla(valor: float, fecha_descarga: date):
    observaciones = [Observacion(date(2026, 1, 1), "a", valor)]
    return construir_tabla(observaciones, "%", "Fuente de prueba", fecha_descarga)


def test_guardar_crea_el_archivo_y_conserva_la_precision(tmp_path):
    ruta = tmp_path / "procesados" / "a.csv"
    valor = float("0.30072595527781998")
    assert guardar_si_cambio(_tabla(valor, date(2026, 11, 13)), ruta) is True
    assert leer_tabla(ruta)["valor"].iloc[0] == valor


def test_guardar_no_reescribe_si_solo_cambia_la_fecha_de_descarga(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_tabla(1.5, date(2026, 11, 13)), ruta)
    assert guardar_si_cambio(_tabla(1.5, date(2026, 12, 13)), ruta) is False
    assert set(leer_tabla(ruta)["fecha_descarga"]) == {"2026-11-13"}


def test_guardar_reescribe_si_cambian_los_datos(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_tabla(1.5, date(2026, 11, 13)), ruta)
    assert guardar_si_cambio(_tabla(1.6, date(2026, 12, 13)), ruta) is True
    assert set(leer_tabla(ruta)["fecha_descarga"]) == {"2026-12-13"}


def _serie(meses: int, fecha_descarga: date = date(2026, 11, 13)):
    observaciones = [Observacion(date(2026, mes, 1), "a", 1.0) for mes in range(1, meses + 1)]
    return construir_tabla(observaciones, "%", "Fuente de prueba", fecha_descarga)


def test_guardar_acepta_meses_nuevos(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_serie(2), ruta)
    assert guardar_si_cambio(_serie(3), ruta) is True
    assert len(leer_tabla(ruta)) == 3


def test_guardar_rechaza_datos_que_pierden_meses_ya_guardados(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_serie(3), ruta)
    with pytest.raises(FormatoInesperadoError, match="pierden 2 meses"):
        guardar_si_cambio(_serie(1), ruta)
    assert len(leer_tabla(ruta)) == 3


@pytest.mark.parametrize("contenido", ["", "a,b\n1,2\n", "no es un csv"])
def test_guardar_reemplaza_un_archivo_existente_ilegible(tmp_path, contenido):
    ruta = tmp_path / "a.csv"
    ruta.write_text(contenido, encoding="utf-8")
    assert guardar_si_cambio(_serie(2), ruta) is True
    assert len(leer_tabla(ruta)) == 2


def test_leer_tabla_rechaza_un_csv_con_otras_columnas(tmp_path):
    ruta = tmp_path / "ajeno.csv"
    ruta.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(FormatoInesperadoError, match="columnas del esquema"):
        leer_tabla(ruta)


def test_leer_tabla_rechaza_valores_no_numericos(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_serie(1), ruta)
    ruta.write_text(ruta.read_text(encoding="utf-8").replace(",1.0,", ",n.d.,"), encoding="utf-8")
    with pytest.raises(FormatoInesperadoError, match="no numéricos"):
        leer_tabla(ruta)


def _serie_con_valores(valores: list[float]):
    observaciones = [
        Observacion(date(2026, mes, 1), "a", valor) for mes, valor in enumerate(valores, start=1)
    ]
    return construir_tabla(observaciones, "%", "Fuente de prueba", date(2026, 11, 13))


def test_guardar_acepta_revisiones_pequenas_de_valores_ya_guardados(tmp_path):
    ruta = tmp_path / "a.csv"
    guardar_si_cambio(_serie_con_valores([3.5, 4.0, 0.0]), ruta)
    assert guardar_si_cambio(_serie_con_valores([3.6, 3.9, 0.1]), ruta) is True
    assert leer_tabla(ruta)["valor"].tolist() == [3.6, 3.9, 0.1]


@pytest.mark.parametrize("factor", [0.01, 100])
def test_guardar_rechaza_un_cambio_de_escala(tmp_path, factor):
    ruta = tmp_path / "a.csv"
    originales = [3.5, 4.0, 4.5]
    guardar_si_cambio(_serie_con_valores(originales), ruta)
    with pytest.raises(FormatoInesperadoError, match="cambiaron de escala"):
        guardar_si_cambio(_serie_con_valores([valor * factor for valor in originales]), ruta)
    assert leer_tabla(ruta)["valor"].tolist() == originales
