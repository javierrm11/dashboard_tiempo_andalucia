# Dashboard Tiempo Andalucía
![imagen](./imagen.png)
Dashboard meteorológico en tiempo real para las 8 capitales de provincia andaluzas, construido con **Streamlit** y la API gratuita **Open-Meteo**.

## Qué muestra

- **KPIs** de temperatura, humedad, lluvia, nubosidad, viento y radiación solar con variación respecto a la captura anterior.
- **Mapa interactivo** con distribución geográfica de la variable seleccionada.
- **Gráficas históricas** de evolución por variable a lo largo de la sesión.
- **Tabla resumen** con máximos y mínimos destacados.
- Navegación por **tabs**: vista global o por provincia individual.
- **Actualización automática** cada 2 minutos sin intervención del usuario.

## Instalación

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirement.txt
streamlit run dashboard_tiempo_andalucia.py
```

Abre en `http://localhost:8501`.

## Stack

| Librería | Uso |
|---|---|
| `streamlit` | UI y refresco automático |
| `plotly` | Mapa y gráficas interactivas |
| `openmeteo-requests` | Cliente Open-Meteo |
| `requests-cache` | Caché de peticiones |
| `retry-requests` | Reintentos con backoff |
| `pandas` | Manipulación de datos |

## Fuente de datos

[Open-Meteo](https://open-meteo.com/) — gratuita, sin API key.
Endpoint: `https://api.open-meteo.com/v1/forecast`