"""Lógica del tablero: carga de los CSV procesados, filtros, gráfico y resúmenes.

No depende de Streamlit para poder probarse de forma aislada.
"""

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from tablero_ecuador.almacen import leer_tabla
from tablero_ecuador.esquema import COLUMNAS

ETIQUETAS = {
    "inflacion_mensual": "Inflación mensual",
    "inflacion_anual": "Inflación anual",
    "desempleo": "Desempleo",
    "empleo_adecuado": "Empleo adecuado/pleno",
    "subempleo": "Subempleo",
    "tasa_activa_referencial": "Tasa de interés activa referencial",
    "tasa_pasiva_referencial": "Tasa de interés pasiva referencial",
}
ENCABEZADOS = {
    "fecha": "Fecha",
    "indicador": "Indicador",
    "valor": "Valor",
    "unidad": "Unidad",
    "fuente": "Fuente",
    "fecha_descarga": "Fecha de descarga",
}
# Paleta de Okabe e Ito, distinguible con daltonismo; se omite el negro y se empieza por
# los tonos claros para que las líneas se vean bien con tema claro y oscuro.
COLORES = ["#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#0072B2", "#999999"]
ANIOS_INICIALES = 10


def etiqueta(indicador: str) -> str:
    """Nombre legible de un indicador; si no está registrado, devuelve su nombre técnico."""
    return ETIQUETAS.get(indicador, indicador)


def cargar_datos(directorio: Path) -> pd.DataFrame:
    """Une todos los CSV procesados en una tabla con las fechas ya convertidas."""
    tablas = [leer_tabla(ruta) for ruta in sorted(directorio.glob("*.csv"))]
    if not tablas:
        return pd.DataFrame(columns=COLUMNAS)
    datos = pd.concat(tablas, ignore_index=True)
    datos["fecha"] = pd.to_datetime(datos["fecha"]).dt.date
    datos["fecha_descarga"] = pd.to_datetime(datos["fecha_descarga"]).dt.date
    return datos


def indicadores_disponibles(datos: pd.DataFrame) -> list[str]:
    """Indicadores presentes en los datos, en el orden de `ETIQUETAS`."""
    presentes = set(datos["indicador"])
    conocidos = [indicador for indicador in ETIQUETAS if indicador in presentes]
    return conocidos + sorted(presentes - set(ETIQUETAS))


def rango_de_fechas(datos: pd.DataFrame, indicadores: list[str]) -> tuple[date, date]:
    """Primer y último mes con datos de los indicadores elegidos."""
    fechas = datos.loc[datos["indicador"].isin(indicadores), "fecha"]
    return fechas.min(), fechas.max()


def inicio_sugerido(primera: date, ultima: date) -> date:
    """Inicio por defecto del filtro: los últimos años, sin salirse de los datos."""
    hace_unos_anios = ultima.replace(year=ultima.year - ANIOS_INICIALES)
    return max(primera, hace_unos_anios)


def filtrar(datos: pd.DataFrame, indicadores: list[str], desde: date, hasta: date) -> pd.DataFrame:
    """Filas de los indicadores elegidos entre los meses de `desde` y `hasta`, ambos incluidos."""
    desde = desde.replace(day=1)
    seleccion = (
        datos["indicador"].isin(indicadores) & (datos["fecha"] >= desde) & (datos["fecha"] <= hasta)
    )
    return datos[seleccion].sort_values(["indicador", "fecha"]).reset_index(drop=True)


def crear_grafico(datos: pd.DataFrame, indicadores: list[str]) -> go.Figure:
    """Serie de tiempo con una línea por indicador."""
    figura = go.Figure()
    for posicion, indicador in enumerate(indicadores):
        serie = datos[datos["indicador"] == indicador]
        if serie.empty:
            continue
        unidad = serie["unidad"].iloc[0]
        nombre = etiqueta(indicador)
        figura.add_trace(
            go.Scatter(
                x=serie["fecha"],
                y=serie["valor"],
                mode="lines",
                name=nombre,
                line={"color": COLORES[posicion % len(COLORES)], "width": 2},
                hovertemplate=f"%{{x|%m/%Y}}: %{{y:.2f}} {unidad}<extra>{nombre}</extra>",
            )
        )
    figura.update_layout(
        xaxis={"title": "Fecha", "tickformat": "%m/%Y"},
        yaxis={"title": "Porcentaje", "ticksuffix": " %"},
        hovermode="x unified",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
        margin={"l": 10, "r": 10, "t": 40, "b": 10},
        separators=",.",
        showlegend=True,
    )
    return figura


def tabla_para_mostrar(datos: pd.DataFrame) -> pd.DataFrame:
    """Tabla con nombres legibles, de la fecha más reciente a la más antigua."""
    tabla = datos.sort_values(["fecha", "indicador"], ascending=[False, True]).copy()
    tabla["indicador"] = tabla["indicador"].map(etiqueta)
    return tabla.rename(columns=ENCABEZADOS).reset_index(drop=True)


def a_csv(datos: pd.DataFrame) -> bytes:
    """Serializa los datos con el esquema original; lleva BOM para que Excel lea las tildes."""
    return datos[COLUMNAS].to_csv(index=False).encode("utf-8-sig")


def resumen_de_fuentes(datos: pd.DataFrame) -> pd.DataFrame:
    """Por cada fuente: sus indicadores, el último mes con datos y la fecha de descarga."""
    filas = []
    for fuente, grupo in datos.groupby("fuente", sort=True):
        nombres = [etiqueta(i) for i in indicadores_disponibles(grupo)]
        filas.append(
            {
                "Fuente": fuente,
                "Indicadores": ", ".join(nombres),
                "Último dato": grupo["fecha"].max().strftime("%m/%Y"),
                "Fecha de descarga": grupo["fecha_descarga"].max().strftime("%d/%m/%Y"),
            }
        )
    return pd.DataFrame(
        filas, columns=["Fuente", "Indicadores", "Último dato", "Fecha de descarga"]
    )
