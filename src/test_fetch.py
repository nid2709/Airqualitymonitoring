import requests
import time

API_KEY = "2d0ad6ab01239dabaee6b82a6bc460006359b11d6ebf9c44e8abe3edced82dfb"   # <-- Put your API Key here
LOCATION_ID = 4757                # <-- Replace with your location ID

def fetch_realtime(location_id):
    url = f"https://api.openaq.org/v3/locations/{location_id}/latest"

    headers = {
        "X-API-Key": API_KEY
    }

    try:
        r = requests.get(url, headers=headers)
        r.raise_for_status()
        data = r.json()

        print("\n====================")
        print("  LIVE AIR QUALITY")
        print("====================")

        if "results" not in data or len(data["results"]) == 0:
            print("No data found for this location.")
            return

        entry = data["results"][0]

        print(f"Location: {entry.get('name')}")
        print(f"City:     {entry.get('city')}")

        for m in entry.get("measurements", []):
            print(f"{m.get('parameter').upper()}: {m.get('value')} {m.get('unit')} (updated: {m.get('lastUpdated')})")

    except Exception as e:
        print(f"Error fetching data: {e}")


if __name__ == "__main__":
    print("Starting real-time monitoring...\n")
    while True:
        fetch_realtime(LOCATION_ID)
        time.sleep(15)   # Fetch every 15 seconds
