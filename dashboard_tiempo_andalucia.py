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
    layout="wide",
)

# Estilos CSS personalizados para el diseño del dashboard
st.markdown("""
<style>
    .block-container { padding-top: 0 !important; margin-top: 0 !important; }
    header[data-testid="stHeader"] { display: none; }

    /* Propaga overflow:visible por toda la cadena de contenedores de Streamlit */
    .block-container,
    [data-testid="stVerticalBlock"],
    [data-testid="stHorizontalBlock"],
    [data-testid="column"],
    [data-testid="stTabs"],
    .element-container {
        overflow: visible !important;
    }

    /* col1:col2 = 2:5  →  col1 = 40 % de col2
       Los paneles salen de col2 hacia la izquierda y ocupan todo el ancho */
    [data-testid="stTabsTabPanel"],
    [role="tabpanel"] {
        margin-left: -40% !important;
        width: 140% !important;
        overflow: visible !important;
        padding-top: 2.5rem !important;    /* espacio antes de los KPIs */
    }

    /* 1: tabs se distribuyen en todo el ancho disponible de col2 */
    [data-testid="stTabsBar"],
    [data-testid="stTabsBar"] > div,
    [role="tablist"],
    [role="tablist"] > div {
        display: flex !important;
        justify-content: space-between !important;
        overflow: visible !important;
    }
    [data-testid="stTabsBar"] button[role="tab"],
    [role="tablist"] button {
        flex: 1 1 0% !important;
        min-width: 0 !important;
        text-align: center !important;
        justify-content: center !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
    }

    /* 3: sin espacio entre el selectbox de variable y el mapa */
    .element-container:has([data-testid="stSelectbox"]) {
        margin-bottom: -0.75rem !important;
    }

    /* 4: tarjetas KPI con fondo, borde y sombra */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #0d2137 0%, #112840 100%);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 10px;
        padding: 1rem 1.25rem !important;
        box-shadow: 0 2px 14px rgba(0, 0, 0, 0.45);
    }
    [data-testid="stMetricLabel"] > div {
        font-size: 0.75rem !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        opacity: 0.7;
    }
    [data-testid="stMetricValue"] > div {
        font-size: 1.55rem !important;
        font-weight: 700;
        color: #38bdf8 !important;
    }
</style>
""", unsafe_allow_html=True)

# Intervalo de actualización en segundos
INTERVALO_SEGUNDOS = 900  # 15 minutos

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

UNIDADES = {
    "Temperatura (°C)":       "°C",
    "Humedad (%)":            "%",
    "Lluvia (mm)":            "mm",
    "Nubosidad (%)":          "%",
    "Viento (km/h)":          "km/h",
    "Radiación solar (W/m²)": "W/m²",
}

# Función para obtener datos meteorológicos de la API de Open-Meteo con caching y reintentos
def obtener_datos_meteorologicos():
    try:
        cache_session = requests_cache.CachedSession('.cache', expire_after=INTERVALO_SEGUNDOS) # Cache en disco con expiración igual al intervalo de actualización
        retry_session = retry(cache_session, retries=5, backoff_factor=0.2) # Reintentos con backoff exponencial
        openmeteo = openmeteo_requests.Client(session=retry_session) # Cliente de Open-Meteo usando la sesión con caching y reintentos

        url = "https://api.open-meteo.com/v1/forecast"
        resultados = []

        # Recorremos cada ciudad, hacemos la petición a la API y extraemos las variables actuales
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


# Session state

# Si no hay historial en el estado de sesión, lo inicializamos como una lista vacía
if "historial" not in st.session_state:
    st.session_state["historial"] = []

# Si no hay timestamp de última actualización, lo inicializamos a 0 para forzar la primera carga de datos
if "ultima_actualizacion" not in st.session_state:
    st.session_state["ultima_actualizacion"] = 0

# Si no hay timestamp de inicio de sesión, lo inicializamos con la hora actual formateada como HH:MM:SS
if "inicio_sesion" not in st.session_state:
    st.session_state["inicio_sesion"] = pd.Timestamp.now().strftime("%H:%M:%S")

ahora = time.time()

# Si ha pasado el intervalo de actualización desde la última carga de datos, obtenemos nuevos datos meteorológicos
if ahora - st.session_state["ultima_actualizacion"] >= INTERVALO_SEGUNDOS:
    datos_nuevos = obtener_datos_meteorologicos()
    if datos_nuevos is not None:
        st.session_state["historial"].append({
            "tiempo": pd.Timestamp.now().strftime("%H:%M:%S"),
            "datos":  datos_nuevos,
        })
        st.session_state["ultima_actualizacion"] = ahora

# Si el historial sigue vacío después de intentar cargar datos, mostramos un error y reintentamos después de 30 segundos
if not st.session_state["historial"]:
    st.error("No se pudo conectar con la API de Open-Meteo. Reintentando...")
    time.sleep(30)
    st.rerun()

# Extraemos los datos actuales y anteriores del historial para usarlos en los KPIs y gráficos
datos_tiempo     = st.session_state["historial"][-1]["datos"]
datos_anteriores = st.session_state["historial"][-2]["datos"] if len(st.session_state["historial"]) >= 2 else None


# Helpers

# Función para calcular la media de una variable en un conjunto de datos (usada para "Todas las provincias")
def media(datos, variable):
    return sum(d[variable] for d in datos) / len(datos)

# Función para obtener el valor de una variable para una ciudad específica en un conjunto de datos
def valor_ciudad(datos, ciudad, variable):
    return next(d[variable] for d in datos if d["Ciudad"] == ciudad)

# Funciones para obtener el valor actual y anterior de una variable para una ciudad, usando media si es "Todas las provincias"
def valor_actual(datos, ciudad, variable):
    return media(datos, variable) if ciudad == "Todas las provincias" else valor_ciudad(datos, ciudad, variable)

# Función para obtener el valor anterior de una variable para una ciudad, manejando el caso de datos anteriores no disponibles
def valor_anterior(datos_hist, ciudad, variable):
    if datos_hist is None:
        return None
    return media(datos_hist, variable) if ciudad == "Todas las provincias" else valor_ciudad(datos_hist, ciudad, variable)


# Variables para mostrar en el pie de página del dashboard
_inicio    = st.session_state["inicio_sesion"]
_ultima    = st.session_state["historial"][-1]["tiempo"]
_total     = len(st.session_state["historial"])
_intervalo = INTERVALO_SEGUNDOS // 60

opciones = ["Todas las provincias"] + list(CIUDADES.keys())

# Diseño del dashboard con Streamlit: una columna para el título y otra para las tabs, que se expanden a ancho completo gracias al CSS personalizado
col_titulo, col_tabs = st.columns([2, 5])

# Título del dashboard con estilo personalizado (tamaño, color, etc.) usando HTML y CSS en Markdown
with col_titulo:
    st.markdown(
        "<h2 style='margin:0;padding-top:6px;white-space:nowrap;font-size:2rem'>"
        "Dashboard Tiempo Andalucía</h2>",
        unsafe_allow_html=True,
    )

# Tabs para seleccionar la ciudad/provincia a mostrar, con las opciones definidas en la variable `opciones`
with col_tabs:
    tabs = st.tabs(opciones)


# Contenido de cada tab (los paneles se expanden a ancho completo via CSS)
for tab, ciudad_sel in zip(tabs, opciones):
    with tab:
        # KPIs

        # Para cada variable definida en VARIABLES, mostramos un KPI con el valor actual, la unidad y el delta respecto al valor anterior (si está disponible)
        kpi_cols = st.columns(6)
        for col, variable in zip(kpi_cols, VARIABLES):
            unidad  = UNIDADES[variable]
            val     = valor_actual(datos_tiempo, ciudad_sel, variable)
            val_ant = valor_anterior(datos_anteriores, ciudad_sel, variable)
            delta   = f"{val - val_ant:+.1f} {unidad}" if val_ant is not None else None
            col.metric(variable, f"{val:.1f} {unidad}", delta=delta)


        # Mapa de distribución geográfica
        variable_sel = st.selectbox("Variable", VARIABLES, key=f"var_{ciudad_sel}", label_visibility="collapsed") # Selectbox para elegir la variable a mostrar en el mapa, con las opciones definidas en VARIABLES. El key se personaliza por ciudad para mantener el estado independiente en cada tab. El label se oculta para ahorrar espacio, ya que el contexto ya indica que es para elegir la variable del mapa.

        # Si se selecciona "Todas las provincias", el mapa se centra en Andalucía con un zoom más amplio. Si se selecciona una ciudad específica, el mapa se centra en esa ciudad con un zoom más cercano.
        if ciudad_sel == "Todas las provincias":
            zoom_mapa   = 7
            centro_mapa = {"lat": 37.2, "lon": -4.5}
        else:
            lat_c, lon_c = CIUDADES[ciudad_sel]
            zoom_mapa    = 10
            centro_mapa  = {"lat": lat_c, "lon": lon_c}

        # Creamos un DataFrame para el mapa con las coordenadas de cada ciudad y el valor de la variable seleccionada, redondeado a 1 decimal. También calculamos un tamaño para cada punto en el mapa basado en el valor de la variable, con un offset para evitar tamaños negativos. Si se ha seleccionado una ciudad específica, su punto se hace mucho más grande para destacarlo.
        df_mapa = pd.DataFrame([
            {
                "Ciudad":     d["Ciudad"],
                "lat":        CIUDADES[d["Ciudad"]][0],
                "lon":        CIUDADES[d["Ciudad"]][1],
                variable_sel: round(d[variable_sel], 1),
            }
            for d in datos_tiempo
        ])

        offset = max(0, -df_mapa[variable_sel].min()) + 1 # Offset para evitar tamaños negativos, con un mínimo de 1
        df_mapa["_size"] = df_mapa[variable_sel] + offset # Tamaño base para el mapa, proporcional al valor de la variable más un offset

        # Si se ha seleccionado una ciudad específica, su punto en el mapa se hace mucho más grande para destacarlo visualmente. El tamaño se multiplica por 3 para que sea claramente visible.
        if ciudad_sel != "Todas las provincias":
            df_mapa["_size"] = df_mapa["_size"].where(
                df_mapa["Ciudad"] != ciudad_sel,
                df_mapa["_size"].max() * 3,
            )

        # Creamos el mapa de puntos con Plotly Express, usando las coordenadas lat/lon, el color basado en la variable seleccionada, el tamaño basado en la variable (con el offset), y configurando el estilo del mapa. El hover muestra el nombre de la ciudad y el valor de la variable, pero oculta las coordenadas y el tamaño para no saturar la información.
        fig_mapa = px.scatter_mapbox(
            df_mapa,
            lat="lat", lon="lon",
            color=variable_sel,
            size="_size",
            size_max=35,
            hover_name="Ciudad",
            hover_data={variable_sel: True, "lat": False, "lon": False, "_size": False},
            color_continuous_scale="plasma",
            zoom=zoom_mapa,
            center=centro_mapa,
            mapbox_style="open-street-map",
            labels={"lat": False, "lon": False},
        )
        # Ajustamos el diseño del mapa para que tenga un tema oscuro, una altura fija y márgenes reducidos para aprovechar al máximo el espacio disponible. El key se personaliza por ciudad para mantener el estado independiente en cada tab.
        fig_mapa.update_layout(template="plotly_dark", height=690, margin=dict(t=10, b=0, l=0, r=0))
        # Mostramos el mapa en el dashboard usando st.plotly_chart, con use_container_width=True para que ocupe todo el ancho disponible, y un key personalizado por ciudad para mantener el estado independiente en cada tab.
        st.plotly_chart(fig_mapa, use_container_width=True, key=f"mapa_{ciudad_sel}")

        st.divider()

        # Evolución histórica
        st.subheader(f"Evolución histórica — {ciudad_sel}")

        # Recorremos las variables de 3 en 3 para mostrar 3 gráficos por fila. Para cada variable, creamos un DataFrame con los datos históricos de esa variable para la ciudad seleccionada (o la media de todas las ciudades si se ha seleccionado "Todas las provincias"). Luego creamos un gráfico de líneas con Plotly Express, mostrando la evolución de la variable a lo largo del tiempo. Si se ha seleccionado una ciudad específica, el gráfico se muestra sin leyenda y con un color destacado. Si se ha seleccionado "Todas las provincias", el gráfico muestra una línea por cada ciudad con diferentes colores y una leyenda para identificarlas.
        for i in range(0, len(VARIABLES), 3):
            graf_cols = st.columns(3)
            for col, variable in zip(graf_cols, VARIABLES[i:i+3]):
                if ciudad_sel == "Todas las provincias":
                    df_var = pd.DataFrame([
                        {"tiempo": p["tiempo"], "Ciudad": d["Ciudad"], variable: d[variable]}
                        for p in st.session_state["historial"]
                        if p["datos"] is not None
                        for d in p["datos"]
                    ])
                    # Creamos un gráfico de líneas con Plotly Express, mostrando la evolución de la variable a lo largo del tiempo para cada ciudad. El eje x representa el tiempo, el eje y representa el valor de la variable, y el color representa la ciudad. Se muestra una leyenda para identificar cada ciudad, y se usan marcadores en cada punto de datos para mejorar la visualización. El título del gráfico es el nombre de la variable, y se usan etiquetas personalizadas para los ejes.
                    fig = px.line(
                        df_var,
                        x="tiempo", y=variable, color="Ciudad",
                        title=variable,
                        template="plotly_dark",
                        markers=True,
                        labels={"tiempo": "Hora", variable: UNIDADES[variable], "Ciudad": "Provincia"},
                        color_discrete_sequence=px.colors.qualitative.Plotly,
                    )
                else:
                    # Para una ciudad específica, creamos un DataFrame con los datos históricos de esa variable para esa ciudad, y luego creamos un gráfico de líneas sin leyenda y con un color destacado para mostrar la evolución de la variable a lo largo del tiempo.
                    df_var = pd.DataFrame([
                        {"tiempo": p["tiempo"], variable: valor_ciudad(p["datos"], ciudad_sel, variable)}
                        for p in st.session_state["historial"]
                        if p["datos"] is not None
                    ])
                    fig = px.line(
                        df_var,
                        x="tiempo", y=variable,
                        title=variable,
                        template="plotly_dark",
                        markers=True,
                        labels={"tiempo": "Hora", variable: UNIDADES[variable]},
                    )
                    fig.update_traces(line_color="#f97316", marker_color="#f97316")
                    fig.update_layout(showlegend=False)
                col.plotly_chart(fig, use_container_width=True, key=f"hist_{ciudad_sel}_{variable}")

        st.divider()

        # Tabla resumen
        with st.expander("Ver tabla completa de datos"):
            df_tabla = pd.DataFrame(datos_tiempo).set_index("Ciudad")
            st.dataframe(
                df_tabla.style.format("{:.1f}")
                    .highlight_max(axis=0, color="#1a472a")
                    .highlight_min(axis=0, color="#7f1d1d"),
                use_container_width=True,
            )
        # Pie de página con información de la sesión, última actualización, total de capturas y intervalo de actualización. Se muestra con un tamaño de fuente más pequeño y una opacidad reducida para no distraer del contenido principal.
        st.markdown(
            f"<div style='font-size:0.75rem;opacity:0.5;margin-top:1rem;'>"
            f"Sesión iniciada: {_inicio} &nbsp;·&nbsp; "
            f"Última actualización: {_ultima} &nbsp;·&nbsp; "
            f"{_total} capturas &nbsp;·&nbsp; "
            f"Intervalo: {_intervalo} min"
            f"</div>",
            unsafe_allow_html=True,
        )

# Refresco automático
tiempo_restante = max(1, INTERVALO_SEGUNDOS - (time.time() - st.session_state["ultima_actualizacion"]))
time.sleep(tiempo_restante)
st.rerun()