# src/fetcher.py
import time
import json
import requests
import threading
import paho.mqtt.client as mqtt
from datetime import datetime, timezone
import os

# -----------------------------
# Load settings
# -----------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) + "/../config"
with open(os.path.join(BASE_DIR, "settings.json")) as f:
    SETTINGS = json.load(f)

API_KEY = SETTINGS['api_key']
OPENAQ = SETTINGS['openaq']
MQ = SETTINGS['mqtt']
SERVICE = SETTINGS.get('service', {})

POLL_INTERVAL = SERVICE.get('poll_interval', 15)

active_region = None
active_lock = threading.Lock()

# -----------------------------
# MQTT setup
# -----------------------------
client = mqtt.Client(client_id="fetcher", protocol=mqtt.MQTTv311)
client.connect(MQ['broker'], MQ['port'], 60)

def on_message(client, userdata, msg):
    global active_region
    try:
        payload = json.loads(msg.payload)
        if "location_id" in payload:
            with active_lock:
                active_region = payload
            print(f"[Fetcher] region change message received: {payload}")
        else:
            print(f"[Fetcher] Ignored invalid region message (missing location_id): {payload}")
    except Exception as e:
        print(f"[Fetcher] error parsing region message: {e}")

client.on_message = on_message
client.subscribe(MQ['topic_region_change'])
client.loop_start()

# -----------------------------
# Fetch Frankfurt subregions
# -----------------------------
try:
    url = f"{OPENAQ['base_url']}/locations"
    params = {"country": "DE", "city": "Frankfurt", "limit": OPENAQ['locations_limit']}
    headers = {"X-API-Key": API_KEY}
    resp = requests.get(url, headers=headers, params=params, timeout=10)
    resp.raise_for_status()
    regions_list = resp.json().get("results", [])

    # Create a lookup for valid regions with latest measurements
    valid_regions = []
    for r in regions_list:
        loc_id = r.get('id')
        if not loc_id or 'coordinates' not in r:
            continue
        latest_url = f"{OPENAQ['base_url']}/locations/{loc_id}/latest"
        latest_resp = requests.get(latest_url, headers=headers, timeout=10)
        latest_data = latest_resp.json().get('results', [])
        if latest_data:
            valid_regions.append({
                "name": r['name'],
                "location_id": r['id'],
                "lat": r['coordinates']['latitude'],
                "lon": r['coordinates']['longitude']
            })

    # Set default region to Nibelungenplatz if present, else pick first valid
    default_region = next(
        (r for r in valid_regions if r['name'] == SETTINGS['default_region']['name']),
        valid_regions[0] if valid_regions else SETTINGS['default_region']
    )

except Exception as e:
    print(f"[Fetcher] Could not fetch Frankfurt regions: {e}")
    default_region = SETTINGS['default_region']

print(f"[Fetcher] default region set to: {default_region['name']}")

# -----------------------------
# Main fetch loop
# -----------------------------
print("[Fetcher] running fetch loop.")

while True:
    with active_lock:
        region = active_region if active_region and active_region.get("location_id") else default_region

    location_id = region.get('location_id')
    if location_id is None:
        print(f"[Fetcher] Missing location_id for region {region.get('name')}, skipping fetch")
        time.sleep(POLL_INTERVAL)
        continue

    try:
        url = f"{OPENAQ['base_url']}/locations/{location_id}/latest"
        headers = {"X-API-Key": API_KEY}
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json().get('results', [])

        if not data:
            print(f"[Fetcher] no data for region {region['name']}")
            time.sleep(POLL_INTERVAL)
            continue

        measurements = {}
        latest_measurements = data[0].get('measurements', [])
        for m in latest_measurements:
            param = m.get('parameter')
            value = m.get('value')
            if param:
                measurements[param] = value

        payload = {
            "location": region.get('name'),
            "aqi": measurements.get('pm25'),
            "measurements": measurements,
            "timestamp_utc": latest_measurements[0]['lastUpdated'] if latest_measurements else None,
            "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
            "latency_ms": 0
        }

        topic = f"{MQ['topic_prefix']}/{region['name']}/data"
        client.publish(topic, json.dumps(payload))
        print(f"[Fetcher] Published to {topic}")

    except Exception as e:
        print(f"[Fetcher] error fetching data: {e}")

    time.sleep(POLL_INTERVAL)