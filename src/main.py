import requests
import sqlite3
import os
import time
from datetime import datetime, timezone
import json

# Load config
with open('./config/settings.json') as f:
    settings = json.load(f)

API_KEY = settings["api_key"]
FETCH_INTERVAL = settings.get("fetch_interval_min", 10)
DB = settings.get("database_path", "./data/aqi_data.db")
RADIUS = settings.get("radius_m", 10000)

os.makedirs(os.path.dirname(DB), exist_ok=True)

# Coordinates to monitor (can extend to multiple later)
REGIONS_COORDS = [
    {"name": "CampusArea", "lat": 28.6139, "lon": 77.2090},
    {"name": "Nibelungenplatz", "lat": 50.130056, "lon": 8.693662}
]

# Initialize DB
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS aqi_data (
            id INTEGER PRIMARY KEY,
            region TEXT,
            location TEXT,
            timestamp TEXT,
            pm25 REAL,
            pm10 REAL,
            no2 REAL,
            co2 REAL,
            aqi INTEGER
        );
    """)
    conn.commit()
    conn.close()

# Simple AQI based on PM2.5
def compute_aqi(pm25):
    if pm25 is None:
        return None
    if pm25 <= 12: return 50
    if pm25 <= 35.4: return 100
    return 150

# Store data in DB
def store_data(region_name, location, pm25, pm10, no2, co2, aqi):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    # Add this line BEFORE inserting into DB
    timestamp = datetime.now(timezone.utc).isoformat()
    c.execute("""
        INSERT INTO aqi_data (region, location, timestamp, pm25, pm10, no2, co2, aqi)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (region_name, location, timestamp, pm25, pm10, no2, co2, aqi))
    conn.commit()
    conn.close()

# Fetch latest measurements dynamically for a given coordinate
def fetch_region_data(lat, lon, region_name):
    headers = {"X-API-Key": API_KEY}
    # Step 1: Get nearby locations
    loc_url = "https://api.openaq.org/v3/locations"
    loc_params = {"coordinates": f"{lat},{lon}", "radius": RADIUS, "limit": 5}
    try:
        loc_resp = requests.get(loc_url, headers=headers, params=loc_params, timeout=10)
        loc_resp.raise_for_status()
        loc_data = loc_resp.json().get("results", [])
        if not loc_data:
            print(f"No locations found for {region_name}")
            return
        # Step 2: Fetch latest measurements for each location
        for loc in loc_data:
            loc_id = loc["id"]
            loc_name = loc["name"]
            latest_url = f"https://api.openaq.org/v3/locations/{loc_id}/latest"
            latest_resp = requests.get(latest_url, headers=headers, timeout=10)
            latest_resp.raise_for_status()
            latest_results = latest_resp.json().get("results", [])
            if not latest_results:
                continue
            pm25 = pm10 = no2 = co2 = None
            for m in latest_results[0].get("locations", []):
                if m["parameter"] == "pm25": pm25 = m["value"] or 0
                if m["parameter"] == "pm10": pm10 = m["value"] or 0
                if m["parameter"] == "no2": no2 = m["value"] or 0
                if m["parameter"] == "co2": co2 = m["value"] or 0
            aqi = compute_aqi(pm25)
            print(f"[{region_name} - {loc_name}] PM2.5={pm25}, PM10={pm10}, NO2={no2}, CO2={co2}, AQI={aqi}")
            store_data(region_name, loc_name, pm25, pm10, no2, co2, aqi)
    except Exception as e:
        print(f"Error fetching data for {region_name}: {e}")

# Main loop
if __name__ == "__main__":
    init_db()
    print("🌍 Starting dynamic Outdoor AQI Plugin...")
    try:
        while True:
            for region in REGIONS_COORDS:
                fetch_region_data(region["lat"], region["lon"], region["name"])
            time.sleep(FETCH_INTERVAL * 60)
    except KeyboardInterrupt:
        print("Stopped by user.")
