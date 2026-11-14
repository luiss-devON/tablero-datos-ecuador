# Automatización y despliegue

## Actualización mensual de los datos

El workflow [`actualizar-datos.yml`](../.github/workflows/actualizar-datos.yml) se ejecuta el
día 28 de cada mes a las 12:00 UTC (07:00 en Ecuador) y también se puede lanzar a mano.

Qué hace:

1. Instala las dependencias de `requirements.txt`.
2. Ejecuta `python scripts/actualizar_datos.py --fuente inflacion --fuente empleo`.
3. Si cambió algún archivo de `data/procesados/`, hace un commit y lo sube. Si no cambió
   nada, termina sin hacer commit.
4. Si alguna fuente falló, el workflow termina en error (después de guardar lo que sí se
   actualizó). GitHub lo muestra como fallido en la pestaña **Actions** y avisa según la
   configuración de notificaciones de la cuenta.

Solo actualiza las fuentes del INEC. Las tasas de interés del BCE no se versionan porque el BCE
no publica licencia de uso (ver [fuentes.md](fuentes.md)).

### Requisitos en GitHub

- El workflow debe estar en la rama por defecto (`main`): GitHub solo ejecuta ahí los
  workflows programados.
- El workflow pide el permiso `contents: write` para poder subir el commit. Si el repositorio
  o la cuenta lo restringen, actívalo en **Settings → Actions → General → Workflow
  permissions → Read and write permissions**.
- Si `main` tiene reglas de protección que impiden subir commits directamente, el paso de
  `git push` fallará.

### Ejecutarlo a mano

En GitHub: **Actions → Actualizar datos → Run workflow**.

### Limitaciones conocidas

- **Commit automático sin estrenar.** El workflow ya se ejecutó en GitHub Actions (14 de
  noviembre de 2026): descargó y procesó las dos fuentes del INEC y, como no había datos
  nuevos, no hizo commit. El caso contrario (hay datos nuevos y el workflow sube el commit)
  solo se ha probado en una simulación local.
- **Workflows programados inactivos.** En repositorios públicos, GitHub desactiva los
  workflows programados tras 60 días sin actividad en el repositorio. Si ocurre, se reactivan
  desde la pestaña **Actions**.
- **Calendario del INEC.** Si el INEC retrasa una publicación (como la ENEMDU de junio a
  octubre de 2026, anunciada para el 22 de diciembre de 2026), el workflow simplemente no
  encuentra datos nuevos y no hace commit.
- **Enero.** El descubrimiento del archivo del IPC en el cambio de año se basa en el patrón de
  2026; si el INEC cambia la estructura de carpetas en un año nuevo, habrá que ajustarlo.

## Despliegue en Streamlit Community Cloud

Pasos para publicar el tablero. Requieren una cuenta de GitHub con el repositorio ya subido.

### Antes de empezar

- El repositorio `luiss-devON/tablero-datos-ecuador` debe existir en GitHub y tener en `main`
  el código y los datos de `data/procesados/`.
- `requirements.txt` debe estar en la raíz. Streamlit Community Cloud instala las dependencias
  desde ese archivo; no usa las de `pyproject.toml` (solo lo interpreta para proyectos de
  Poetry).

### Pasos

1. Entra en <https://share.streamlit.io> e inicia sesión con tu cuenta de GitHub.
2. Pulsa **Create app** y, cuando pregunte si ya tienes una app, elige **Yup, I have an app**.
3. Completa el formulario:
   - **Repository:** `luiss-devON/tablero-datos-ecuador`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL** (opcional): el subdominio que prefieras, por ejemplo
     `tablero-datos-ecuador`.
4. Abre **Advanced settings** y elige la versión de Python **3.12** (la misma que usa el
   workflow). La app no necesita secretos.
5. Pulsa **Deploy** y espera a que termine la instalación. Los registros aparecen a la derecha.

### Después de desplegar

- Cada commit en `main` (incluidos los de la actualización mensual) se refleja en la app sin
  volver a desplegar. La app guarda los datos en caché durante una hora.
- Agrega la URL pública al `README.md` del repositorio.

### Lo que no tendrá la app desplegada

El tablero desplegado **no mostrará las tasas de interés del BCE**, porque su CSV no está en el
repositorio. La app lo indica con una nota en la sección de fuentes y funciona con los demás
indicadores. En local sí aparecen tras ejecutar `python scripts/actualizar_datos.py`.

### Problemas frecuentes

- **`ModuleNotFoundError`:** falta una dependencia en `requirements.txt`.
- **La app muestra «No hay datos procesados»:** `data/procesados/` no llegó a `main`.
