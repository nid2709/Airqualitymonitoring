# src/dashboard.py
import streamlit as st
import requests
import json
import os
from mqtt_helper import MQTTHelper
from datetime import datetime, timezone, timedelta
import pandas as pd
import threading

# -----------------------------
# Load settings
# -----------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(BASE_DIR, 'config', 'settings.json')) as f:
    SETTINGS = json.load(f)

API_KEY = SETTINGS['api_key']
MQ = SETTINGS['mqtt']
SERVICE = SETTINGS.get('service', {})
POLL_INTERVAL = SERVICE.get('poll_interval', 15)

MQ_HOST = MQ.get('broker', 'localhost')
MQ_PORT = MQ.get('port', 1883)
TOPIC_REGION_CHANGE = MQ.get('topic_region_change', 'region/change')
TOPIC_PREFIX = MQ.get('topic_prefix', 'aqi')

st.set_page_config(page_title="Outdoor AQI Dashboard", layout="wide")
st.title("Real-time Outdoor AQI Dashboard")

# -----------------------------
# MQTT client
# -----------------------------
mqtt = MQTTHelper(host=MQ_HOST, port=MQ_PORT, client_id="dashboard")
mqtt.connect()

latest_data = {}
data_lock = threading.Lock()

def on_aqi_message(topic, payload):
    parts = topic.split('/')
    region = parts[1] if len(parts) >= 2 else "unknown"
    try:
        if isinstance(payload, str):
            payload = json.loads(payload)
    except Exception:
        pass
    with data_lock:
        latest_data[region] = payload

mqtt.subscribe(f"{TOPIC_PREFIX}/+/data", on_aqi_message)

# -----------------------------
# Fetch regions dynamically from OpenAQ (Germany, Frankfurt)
# -----------------------------
st.sidebar.header("Select Region")
country = "DE"
city = "Frankfurt"

url = f"{SETTINGS['openaq']['base_url']}/locations"
params = {
    "country": country,
    "city": city,
    "limit": SETTINGS['openaq']['locations_limit']
}
headers = {"X-API-Key": API_KEY}

try:
    resp = requests.get(url, headers=headers, params=params, timeout=10)
    resp.raise_for_status()
    resp_json = resp.json()
except Exception as e:
    st.error(f"Error fetching locations from OpenAQ: {e}")
    st.stop()

regions = []
for loc in resp_json.get('results', []):
    coords = loc.get('coordinates')
    if coords and 'latitude' in coords and 'longitude' in coords:
        regions.append({
            "name": loc['name'],
            "location_id": loc['id'],
            "lat": coords['latitude'],
            "lon": coords['longitude']
        })

if not regions:
    st.sidebar.warning("No regions fetched from OpenAQ API")
    st.stop()

region_names = [r['name'] for r in regions]
selected_name = st.sidebar.selectbox("Select Region", region_names)
selected_region = next(r for r in regions if r['name'] == selected_name)

# -----------------------------
# Publish region change
# -----------------------------
if st.sidebar.button("Activate selected region"):
    payload = {
        "name": selected_region['name'],
        "location_id": selected_region['location_id'],
        "lat": selected_region['lat'],
        "lon": selected_region['lon']
    }
    mqtt.publish(TOPIC_REGION_CHANGE, payload)
    st.sidebar.success(f"Activated {selected_region['name']}")

# -----------------------------
# Optional: custom region
# -----------------------------
st.sidebar.markdown("**Or publish custom region**")
cust_name = st.sidebar.text_input("Name", value="")
cust_lat = st.sidebar.text_input("Latitude", value="")
cust_lon = st.sidebar.text_input("Longitude", value="")
if st.sidebar.button("Publish custom region"):
    try:
        lat_val = float(cust_lat)
        lon_val = float(cust_lon)
        if not (-90 <= lat_val <= 90) or not (-180 <= lon_val <= 180):
            raise ValueError("Latitude or longitude out of bounds")
        payload = {"name": cust_name, "lat": lat_val, "lon": lon_val}
        mqtt.publish(TOPIC_REGION_CHANGE, payload)
        st.sidebar.success(f"Published custom region: {cust_name}")
    except ValueError as e:
        st.sidebar.error(f"Invalid latitude/longitude: {e}")
    except Exception as e:
        st.sidebar.error(f"Error publishing custom region: {e}")

# -----------------------------
# Display live AQI data
# -----------------------------
st.subheader(f"Live AQI for {selected_region['name']}")
info_col, chart_col = st.columns([1, 2])

with data_lock:
    payload = latest_data.get(selected_region['name'])

with info_col:
    if not payload:
        st.info("No live data yet for this region. Ensure fetcher is running.")
    else:
        st.write(f"**Location:** {payload.get('location')}")
        st.write(f"**AQI:** {payload.get('aqi')}")
        st.write("**Measurements:**")
        st.code(json.dumps(payload.get('measurements', {}), indent=2))
        st.write(f"Fetched at: {payload.get('fetched_at_utc')}")
        st.write(f"Source timestamp: {payload.get('timestamp_utc')}")
        st.write(f"Latency (ms): {payload.get('latency_ms')}")

with chart_col:
    if payload and payload.get('measurements'):
        df = pd.DataFrame([payload['measurements']])
        st.table(df.T.rename(columns={0: "value"}))
    else:
        st.info("No measurements to display yet.")

# Stale data warning
if payload:
    fetched = payload.get('fetched_at_utc')
    if fetched:
        try:
            fetched_dt = datetime.fromisoformat(fetched)
            age = datetime.now(timezone.utc) - fetched_dt
            if age > timedelta(minutes=5):
                st.warning("Data looks stale (>5 min).")
        except:
            pass

st.markdown("---")
st.caption("Publishes 'region/change' messages and listens for 'aqi/<region>/data' via MQTT.")
