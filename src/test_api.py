import requests
import json

# Coordinates for testing
lat, lon =  50.118, 8.672

# OpenAQ v3 endpoint
url = "https://api.openaq.org/v3/locations"

# Use X-API-Key header
headers = {
    "X-API-Key": "2d0ad6ab01239dabaee6b82a6bc460006359b11d6ebf9c44e8abe3edced82dfb"  # replace with your OpenAQ API key
}

# Query parameters
params = {
    "coordinates": f"{lat},{lon}",
    "radius": 10000,
    "limit": 5
}

# Make request
response = requests.get(url, headers=headers, params=params)

print(f"Status code: {response.status_code}")

if response.status_code == 200:
    data = response.json()
    print(json.dumps(data, indent=2))  # print nicely in terminal
else:
    print(f"Error: {response.status_code} - {response.text}")
