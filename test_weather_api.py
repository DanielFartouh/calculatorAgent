import requests


def geocode_city(city):
    """Convert city name to coordinates"""
    response = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1},
    )
    data = response.json()

    if not data.get("results"):
        return None

    result = data["results"][0]
    return {
        "name": result["name"],
        "country": result.get("country", ""),
        "latitude": result["latitude"],
        "longitude": result["longitude"],
    }


def get_weather(latitude, longitude):
    """Get current weather for coordinates"""
    response = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,wind_speed_10m,weather_code",
        },
    )
    return response.json()


# Test it
city = "Tokyo"
print(f"Looking up: {city}")

location = geocode_city(city)
print(f"Found: {location}")

weather = get_weather(location["latitude"], location["longitude"])
print(f"Weather: {weather}")
