"""Utilidades compartidas por las pruebas. Ninguna prueba usa la red."""

from datetime import date
from pathlib import Path

import pytest

DATOS = Path(__file__).parent / "datos"
FECHA_DESCARGA = date(2026, 11, 13)


class ClienteFalso:
    """Doble de `Cliente` que responde con páginas guardadas en un diccionario."""

    def __init__(self, paginas: dict[str, str | bytes]) -> None:
        self.paginas = paginas

    def existe(self, url: str) -> bool:
        return url in self.paginas

    def texto(self, url: str) -> str:
        return str(self.paginas[url])

    def binario(self, url: str) -> bytes:
        pagina = self.paginas[url]
        return pagina if isinstance(pagina, bytes) else pagina.encode()


@pytest.fixture
def zip_inflacion() -> bytes:
    return (DATOS / "inflacion_muestra.zip").read_bytes()


@pytest.fixture
def xlsx_empleo() -> bytes:
    return (DATOS / "empleo_muestra.xlsx").read_bytes()


@pytest.fixture
def xlsx_tasas() -> bytes:
    return (DATOS / "tasas_muestra_sintetica.xlsx").read_bytes()
