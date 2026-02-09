import requests
import json

calculator_tool = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Performs mathematical calculations. Use this when you need to compute a numeric result. Always use actual numbers, not variables.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The math expression to evaluate using numbers, e.g. '2 + 2' or '347 * 892'",
                }
            },
            "required": ["expression"],
        },
    },
}

weather_tool = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Gets the current weather for a city. Use this when the user asks about weather conditions.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city name, e.g. 'London' or 'New York'",
                }
            },
            "required": ["city"],
        },
    },
}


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


def get_weather_data(latitude, longitude):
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


# Weather code descriptions (WMO standard)
WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
}


def execute_weather(city):
    """Full weather lookup: city name → coordinates → weather"""
    location = geocode_city(city)

    if not location:
        return f"Could not find city: {city}"

    weather = get_weather_data(location["latitude"], location["longitude"])
    current = weather["current"]

    weather_code = current["weather_code"]
    description = WEATHER_CODES.get(weather_code, f"Unknown ({weather_code})")

    return (
        f"{location['name']}, {location['country']}: "
        f"{description}, {current['temperature_2m']}°C, "
        f"wind {current['wind_speed_10m']} km/h"
    )


def chat(messages):
    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "llama3.1:latest",
            "messages": messages,
            "tools": [calculator_tool, weather_tool],
            "stream": False,
        },
    )
    return response.json()["message"]


def execute_calculator(expression):
    try:
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Error: {e}"


def run_agent(user_message):
    messages = [{"role": "user", "content": user_message}]

    step = 0
    while True:
        step += 1
        print(f"\n--- Step {step}: Sending {len(messages)} messages to LLM ---")
        print(json.dumps(messages, indent=2))  # Add this line

        response = chat(messages)

        if not response.get("tool_calls"):
            return response["content"]

        messages.append(response)

        for tool_call in response["tool_calls"]:
            tool_name = tool_call["function"]["name"]
            tool_args = tool_call["function"]["arguments"]

            if tool_name == "calculator":
                result = execute_calculator(tool_args["expression"])
                print(f"  → calculator({tool_args['expression']}) = {result}")
            elif tool_name == "get_weather":
                city = tool_args.get("city") or tool_args.get("location") or "unknown"
                result = execute_weather(city)
            else:
                result = f"Unknown tool: {tool_name}"

            messages.append(
                {"role": "tool", "tool_call_id": tool_call["id"], "content": result}
            )


"""
# Test 1: Math question
answer = run_agent("What is 15 * 24?")
print(f"Final answer: {answer}\n")

# Test 2: Weather question
answer = run_agent("What's the weather in Tokyo?")
print(f"Final answer: {answer}\n")

# Test 3: Both!
answer = run_agent("What's the weather in London? Also, what is 100 divided by 8?")
print(f"Final answer: {answer}\n")
"""

# Test 4
answer = run_agent("Compare the weather in Oslo and Cairo")
print(f"Final answer: {answer}\n")
