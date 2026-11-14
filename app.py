"""Tablero de datos abiertos de Ecuador.

Lee únicamente los CSV de data/procesados/; no consulta las fuentes en vivo.

Uso:
    streamlit run app.py
"""

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from tablero_ecuador import tablero

DIRECTORIO_PROCESADOS = Path(__file__).parent / "data" / "procesados"
FORMATO_FECHA = "DD/MM/YYYY"
CLAVE_COMPARADOS = "comparados"


@st.cache_data(ttl="1h")
def cargar_datos() -> pd.DataFrame:
    return tablero.cargar_datos(DIRECTORIO_PROCESADOS)


def elegir_indicadores(datos: pd.DataFrame) -> list[str]:
    """Selector del indicador principal y, opcionalmente, de otros para comparar."""
    disponibles = tablero.indicadores_disponibles(datos)
    principal = st.sidebar.selectbox("Indicador", disponibles, format_func=tablero.etiqueta)
    otros = [indicador for indicador in disponibles if indicador != principal]
    # Al cambiar el indicador principal se conserva el resto de la comparación.
    previos = st.session_state.get(CLAVE_COMPARADOS, [])
    st.session_state[CLAVE_COMPARADOS] = [indicador for indicador in previos if indicador in otros]
    comparados = st.sidebar.multiselect(
        "Comparar con",
        otros,
        key=CLAVE_COMPARADOS,
        format_func=tablero.etiqueta,
        placeholder="Elige otros indicadores",
        help="Agrega indicadores al mismo gráfico. Todos se miden en porcentaje.",
    )
    return [principal, *comparados]


def elegir_rango(datos: pd.DataFrame, indicadores: list[str]) -> tuple[date, date]:
    """Filtro por rango de fechas, limitado a los meses con datos."""
    primera, ultima = tablero.rango_de_fechas(datos, indicadores)
    st.sidebar.caption(
        f"Datos disponibles de {primera:%m/%Y} a {ultima:%m/%Y} para la selección actual."
    )
    desde = st.sidebar.date_input(
        "Desde",
        value=tablero.inicio_sugerido(primera, ultima),
        min_value=primera,
        max_value=ultima,
        format=FORMATO_FECHA,
    )
    hasta = st.sidebar.date_input(
        "Hasta", value=ultima, min_value=primera, max_value=ultima, format=FORMATO_FECHA
    )
    return desde, hasta


def mostrar_grafico(filtrados: pd.DataFrame, indicadores: list[str]) -> None:
    titulo = " y ".join(tablero.etiqueta(indicador) for indicador in indicadores[:2])
    if len(indicadores) > 2:
        titulo = "Comparación de indicadores"
    st.subheader(titulo)
    st.plotly_chart(tablero.crear_grafico(filtrados, indicadores), width="stretch")
    sin_datos = [i for i in indicadores if i not in set(filtrados["indicador"])]
    if sin_datos:
        nombres = ", ".join(tablero.etiqueta(indicador) for indicador in sin_datos)
        st.info(f"Sin datos en el rango elegido para: {nombres}.")


def mostrar_tabla(filtrados: pd.DataFrame) -> None:
    st.subheader("Datos")
    st.dataframe(
        tablero.tabla_para_mostrar(filtrados),
        hide_index=True,
        width="stretch",
        column_config={
            "Fecha": st.column_config.DateColumn(format="MM/YYYY"),
            "Valor": st.column_config.NumberColumn(format="%.2f"),
            "Fecha de descarga": st.column_config.DateColumn(format=FORMATO_FECHA),
        },
    )
    st.download_button(
        "Descargar CSV",
        data=tablero.a_csv(filtrados),
        file_name="datos_ecuador.csv",
        mime="text/csv",
    )


def mostrar_fuentes(datos: pd.DataFrame) -> None:
    st.subheader("Fuentes y última actualización")
    for fila in tablero.resumen_de_fuentes(datos).to_dict("records"):
        st.markdown(
            f"**{fila['Fuente']}**  \n"
            f"{fila['Indicadores']}  \n"
            f"Último dato: {fila['Último dato']} · Fecha de descarga: {fila['Fecha de descarga']}"
        )
    st.caption(
        "«Último dato» es el mes más reciente publicado por la fuente; «Fecha de descarga» es "
        "cuándo se obtuvo la versión mostrada. Los datos del INEC se publican bajo licencia "
        "Creative Commons Atribución 4.0 Internacional."
    )
    if not any(indicador.startswith("tasa_") for indicador in set(datos["indicador"])):
        st.caption(
            "Las tasas de interés del Banco Central del Ecuador no están disponibles en esta "
            "copia: se generan localmente con `python scripts/actualizar_datos.py`."
        )


def main() -> None:
    st.set_page_config(page_title="Tablero de datos abiertos de Ecuador", layout="wide")
    st.title("Tablero de datos abiertos de Ecuador")
    st.caption("Inflación, empleo y tasas de interés con datos públicos del INEC y del BCE.")
    datos = cargar_datos()
    if datos.empty:
        st.error(
            "No hay datos procesados. Ejecuta `python scripts/actualizar_datos.py` para generarlos."
        )
        return
    st.sidebar.header("Filtros")
    indicadores = elegir_indicadores(datos)
    desde, hasta = elegir_rango(datos, indicadores)
    if desde > hasta:
        st.warning("La fecha «Desde» es posterior a «Hasta». Ajusta el rango para ver los datos.")
    else:
        filtrados = tablero.filtrar(datos, indicadores, desde, hasta)
        mostrar_grafico(filtrados, indicadores)
        mostrar_tabla(filtrados)
    mostrar_fuentes(datos)


main()
