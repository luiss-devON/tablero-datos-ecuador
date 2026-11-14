from datetime import date

from tablero_ecuador.almacen import guardar_si_cambio, leer_tabla
from tablero_ecuador.esquema import Observacion, construir_tabla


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
