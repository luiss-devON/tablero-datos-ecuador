# Tablero de datos abiertos de Ecuador

[![Pruebas](https://github.com/luiss-devON/tablero-datos-ecuador/actions/workflows/pruebas.yml/badge.svg)](https://github.com/luiss-devON/tablero-datos-ecuador/actions/workflows/pruebas.yml)

Tablero interactivo con indicadores económicos mensuales de Ecuador, construido con datos
públicos del Instituto Nacional de Estadística y Censos (INEC) y del Banco Central del
Ecuador (BCE).

> **Estado:** versión 1 completa en local. La actualización automática está configurada y las
> instrucciones de despliegue están en [docs/despliegue.md](docs/despliegue.md); el tablero
> todavía no está publicado.

## Qué ofrece el tablero

- Selector de indicador y comparación de varios indicadores en un mismo gráfico.
- Filtro por rango de fechas.
- Gráfico interactivo de serie de tiempo.
- Tabla con los datos filtrados y descarga en CSV.
- Fuente de cada indicador, su último dato y la fecha de descarga.

## Indicadores

| Indicador | Nombre en los datos | Unidad | Fuente | Desde |
|---|---|---|---|---|
| Inflación mensual | `inflacion_mensual` | % | INEC, Índice de Precios al Consumidor | feb-1969 |
| Inflación anual | `inflacion_anual` | % | INEC, Índice de Precios al Consumidor | ene-1970 |
| Desempleo (nacional) | `desempleo` | % | INEC, ENEMDU | sep-2020 |
| Empleo adecuado/pleno (nacional) | `empleo_adecuado` | % | INEC, ENEMDU | sep-2020 |
| Subempleo (nacional) | `subempleo` | % | INEC, ENEMDU | sep-2020 |
| Tasa activa referencial | `tasa_activa_referencial` | % anual | BCE, Información Estadística Mensual | ene-2015 |
| Tasa pasiva referencial | `tasa_pasiva_referencial` | % anual | BCE, Información Estadística Mensual | ene-2015 |

Los indicadores de empleo empiezan en septiembre de 2020 porque antes la encuesta no era
mensual. El detalle de cada fuente (URL, formato, estructura, licencia y limitaciones) está en
[docs/fuentes.md](docs/fuentes.md).

## Requisitos

- Python 3.11 o superior

## Instalación

```bash
python -m venv .venv
```

Activa el entorno (`.venv\Scripts\activate` en Windows, `source .venv/bin/activate` en Linux y
macOS) e instala el proyecto con las herramientas de desarrollo:

```bash
pip install -e ".[dev]"
```

## Ejecutar el tablero

```bash
streamlit run app.py
```

El tablero lee únicamente los CSV de `data/procesados/`; no consulta las fuentes en vivo. Si
falta el archivo de tasas de interés (no se incluye en el repositorio), el tablero funciona con
los demás indicadores; para generarlo, actualiza los datos.

## Actualizar los datos

```bash
python scripts/actualizar_datos.py
```

El script, para cada fuente:

1. Localiza el archivo más reciente a partir de la página índice de la institución.
2. Lo descarga y guarda una copia sin modificar en `data/originales/`.
3. Lo limpia y lo normaliza al esquema común.
4. Lo guarda en `data/procesados/` solo si los datos cambiaron.

Para actualizar una sola fuente:

```bash
python scripts/actualizar_datos.py --fuente inflacion
```

Los nombres válidos son `inflacion`, `empleo` y `tasas_interes`. Si una fuente falla, el script
continúa con las demás y termina con código de salida 1.

Si una fuente cambia la estructura de su archivo, la ingesta se detiene con un error que
describe la diferencia, en lugar de intentar interpretarla. Además de la estructura, se
comprueba que cada serie tenga todos sus meses, que los indicadores de una fuente terminen en
el mismo mes y que los datos nuevos no pierdan meses ya guardados. Estas comprobaciones cubren
los cambios previstos, no cualquier cambio posible: conviene revisar el resultado de cada
actualización.

## Actualización automática y despliegue

Un workflow de GitHub Actions actualiza los datos del INEC una vez al mes y hace commit solo
si cambiaron. Los detalles, sus limitaciones y los pasos para publicar el tablero en Streamlit
Community Cloud están en [docs/despliegue.md](docs/despliegue.md).

`requirements.txt` existe para el despliegue y el workflow; repite las dependencias de
`pyproject.toml` y una prueba comprueba que coincidan.

## Esquema de los datos

Cada archivo de `data/procesados/` es un CSV en UTF-8 con una fila por indicador y mes:

| Columna | Descripción |
|---|---|
| `fecha` | Primer día del mes de referencia (`AAAA-MM-01`) |
| `indicador` | Nombre del indicador (ver tabla de indicadores) |
| `valor` | Valor numérico |
| `unidad` | Unidad del valor |
| `fuente` | Institución y operación estadística de origen |
| `fecha_descarga` | Fecha en que se descargó la versión de los datos guardada |

Los valores del INEC se guardan con la precisión completa del archivo original. Las tasas del
BCE se redondean a dos decimales, que es la precisión con la que se publican.

## Estructura del repositorio

```
app.py              Interfaz del tablero (Streamlit)
tablero_ecuador/    Ingesta y limpieza (un módulo por fuente) y lógica del tablero
scripts/            Script de actualización de datos
tests/              Pruebas; no usan la red
tests/datos/        Archivos de muestra para las pruebas
data/procesados/    Datos listos para el tablero
data/originales/    Archivos descargados sin modificar (no se versionan)
docs/fuentes.md     Reconocimiento de las fuentes de datos
docs/despliegue.md  Actualización automática y despliegue
.github/workflows/  Workflows de actualización mensual y de pruebas
LICENSE             Licencia del código (MIT)
requirements.txt    Dependencias para el despliegue
```

## Pruebas y calidad

```bash
pytest
```

```bash
ruff check .
```

```bash
ruff format .
```

Las pruebas y el linter se ejecutan también en GitHub Actions con cada cambio en `main`,
con Python 3.11 y 3.12.

## Licencia

El código de este repositorio se distribuye bajo la [licencia MIT](LICENSE). Los datos tienen
sus propias condiciones, que se detallan a continuación.

## Fuentes y licencias de los datos

- **INEC** (inflación y empleo): datos publicados bajo licencia
  [Creative Commons Atribución 4.0 Internacional](http://creativecommons.org/licenses/by/4.0/).
  Fuente: Instituto Nacional de Estadística y Censos, <https://www.ecuadorencifras.gob.ec>.
  Este repositorio incluye los datos procesados, que son una transformación de los originales
  (selección de indicadores y cambio de formato).
- **BCE** (tasas de interés): el Banco Central del Ecuador no publica una licencia de uso
  explícita, por lo que **sus series de datos no se incluyen en este repositorio**
  (`docs/fuentes.md` cita unos pocos valores sueltos como referencia de cotejo). El archivo
  `data/procesados/tasas_interes.csv` se genera localmente al ejecutar el script de
  actualización. Fuente: Banco Central del Ecuador, <https://www.bce.fin.ec>.
