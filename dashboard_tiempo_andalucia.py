import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry
import streamlit as st
import time
import plotly.express as px

# Configuración de la página
st.set_page_config(
    page_title="Dashboard Tiempo Andalucía",
    page_icon="⛅",
    layout="wide", # Permite usar todo el ancho de la página para gráficos y tablas
)

# Intervalo de actualización en segundos (15 minutos)
INTERVALO_SEGUNDOS = 120

# Coordenadas de las capitales de provincia de Andalucía
CIUDADES = {
    "Almería":  (36.84, -2.46),
    "Cádiz":    (36.52, -6.28),
    "Córdoba":  (37.88, -4.77),
    "Granada":  (37.18, -3.60),
    "Huelva":   (37.26, -6.94),
    "Jaén":     (37.77, -3.79),
    "Málaga":   (36.72, -4.42),
    "Sevilla":  (37.39, -5.99),
}

# Variables a mostrar en KPIs y gráficas
VARIABLES = [
    "Temperatura (°C)",
    "Humedad (%)",
    "Lluvia (mm)",
    "Nubosidad (%)",
    "Viento (km/h)",
    "Radiación solar (W/m²)",
]

# Unidades para cada variable (usadas en KPIs y etiquetas de gráficos)
UNIDADES = {
    "Temperatura (°C)":      "°C",
    "Humedad (%)":           "%",
    "Lluvia (mm)":           "mm",
    "Nubosidad (%)":         "%",
    "Viento (km/h)":         "km/h",
    "Radiación solar (W/m²)": "W/m²",
}


# Función para obtener datos meteorológicos de Open-Meteo con caching y reintentos
def obtener_datos_meteorologicos():
    try:
        # Caching con expire_after para evitar llamadas excesivas a la API
        cache_session = requests_cache.CachedSession('.cache', expire_after=INTERVALO_SEGUNDOS)

        # Reintentos para manejar posibles fallos de conexión o respuestas erróneas
        retry_session = retry(cache_session, retries=5, backoff_factor=0.2)

        # Cliente de Open-Meteo usando la sesión con caching y reintentos
        openmeteo = openmeteo_requests.Client(session=retry_session)

        url = "https://api.open-meteo.com/v1/forecast"
        resultados = []

        # Para cada ciudad, obtenemos los datos actuales de las variables especificadas
        for ciudad, (lat, lon) in CIUDADES.items():
            params = {
                "latitude": lat,
                "longitude": lon,
                "current": [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "precipitation",
                    "cloud_cover",
                    "wind_speed_10m",
                    "shortwave_radiation",
                ],
            }
            response = openmeteo.weather_api(url, params=params)[0]
            current = response.Current()
            resultados.append({
                "Ciudad":                  ciudad,
                "Temperatura (°C)":        current.Variables(0).Value(),
                "Humedad (%)":             current.Variables(1).Value(),
                "Lluvia (mm)":             current.Variables(2).Value(),
                "Nubosidad (%)":           current.Variables(3).Value(),
                "Viento (km/h)":           current.Variables(4).Value(),
                "Radiación solar (W/m²)":  current.Variables(5).Value(),
            })
        return resultados
    except Exception as e:
        print(f"Error al obtener datos meteorológicos: {e}")
        return None


# ── Session state ─────────────────────────────────────────────────────────────
if "historial" not in st.session_state:
    st.session_state["historial"] = []
if "ultima_actualizacion" not in st.session_state:
    st.session_state["ultima_actualizacion"] = 0  # epoch; 0 fuerza la primera carga
if "inicio_sesion" not in st.session_state:
    st.session_state["inicio_sesion"] = pd.Timestamp.now().strftime("%H:%M:%S")

ahora = time.time()

# Solo pedimos datos nuevos si han pasado los 15 minutos (o es la primera ejecución).
# Las interacciones del sidebar rerenderan el script pero NO deben pedir datos nuevos.
if ahora - st.session_state["ultima_actualizacion"] >= INTERVALO_SEGUNDOS:
    datos_nuevos = obtener_datos_meteorologicos()
    # Si obtenemos datos nuevos, los añadimos al historial junto con la hora de actualización.
    if datos_nuevos is not None:
        st.session_state["historial"].append({
            "tiempo": pd.Timestamp.now().strftime("%H:%M:%S"),
            "datos":  datos_nuevos,
        })
        st.session_state["ultima_actualizacion"] = ahora

# Si el historial está vacío (fallo en la primera carga), mostramos error y reintentamos
if not st.session_state["historial"]:
    st.error("No se pudo conectar con la API de Open-Meteo. Reintentando...")
    time.sleep(30)
    st.rerun()

# Datos actuales y anteriores (para calcular deltas en KPIs)
datos_tiempo   = st.session_state["historial"][-1]["datos"]
datos_anteriores = st.session_state["historial"][-2]["datos"] if len(st.session_state["historial"]) >= 2 else None


# ── Sidebar ───────────────────────────────────────────────────────────────────
# En la barra lateral, el usuario puede seleccionar la provincia que quiere analizar (o todas) y la variable que quiere comparar en el gráfico de barras.
with st.sidebar:
    st.title("⚙️ Configuración")
    st.divider()

    # Radio buttons: afectan KPIs y gráficos simultáneamente
    ciudad_sel = st.radio(
        "Provincia",
        ["Todas las provincias"] + list(CIUDADES.keys()),
    )

    st.divider()

    # Selector de variable para el gráfico de barras comparativo
    variable_sel = st.radio(
        "Variable en gráfico de barras",
        VARIABLES,
    )

    st.divider()

    st.info(f"Actualización cada **{INTERVALO_SEGUNDOS // 60} min**")
    st.divider()
    st.caption(f"Ejecutado desde: {st.session_state['inicio_sesion']}")
    st.caption(f"Última actualización: {st.session_state['historial'][-1]['tiempo']}")


# ── Helpers ───────────────────────────────────────────────────────────────────
def media(datos, variable):
    return sum(d[variable] for d in datos) / len(datos)

def valor_ciudad(datos, ciudad, variable):
    return next(d[variable] for d in datos if d["Ciudad"] == ciudad)

def valor_actual(datos, ciudad, variable):
    return media(datos, variable) if ciudad == "Todas las provincias" else valor_ciudad(datos, ciudad, variable)

def valor_anterior(datos_hist, ciudad, variable):
    if datos_hist is None:
        return None
    return media(datos_hist, variable) if ciudad == "Todas las provincias" else valor_ciudad(datos_hist, ciudad, variable)


# ── Cabecera ──────────────────────────────────────────────────────────────────
st.title(f"⛅ Dashboard Tiempo Andalucía — {ciudad_sel}")
st.divider()

# ── KPIs ──────────────────────────────────────────────────────────────────────
cols = st.columns(6)
for col, variable in zip(cols, VARIABLES):
    unidad = UNIDADES[variable]
    val     = valor_actual(datos_tiempo, ciudad_sel, variable)
    val_ant = valor_anterior(datos_anteriores, ciudad_sel, variable)
    delta   = f"{val - val_ant:+.1f} {unidad}" if val_ant is not None else None
    col.metric(variable, f"{val:.1f} {unidad}", delta=delta)

st.divider()


# ── Gráfico de barras: comparativa actual entre provincias ───────────────────
st.subheader(f"Comparativa actual — {variable_sel}")

df_barras = pd.DataFrame({
    "Ciudad":     [d["Ciudad"]     for d in datos_tiempo],
    variable_sel: [d[variable_sel] for d in datos_tiempo],
})

if ciudad_sel == "Todas las provincias":
    fig_barras = px.bar(
        df_barras,
        x="Ciudad", y=variable_sel,
        title=f"{variable_sel} actual por provincia",
        template="plotly_dark",
        color="Ciudad",
        color_discrete_sequence=px.colors.qualitative.Plotly,
        labels={"Ciudad": "Provincia", variable_sel: f"{variable_sel} ({UNIDADES[variable_sel]})"},
    )
else:
    df_barras["Selección"] = df_barras["Ciudad"].apply(
        lambda c: "Seleccionada" if c == ciudad_sel else "Resto"
    )
    fig_barras = px.bar(
        df_barras,
        x="Ciudad", y=variable_sel,
        title=f"{variable_sel} actual por provincia",
        template="plotly_dark",
        color="Selección",
        color_discrete_map={"Seleccionada": "#f97316", "Resto": "#4f6bac"},
        labels={"Ciudad": "Provincia", variable_sel: f"{variable_sel} ({UNIDADES[variable_sel]})"},
    )

fig_barras.update_layout(
    showlegend=(ciudad_sel == "Todas las provincias"),
    xaxis_title="Provincia",
    yaxis_title=f"{variable_sel} ({UNIDADES[variable_sel]})",
)
st.plotly_chart(fig_barras, use_container_width=True)

st.divider()

# ── Evolución histórica: una gráfica por cada variable ────────────────────────
st.subheader(f"Evolución histórica — {ciudad_sel}")

# DataFrame con todas las variables para cada instante del historial
df_hist = pd.DataFrame([
    {"tiempo": p["tiempo"], **{v: valor_actual(p["datos"], ciudad_sel, v) for v in VARIABLES}}
    for p in st.session_state["historial"]
    if p["datos"] is not None
])

# Grid 3 columnas × 2 filas → 6 gráficas, una por variable
for i in range(0, len(VARIABLES), 3):
    cols_graf = st.columns(3)
    for col, variable in zip(cols_graf, VARIABLES[i:i+3]):
        fig = px.line(
            df_hist,
            x="tiempo",
            y=variable,
            title=variable,
            template="plotly_dark",
            markers=True,
            labels={"tiempo": "Hora", variable: UNIDADES[variable]},
        )
        fig.update_traces(line_color="#f97316", marker_color="#f97316")
        fig.update_layout(showlegend=False)
        col.plotly_chart(fig, use_container_width=True)

# ── Tabla resumen ─────────────────────────────────────────────────────────────
with st.expander("Ver tabla completa de datos"):
    df_tabla = pd.DataFrame(datos_tiempo).set_index("Ciudad")
    st.dataframe(
        df_tabla.style.format("{:.1f}")
            .highlight_max(axis=0, color="#1a472a")
            .highlight_min(axis=0, color="#7f1d1d"),
        use_container_width=True,
    )

# Esperamos solo el tiempo restante hasta la próxima actualización real
tiempo_restante = max(1, INTERVALO_SEGUNDOS - (time.time() - st.session_state["ultima_actualizacion"]))
time.sleep(tiempo_restante)
st.rerun()