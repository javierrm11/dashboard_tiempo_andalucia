# Dashboard del Tiempo en Andalucía

Dashboard interactivo en tiempo real que monitoriza las condiciones meteorológicas actuales de las 8 capitales de provincia de Andalucía. Construido con **Streamlit** y datos de la API abierta **Open-Meteo**.

---

## Características

- **Actualización automática** cada 60 segundos sin intervención del usuario.
- **Datos en tiempo real** de las 8 capitales andaluzas: Almería, Cádiz, Córdoba, Granada, Huelva, Jaén, Málaga y Sevilla.
- **Tarjetas KPI** con los valores actuales de temperatura, humedad y precipitación.
- **Gráfico de líneas** con la evolución de la temperatura a lo largo de la sesión.
- **Gráfico de barras** comparando la temperatura actual entre todas las capitales.
- **Historial de sesión** acumulado con `st.session_state` para conservar el histórico entre reruns.
- **Caché y reintentos** automáticos para garantizar la resiliencia frente a fallos de red.

---

## Variables meteorológicas recogidas

| Variable | Unidad |
|---|---|
| Temperatura | °C |
| Humedad relativa | % |
| Precipitación | mm |
| Cobertura nubosa | % |
| Velocidad del viento | km/h |
| Radiación de onda corta | W/m² |

---

## Tecnologías

| Librería | Uso |
|---|---|
| `streamlit` | Framework web del dashboard |
| `pandas` | Manipulación y almacenamiento de datos |
| `plotly` | Gráficos interactivos |
| `requests` | Peticiones HTTP a la API |
| `openmeteo-requests` | Cliente oficial de Open-Meteo |
| `requests-cache` | Caché de peticiones (TTL 300 s) |
| `retry-requests` | Reintentos automáticos con backoff (5 intentos) |
| `pytz` | Gestión de zonas horarias |

---

## Fuente de datos

[Open-Meteo](https://open-meteo.com/) — API meteorológica abierta, gratuita y sin necesidad de clave de API.

Endpoint utilizado: `https://api.open-meteo.com/v1/forecast`

---

## Instalación y ejecución

### Requisitos previos

- Python 3.9 o superior.

### Pasos

```bash
# 1. Clonar o descargar el proyecto
cd ProyectoFinal

# 2. Crear y activar un entorno virtual (recomendado)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux

# 3. Instalar dependencias
pip install -r requirement.txt

# 4. Lanzar la aplicación
streamlit run dashboard_tiempo_andalucia.py
```

El navegador se abrirá automáticamente en `http://localhost:8501`.

---

## Estructura del proyecto

```
ProyectoFinal/
├── dashboard_tiempo_andalucia.py   # Código principal de la aplicación
├── requirement.txt                  # Dependencias del proyecto
├── Readme.md                        # Este fichero
└── .cache.sqlite                    # Caché local de peticiones (generado automáticamente)
```

---

## Funcionamiento interno

1. Al arrancar, Streamlit inicializa el historial de datos en `st.session_state`.
2. Cada 60 segundos se lanza una petición a Open-Meteo por cada capital con caché activa.
3. Los datos se añaden al historial acumulado de la sesión.
4. La interfaz se actualiza mostrando KPIs, gráfico de evolución temporal y comparativa entre ciudades.

---

## Posibles mejoras

### Interfaz y usabilidad

- **Selector de ciudad para KPIs y gráfico de líneas** — Actualmente las tarjetas KPI y el gráfico de evolución temporal están fijados a Almería (`datos_tiempo[0]`). Un `st.selectbox` permitiría explorar cualquier capital sin tocar el código.
- **Selector de variable meteorológica** — El gráfico de líneas solo muestra temperatura. Añadir un selector para cambiar entre temperatura, humedad, viento, etc. con una sola línea de código haría el dashboard mucho más útil.
- **Intervalo de refresco configurable** — `INTERVALO_SEGUNDOS` está hardcodeado a 60. Un slider en la barra lateral (`st.sidebar.slider`) permitiría al usuario ajustarlo sin modificar el código.
- **Mapa coroplético** — Un mapa de Andalucía con los puntos coloreados según la temperatura actual (con `plotly.express.scatter_mapbox` o `folium`) daría una visión geográfica inmediata.

### Datos y análisis

- **Previsión horaria o diaria** — Open-Meteo ofrece pronóstico a 7 días sin coste adicional. Añadir una pestaña (`st.tabs`) con la previsión completaría el dashboard.
- **Alertas automáticas** — Mostrar un `st.warning` o `st.error` cuando alguna ciudad supere umbrales definidos (p. ej. temperatura > 40 °C, lluvia > 10 mm, viento > 60 km/h).
- **Histórico entre todas las ciudades** — El gráfico de líneas actual solo representa la primera ciudad. Plotar una línea por cada capital permitiría comparar su evolución durante la sesión.

### Persistencia y exportación

- **Persistencia entre sesiones** — El historial se pierde al recargar la página porque vive en `st.session_state`. Guardarlo en un fichero CSV o en la base de datos SQLite ya presente (`.cache.sqlite`) lo haría permanente.
- **Botón de descarga** — `st.download_button` para exportar el historial de la sesión como CSV con un solo clic.

### Calidad del código

- **Corregir bug de historial en error** — Si `obtener_datos_meteorologicos()` devuelve `None`, el punto `{"tiempo": ..., "datos": None}` se añade igualmente al historial (línea 100) antes de la comprobación de error (línea 102). Hay que comprobar `datos_tiempo` antes de añadirlo.
- **Mover coordenadas a un fichero de configuración** — El diccionario `ciudades` podría vivir en un `ciudades.json` separado para facilitar añadir nuevas localidades sin tocar la lógica principal.
