# Archivos de muestra para las pruebas

Las pruebas no usan la red: leen estos archivos.

| Archivo | Origen | Contenido |
|---|---|---|
| `inflacion_muestra.zip` | Recorte del archivo real del IPC de septiembre de 2026 (INEC, CC BY 4.0) | Misma estructura de ZIP anidados; del ZIP nacional conserva los cuatro CSV de series, limitados a los años 2024 a 2026, y los otros tres ZIP interiores van vacíos |
| `empleo_muestra.xlsx` | Recorte del tabulado real de mayo de 2026 (INEC, CC BY 4.0) | Hoja `2. Tasas` con las filas de cabecera y los periodos `dic-19`, `mar-26`, `abr-26` y `may-26`, más una hoja `Índice` vacía |
| `tasas_muestra_sintetica.xlsx` | **Sintético** | Reproduce la estructura del cuadro 1.10.1 de la IEM del BCE con valores inventados |

El archivo de tasas es sintético porque el BCE no publica licencia de uso y sus datos no se
versionan (ver `docs/fuentes.md`). Sus valores no corresponden a ninguna tasa real.

Al regenerar `empleo_muestra.xlsx`, openpyxl guarda los números con 16 cifras significativas,
así que algunos valores difieren del original en la última cifra; por eso sus pruebas comparan
con una tolerancia relativa de 1e-15. La ingesta real no pasa por esa reescritura.
