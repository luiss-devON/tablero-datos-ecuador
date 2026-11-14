"""Descarga, limpia y guarda los datos del tablero en data/procesados/.

Uso:
    python scripts/actualizar_datos.py
    python scripts/actualizar_datos.py --fuente inflacion
"""

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from tablero_ecuador import empleo, inflacion, tasas  # noqa: E402
from tablero_ecuador.almacen import guardar_si_cambio  # noqa: E402
from tablero_ecuador.cliente import Cliente, ClienteHttp  # noqa: E402

DIRECTORIO_ORIGINALES = RAIZ / "data" / "originales"
DIRECTORIO_PROCESADOS = RAIZ / "data" / "procesados"


@dataclass(frozen=True)
class Fuente:
    """Cómo obtener y limpiar los datos de una fuente."""

    nombre: str
    descubrir_url: Callable[[Cliente, date], str]
    limpiar: Callable[[bytes, date], pd.DataFrame]


FUENTES = [
    Fuente("inflacion", inflacion.descubrir_url, inflacion.limpiar),
    Fuente("empleo", empleo.descubrir_url, empleo.limpiar),
    Fuente("tasas_interes", tasas.descubrir_url, tasas.limpiar),
]


def guardar_original(contenido: bytes, fuente: Fuente, url: str) -> Path:
    """Conserva el archivo descargado tal cual, para poder cotejar los datos procesados."""
    extension = Path(url).suffix.lower()
    ruta = DIRECTORIO_ORIGINALES / f"{fuente.nombre}{extension}"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    return ruta


def actualizar(fuente: Fuente, cliente: Cliente, hoy: date) -> None:
    """Ejecuta la ingesta completa de una fuente."""
    url = fuente.descubrir_url(cliente, hoy)
    print(f"[{fuente.nombre}] descargando {url}")
    contenido = cliente.binario(url)
    guardar_original(contenido, fuente, url)
    tabla = fuente.limpiar(contenido, hoy)
    destino = DIRECTORIO_PROCESADOS / f"{fuente.nombre}.csv"
    cambio = guardar_si_cambio(tabla, destino)
    estado = "actualizado" if cambio else "sin cambios"
    print(f"[{fuente.nombre}] {estado}: {len(tabla)} filas hasta {tabla['fecha'].max()}")


def leer_argumentos() -> argparse.Namespace:
    analizador = argparse.ArgumentParser(description="Actualiza los datos del tablero.")
    nombres = [fuente.nombre for fuente in FUENTES]
    analizador.add_argument(
        "--fuente",
        choices=nombres,
        action="append",
        help="Fuente a actualizar (por defecto, todas)",
    )
    return analizador.parse_args()


def main() -> int:
    """Actualiza las fuentes pedidas; devuelve 1 si alguna falló."""
    elegidas = leer_argumentos().fuente
    cliente = ClienteHttp()
    hoy = date.today()
    fallos = 0
    for fuente in FUENTES:
        if elegidas and fuente.nombre not in elegidas:
            continue
        try:
            actualizar(fuente, cliente, hoy)
        except Exception as error:  # una fuente caída no debe impedir actualizar las demás
            fallos += 1
            print(f"[{fuente.nombre}] ERROR: {error}", file=sys.stderr)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
