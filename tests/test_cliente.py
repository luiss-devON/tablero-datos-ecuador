"""Pruebas de ClienteHttp contra un servidor local; no usan Internet."""

import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tablero_ecuador.cliente import ClienteHttp

RESPUESTAS = {
    "/pagina": (200, "Índice de precios".encode()),
    "/caido": (500, b"error"),
}


class _Manejador(BaseHTTPRequestHandler):
    def _responder(self, con_cuerpo: bool) -> None:
        codigo, cuerpo = RESPUESTAS.get(self.path, (404, b"no existe"))
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        if con_cuerpo:
            self.wfile.write(cuerpo)

    def do_GET(self) -> None:
        self._responder(con_cuerpo=True)

    def do_HEAD(self) -> None:
        self._responder(con_cuerpo=False)

    def log_message(self, *argumentos) -> None:
        """Silencia el registro de peticiones."""


@pytest.fixture(scope="module")
def servidor():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def test_existe_distingue_una_pagina_de_un_404(servidor):
    cliente = ClienteHttp()
    assert cliente.existe(f"{servidor}/pagina") is True
    assert cliente.existe(f"{servidor}/ausente") is False


def test_existe_no_oculta_otros_errores_del_servidor(servidor):
    with pytest.raises(urllib.error.HTTPError):
        ClienteHttp().existe(f"{servidor}/caido")


def test_binario_y_texto_devuelven_el_contenido(servidor):
    cliente = ClienteHttp()
    assert cliente.binario(f"{servidor}/pagina") == "Índice de precios".encode()
    assert cliente.texto(f"{servidor}/pagina") == "Índice de precios"


def test_binario_falla_si_la_pagina_no_existe(servidor):
    with pytest.raises(urllib.error.HTTPError):
        ClienteHttp().binario(f"{servidor}/ausente")
