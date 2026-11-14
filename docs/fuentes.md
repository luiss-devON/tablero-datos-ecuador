# Fuentes de datos

Reconocimiento de las fuentes de la versión 1 del tablero (Fase 0).

- **Fecha del reconocimiento:** 2026-11-13.
- **Método:** peticiones HTTP reales con `curl` y lectura de los archivos descargados con Python (biblioteca estándar). No se usó ningún dato de memoria.
- **Leyenda de verificación:**
  - ✅ comprobado dos veces de forma independiente (investigación inicial y recomprobación posterior).
  - ☑️ comprobado una sola vez durante la investigación inicial; conviene recomprobarlo al implementar la ingesta.
  - ❓ no verificado.

## Resumen

| | Inflación | Empleo | Tasas de interés |
|---|---|---|---|
| Institución | INEC | INEC | Banco Central del Ecuador (BCE) |
| Operación | Índice de Precios al Consumidor (IPC) | ENEMDU, tabulados de mercado laboral | Información Estadística Mensual (IEM), cuadros 1.10.x |
| Formato | ZIP con ZIP anidados que contienen CSV | XLSX (también ZIP con CSV) | XLSX |
| API | No | No | No |
| URL de descarga | Cambia cada mes | Cambia cada mes | Cambia cada mes |
| Periodo mensual | ene-1969 a sep-2026 | sep-2020 a may-2026 | ene-2015 a nov-2026 |
| Último dato al 2026-11-13 | Septiembre 2026 | Mayo 2026 | Noviembre 2026 |
| Licencia | CC BY 4.0 | CC BY 4.0 | **Sin licencia explícita** |
| Autenticación o bloqueo | No | No | No |

Ninguna fuente exige autenticación ni captcha, y las tres se pueden descargar de forma automatizada. Ninguna tiene una URL fija para el archivo: en los tres casos hay que descubrir el enlace vigente a partir de una página índice.

## 1. Inflación: IPC del INEC

### Descarga

- ✅ Archivo vigente (septiembre 2026), `application/zip`, 761 601 bytes:
  `https://www.ecuadorencifras.gob.ec/documentos/web-inec/Inflacion/2026/septiembre/Tabulados_y_series_historicas_CSV.zip`
- ☑️ Existe un equivalente en Excel (`..._Excel.zip`, 5,4 MB) con los mismos valores. Se prefiere el CSV por tamaño.
- ✅ Cada archivo mensual contiene toda la serie histórica, así que basta con descargar el último.
- ✅ No hay API. ☑️ El portal `datosabiertos.gob.ec` no tiene ningún conjunto de datos del IPC.

### Estabilidad de la URL

- ✅ Patrón de 2026: `Inflacion/2026/<mes en minúsculas>/Tabulados_y_series_historicas_CSV.zip`. El servidor distingue mayúsculas: `2026/Septiembre/` devuelve 404.
- ☑️ El patrón no es consistente entre años. En 2025 el mes va capitalizado (`2025/Diciembre/`) y hay nombres irregulares, por ejemplo `2025/Septiembre/Tabulado_y_series_historicas_CSV.zip`.
- ✅ Página índice para descubrir el enlace: `https://www.ecuadorencifras.gob.ec/indice-de-precios-al-consumidor-2026/`. Expresión útil: `Inflacion/\d{4}/[^/]+/Tabul[^"]*CSV\.zip`.
- ✅ **Limitación:** esa página enlaza solo hasta agosto 2026. El ZIP de septiembre existe en el servidor pero no está enlazado. La ingesta necesitará un respaldo: probar la URL del patrón para el mes siguiente al último enlazado.
- ✅ La página principal del IPC (`/indice-de-precios-al-consumidor/`) redirige a `/indice-de-precios-al-consumidor-ipc/`, que hoy solo muestra «temporalmente en mantenimiento» y no sirve para descubrir enlaces.
- ❓ No se sabe si en 2027 existirá una página `-2027` ni si se mantendrá el patrón.

### Estructura ✅

El ZIP exterior contiene cuatro ZIP anidados. El relevante es `DECON_01_IPC_ind_var_general_2026_09.zip` (el nombre incluye año y mes), que trae una carpeta homónima con estos CSV:

| Archivo | Contenido | Unidad | Periodo |
|---|---|---|---|
| `1.Índice.csv` | Índice general nacional | Número (base jul-2025 a jun-2026 = 100) | ene-1969 a sep-2026 |
| `2.Var_mens.csv` | Variación mensual | Porcentaje | feb-1969 a sep-2026 |
| `3.Var_anu.csv` | Variación anual | Porcentaje | ene-1970 a sep-2026 |
| `4.Var_acum.csv` | Variación acumulada en el año | Porcentaje | ene-1970 a sep-2026 |

- Codificación UTF-8 con BOM, separador coma, punto decimal, campos entre comillas.
- Filas 1 a 6: títulos. La fila 2 indica la base y la fila 5 la unidad (`(Número)` o `(Porcentaje)`).
- Fila 7, cabecera: `Periodo, Enero, Febrero, …, Diciembre`. Los archivos de variación añaden `Promedio`. Todas las filas terminan con una columna vacía sobrante.
- Disposición ancha: un año por fila y un mes por columna. Hay que despivotar.
- Los meses aún no publicados van vacíos.
- Filas finales que no son datos: `Promedio total`, `Promedio últimos 10 años`, una fila vacía, una nota de empalme (solo en el índice) y `Fuente: Índice de Precios al Consumidor (IPC)`.
- Algunos valores vienen en notación científica (`-8.9334187733680001E-2`).
- Precisión completa, sin redondear.

### Valores de cotejo ✅

Tomados del archivo de septiembre 2026:

| Archivo | Mes | Valor literal |
|---|---|---|
| `1.Índice.csv` | Septiembre 2026 | `101.14126992167012` |
| `1.Índice.csv` | Diciembre 2025 | `99.500472867584421` |
| `2.Var_mens.csv` | Septiembre 2026 | `0.30072595527781998` |
| `2.Var_mens.csv` | Julio 2026 | `-8.9334187733680001E-2` |
| `3.Var_anu.csv` | Septiembre 2026 | `1.33889432707719` |
| `3.Var_anu.csv` | Diciembre 2025 | `1.9149303329576211` |
| `4.Var_acum.csv` | Septiembre 2026 | `1.6490344284788401` |

### Cambio de formato en julio 2026

- ✅ La base vigente es «julio 2025 – junio 2026 = 100». Nota literal del archivo: «Los índices del IPC base 2014 = 100 han sido empalmados para enlazarse a los índices del IPC base julio 2025 - junio 2026 = 100.»
- ☑️ Hasta junio 2026 los archivos tenían otra estructura: otros nombres (`1. ÍNDICE.csv`, `2. VARIACIÓN MENSUAL.csv`…), codificación cp1252, cabecera `MESES,Enero,…` y valores redondeados a 2 decimales.
- Como el archivo nuevo ya incluye toda la historia, la ingesta puede limitarse al formato nuevo. Debe fallar con un mensaje claro si no encuentra la estructura esperada, en lugar de intentar adivinarla.

### Actualización

- ☑️ Mensual. El calendario estadístico 2026 del INEC fija para el IPC: 8-ene, 5-feb, 5-mar, 7-abr, 15-may, 12-jun, 14-jul, 17-ago, 14-sep, 15-oct, 17-nov y 14-dic. No hay día fijo: entre el 5 y el 17 del mes siguiente.
- ✅ Octubre 2026 todavía no está publicado (404); según ese calendario sale el 17-nov-2026.
- Calendario: `https://www.ecuadorencifras.gob.ec/documentos/web-inec/Calendario_Estadistico/Calendario_estadistico_2026/`

### Licencia

- ✅ El pie de la página índice declara: «Esta obra está bajo una Licencia Creative Commons Atribución 4.0 Internacional» (`http://creativecommons.org/licenses/by/4.0/`). Permite reutilizar y redistribuir con atribución al INEC.
- ☑️ Los archivos no llevan texto de licencia propio. No se encontró una página de términos de uso.

## 2. Empleo: ENEMDU del INEC

### Descarga

- ✅ Archivo vigente (mayo 2026), 1 176 686 bytes:
  `https://www.ecuadorencifras.gob.ec/documentos/web-inec/EMPLEO/2026/Mayo_2026/202605_Tabulados_Mercado_Laboral_EXCEL.XLSX`
- ✅ Existe una versión en CSV (`.../Mayo_2026/202605_Tabulados_Mercado_Laboral_CSV.zip`). ☑️ Sus valores están redondeados (tasas a 1 decimal), usa `;`, ISO-8859-1 y coma decimal. Se prefiere el XLSX por precisión.
- ✅ Cada archivo mensual contiene toda la serie histórica. ☑️ Entre abril y mayo 2026 no cambió ningún valor de los periodos comunes.
- ✅ No hay API de indicadores. ☑️ `datosabiertos.gob.ec` solo tiene microdatos de 2020–2021, sin tabulados.

### Estabilidad de la URL

- ✅ Patrón: `EMPLEO/{AAAA}/{Mes}_{AAAA}/{AAAAMM}_Tabulados_Mercado_Laboral_EXCEL.xlsx`, pero no sirve para construir la URL a ciegas:
  - ✅ Mayo 2026 usa la extensión `.XLSX` en mayúsculas y la variante `.xlsx` devuelve 404.
  - ☑️ Octubre 2024 se llama `..._EXCEL_Final.xlsx`; en 2022 la carpeta es `Abril-2022` (con guion).
- ✅ Página índice de URL fija: `https://www.ecuadorencifras.gob.ec/estadisticas-laborales-enemdu/`. Expresión útil: `href="[^"]*Tabulados_Mercado_Laboral[^"]*"`; después se toma el enlace con el `AAAAMM` más alto.
- ✅ La página índice tiene enlaces desactualizados mezclados: hoy apunta al XLSX de mayo, al CSV de abril y a un XLSX residual de febrero. Por eso hay que elegir por `AAAAMM` y no por posición.
- ☑️ Alternativa: la API de WordPress del sitio (`/wp-json/wp/v2/posts?categories=82`) devuelve los posts mensuales con sus enlaces.

### Estructura ✅

Hojas del XLSX: `Índice`, `1. Poblaciones`, `2. Tasas`, `3.1` a `3.5` (caracterización), `4. Sectorización del Empleo` y `5. Glosario`.

La hoja `2. Tasas` está en formato largo:

- Fila 1 vacía; cabecera en dos filas (2 y 3); datos desde la fila 4.
- Columnas A a H: `Encuesta`, `Periodo`, `Indicadores`, `Nacional` (Total), `Área` (Urbana, Rural), `Sexo` (Hombre, Mujer).
- `Periodo` es texto con el mes abreviado en español (`dic-07`, `may-26`), no una fecha.
- `Encuesta` vale `ENEMDU` hasta dic-19 y `ENEMDU*` desde sep-20 (el asterisco marca el cambio metodológico).
- Valores en porcentaje (0 a 100) con precisión completa. No hay intervalos de confianza ni errores estándar.

☑️ Indicadores de `2. Tasas` (14 por periodo; los nombres tienen espacios irregulares que hay que normalizar): `Empleo Bruto (%)`, `Empleo Global (%)`, `Empleo Adecuado/Pleno (%)`, `Subempleo (%)`, `Subempleo por insuficiencia de tiempo de trabajo (%)`, `Subempleo por  insuficiencia de ingresos (%)`, `Empleo no Remunerado (%)`, `Otro Empleo no pleno(%)`, `Empleo no Clasificado (%)`, `Desempleo (%)`, `Desempleo Abierto (%)`, `Desempleo Oculto (%)`, `Participación Global (%)`, `Participación Bruta (%)`.

☑️ La hoja `1. Poblaciones` tiene la misma disposición con 18 indicadores en número de personas.

### Valores de cotejo ✅

Hoja `2. Tasas`, indicador `Desempleo (%)`, columna Nacional-Total:

| Periodo | Valor literal |
|---|---|
| `dic-07` | `4.9983546232570069` |
| `dic-19` | `3.8416174154157696` |
| `sep-20` | `6.1503898174142542` |
| `may-26` | `3.0605788153139284` |

### Cobertura y frecuencias mezcladas ✅

La columna `Periodo` contiene 105 periodos de tres frecuencias distintas:

- **dic-07 a dic-13:** semestral e irregular (falta jun-09).
- **mar-14 a dic-19:** trimestral.
- **sep-20 a may-26:** mensual, sin huecos.

Entre dic-19 y sep-20 no hay ningún dato (pandemia).

☑️ Nota metodológica del INEC asociada a `ENEMDU*`: desde 2020 hasta mayo de 2021 se aplicaron cambios en el tamaño y la distribución de la muestra, y los indicadores de sep-2020 a may-2021 se recalcularon para mantener la comparabilidad.

### Actualización

- ☑️ Mensual, normalmente tres o cuatro semanas después del cierre del mes.
- ✅ **Retraso actual:** el último mes publicado es mayo 2026. El calendario estadístico 2026 avisa que los resultados «previstos para el período desde junio hasta octubre, serán difundidos el 22 de diciembre de 2026».
- ☑️ Las respuestas del XLSX no traen `Last-Modified`; para detectar cambios hay que comparar tamaño o hash.

### Licencia

- ✅ El pie de la página índice declara la misma licencia Creative Commons Atribución 4.0 Internacional (`http://creativecommons.org/licenses/by/4.0/`).

## 3. Tasas de interés: Banco Central del Ecuador

### Descarga

Fuente elegida: los cuadros 1.10.x de la Información Estadística Mensual (IEM).

- ✅ Boletín vigente (n.º 2096, octubre 2026). Base: `https://contenido.bce.fin.ec/documentos/PublicacionesNotas/Catalogo/IEMensual/m2096/`

| Archivo | Contenido | Periodo | Tamaño |
|---|---|---|---|
| `IEM-1101-e.xlsx` | Tasas referenciales vigentes: básica, pasiva, activa, legal y máxima convencional | ene-2015 a nov-2026 | 138 417 bytes |
| `IEM-1102a-e.xlsx` | Tasas activas efectivas referenciales y máximas por segmento de crédito | may-2021 a nov-2026 | 123 667 bytes |
| `IEM-1102-e.xlsx` | Lo mismo con la segmentación anterior | ago-2015 a abr-2021 | 132 183 bytes |

- ✅ No hay API. ☑️ El conjunto de `datosabiertos.gob.ec` no contiene datos, solo enlaces a las páginas del BCE, y está desactualizado (último recurso de diciembre 2025).
- ☑️ Fuente alternativa: páginas HTML mensuales (`.../Estadisticas/SectorMonFin/TasasInteres/TasasVigentesMMAAAA.htm`), que cubren desde ago-2007. Su estructura cambia según la época (orden de las tablas, punto o coma decimal, codificación windows-1252), por lo que son mucho más frágiles de procesar. Sus valores coinciden con el XLSX en los meses comparados.

### Estabilidad de la URL

- ✅ Cambia cada mes: la carpeta `m{N}` usa un número de boletín correlativo (`m2095`, `m2096`). `m2097` todavía devuelve 404.
- ✅ Página índice para descubrir el boletín vigente: `https://contenido.bce.fin.ec/iem-publicaciones/`. Contiene enlaces `Indices/m{N}{MM}{AAAA}.html`; se toma el `N` más alto.
- ☑️ Los índices antiguos usan `.htm` y los recientes `.html`.
- ✅ Las rutas inexistentes devuelven 404 con una página HTML de 247 405 bytes: hay que comprobar el código de estado.

### Estructura ✅

`IEM-1101-e.xlsx`, hoja única `IEM-1101-e`:

- Fila 3: título `1.10.1 TASAS DE INTERÉS REFERENCIALES VIGENTES`. Fila 4: `Porcentaje`.
- Cabecera en las filas 8 y 9: `Básica (1)` (vigencia semanal) y `Pasiva (2)`, `Activa (3)`, `Legal (4)`, `Máxima convencional (5)` (vigencia mensual).
- Datos desde la fila 10. Columna A: año, solo en la primera fila de cada año. Columna B: mes en texto, solo en la primera fila de cada mes. Columna C: semana.
- Las columnas mensuales (E a H) se leen de las filas donde B no está vacía, arrastrando el año hacia abajo.
- ☑️ Notas al pie desde la fila 634; la lectura debe cortar antes.

`IEM-1102a-e.xlsx`, hoja `IEM-1102a-e`:

- Cabecera en la fila 9, datos desde la fila 10. Columna A: año. Columna B: mes.
- Columnas C a AB en pares referencial / máxima para 13 segmentos: Productivo Corporativo, Productivo Empresarial, Productivo PYMES, Consumo, Educativo, Educativo Social, Microcrédito Acumulación Ampliada, Microcrédito Acumulación Simple, Microcrédito Minorista, Inmobiliario, Vivienda de Interés Público, Vivienda de Interés Social e Inversión Pública.
- Los nombres llevan espacios sobrantes y marcas de nota (`Máxima Consumo (1)(2)`); hay que normalizarlos.

En ambos archivos los valores son números de coma flotante sin redondear (`8.7799999999999994`); conviene redondear a 2 decimales. Unidad: porcentaje anual.

### Valores de cotejo ✅

`IEM-1101-e.xlsx`:

| Mes | Pasiva | Activa | Legal | Máxima convencional |
|---|---|---|---|---|
| Enero 2015 | 5.22 | 7.84 | 7.84 | 9.33 |
| Mayo 2021 | 5.54 | 9.33 | 9.33 | 9.33 |
| Octubre 2026 | 4.93 | 6.96 | 6.96 | 7.89 |
| Noviembre 2026 | 4.83 | 6.88 | 6.88 | 7.74 |

`IEM-1102a-e.xlsx`, noviembre 2026: Productivo Corporativo 6.88 (máxima 7.74), Consumo 15.69 (máxima 16.77), Inmobiliario 8.34 (máxima 9.1).

### Rupturas de la serie

- ☑️ La segmentación del crédito cambió en agosto 2015 y en mayo 2021; por eso el BCE parte la serie por segmento en dos archivos con columnas distintas. Las series de segmento no son comparables entre ambos periodos sin una decisión explícita.
- ✅ Las tasas activa y pasiva referenciales no sufren esa ruptura y forman una serie continua desde enero 2015.
- ✅ En los meses revisados la tasa legal es igual a la activa referencial, y esta coincide con la de Productivo Corporativo.

### Actualización

- ☑️ Mensual. Por las cabeceras `Last-Modified`, los XLSX de la IEM se publican hacia el día 12 (12-oct y 12-nov de 2026). Son solo dos observaciones, no un calendario oficial.
- ✅ El boletín etiquetado «octubre 2026» ya incluye las tasas vigentes de noviembre 2026.

### Licencia: sin licencia explícita, datos no versionados

- ☑️ **No se encontró licencia ni términos de uso en el sitio del BCE.** Se buscó en la portada, la página de transparencia, el mapa del sitio, el índice de la IEM y las páginas de tasas, sin resultados. Las rutas `/terminos-de-uso`, `/terminos-y-condiciones` y `/politica-de-privacidad` devuelven 404. ❓ No se revisaron los PDF del sitio.
- ☑️ En `datosabiertos.gob.ec`, los conjuntos del BCE `tasas-de-interes-referenciales` e `informacion-estadistica-mensual` figuran con licencia `cc-nc` («Creative Commons Non-Commercial (Any)»). Esa licencia cubre lo publicado en el portal, que para las tasas son solo enlaces.
- **Decisión (2026-11-13): los datos del BCE no se versionan.** Ni los archivos originales ni los CSV procesados del BCE se suben al repositorio; el script de ingesta los descarga y genera localmente, y deben quedar excluidos con `.gitignore`. La decisión se puede revisar si el BCE publica una licencia.

## Acceso automatizado

- ✅ Las tres fuentes respondieron 200 a `curl` sin autenticación, captcha ni cookies.
- ☑️ `robots.txt` del INEC: solo `Disallow: /wp-admin/`. El de `contenido.bce.fin.ec` solo restringe rutas de administración.
- ☑️ Los directorios del INEC no son navegables (403 si la carpeta existe, 404 si no).

## Pendientes y decisiones abiertas

1. **Datos del BCE fuera del repositorio.** Decidido: no se versionan. Queda por resolver cómo obtiene esos datos la app desplegada (Fase 2 y Fase 4), ya que solo lee `data/procesados/`, y cómo trata el workflow mensual una fuente cuyos datos no puede subir.
2. **Series concretas de la versión 1.** Decidido: inflación mensual y anual; desempleo, empleo adecuado/pleno y subempleo a nivel nacional; tasas activa y pasiva referenciales.
3. **Frecuencia del empleo.** Decidido: la versión 1 usa solo el tramo mensual (desde sep-2020).
4. **Retraso del empleo.** No habrá datos posteriores a mayo 2026 hasta el 22-dic-2026.
5. **Descubrimiento de enlaces.** Las tres ingestas dependen de raspar una página índice. La del IPC va un mes por detrás, así que la ingesta prueba además la URL del mes siguiente (también en el cambio de año).
