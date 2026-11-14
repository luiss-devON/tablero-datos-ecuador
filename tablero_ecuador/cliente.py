"""Cliente HTTP mínimo para descargar los archivos de las fuentes."""

import urllib.error
import urllib.request
from typing import Protocol

_CABECERAS = {"User-Agent": "Mozilla/5.0 (compatible; python-urllib)"}
_ESPERA_SEGUNDOS = 60


class Cliente(Protocol):
    """Operaciones de red que necesita la ingesta; las pruebas usan un doble sin red."""

    def existe(self, url: str) -> bool: ...

    def texto(self, url: str) -> str: ...

    def binario(self, url: str) -> bytes: ...


class ClienteHttp:
    """Implementación real de `Cliente` sobre urllib."""

    def existe(self, url: str) -> bool:
        """Indica si la URL responde con éxito; un 404 cuenta como que no existe."""
        peticion = urllib.request.Request(url, headers=_CABECERAS, method="HEAD")
        try:
            with urllib.request.urlopen(peticion, timeout=_ESPERA_SEGUNDOS):
                return True
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return False
            raise

    def texto(self, url: str) -> str:
        """Descarga una página HTML como texto."""
        return self.binario(url).decode("utf-8", errors="replace")

    def binario(self, url: str) -> bytes:
        """Descarga el contenido de una URL; lanza un error si la respuesta no es exitosa."""
        peticion = urllib.request.Request(url, headers=_CABECERAS)
        with urllib.request.urlopen(peticion, timeout=_ESPERA_SEGUNDOS) as respuesta:
            return respuesta.read()
