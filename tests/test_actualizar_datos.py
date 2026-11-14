"""Pruebas del script de actualización con un cliente sin red y directorios temporales."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest
from conftest import ClienteFalso

from tablero_ecuador import inflacion
from tablero_ecuador.almacen import leer_tabla

RUTA_SCRIPT = Path(__file__).parents[1] / "scripts" / "actualizar_datos.py"
URL_ZIP = (
    "https://www.ecuadorencifras.gob.ec/documentos/web-inec/Inflacion/2026/septiembre/"
    "Tabulados_y_series_historicas_CSV.zip"
)


@pytest.fixture(scope="module")
def script():
    especificacion = importlib.util.spec_from_file_location("actualizar_datos", RUTA_SCRIPT)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["actualizar_datos"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def _cliente(contenido_zip: bytes) -> ClienteFalso:
    """Cliente que solo conoce la fuente de inflación; las demás fallan."""
    pagina = inflacion.PAGINA_INDICE.format(anio=date.today().year)
    return ClienteFalso({pagina: f'<a href="{URL_ZIP}">CSV</a>', URL_ZIP: contenido_zip})


def test_main_guarda_el_csv_procesado_y_el_original(script, zip_inflacion, tmp_path):
    codigo = script.main(["--fuente", "inflacion"], _cliente(zip_inflacion), tmp_path)
    assert codigo == 0
    tabla = leer_tabla(tmp_path / "procesados" / "inflacion.csv")
    assert set(tabla["indicador"]) == {"inflacion_mensual", "inflacion_anual"}
    assert set(tabla["fecha_descarga"]) == {date.today().isoformat()}
    assert (tmp_path / "originales" / "inflacion.zip").read_bytes() == zip_inflacion


def test_main_devuelve_1_si_una_fuente_falla_pero_actualiza_las_demas(
    script, zip_inflacion, tmp_path, capsys
):
    codigo = script.main([], _cliente(zip_inflacion), tmp_path)
    assert codigo == 1
    assert (tmp_path / "procesados" / "inflacion.csv").exists()
    assert not (tmp_path / "procesados" / "empleo.csv").exists()
    errores = capsys.readouterr().err
    assert "[empleo] ERROR" in errores
    assert "[tasas_interes] ERROR" in errores


def test_main_no_guarda_el_original_si_la_limpieza_falla(script, zip_inflacion, tmp_path):
    script.main(["--fuente", "inflacion"], _cliente(zip_inflacion), tmp_path)
    codigo = script.main(["--fuente", "inflacion"], _cliente(b"<html>error</html>"), tmp_path)
    assert codigo == 1
    assert (tmp_path / "originales" / "inflacion.zip").read_bytes() == zip_inflacion
    assert len(leer_tabla(tmp_path / "procesados" / "inflacion.csv")) == 2 * 33


def test_main_rechaza_fuentes_desconocidas(script, tmp_path):
    with pytest.raises(SystemExit) as salida:
        script.main(["--fuente", "tasas"], ClienteFalso({}), tmp_path)
    assert salida.value.code == 2


def test_guardar_original_ignora_los_parametros_de_la_url(script, tmp_path):
    fuente = script.FUENTES[1]
    ruta = script.guardar_original(
        b"x", fuente, "https://ejemplo.test/a/Archivo.XLSX?v=3", tmp_path
    )
    assert ruta == tmp_path / "originales" / "empleo.xlsx"
    assert ruta.read_bytes() == b"x"
