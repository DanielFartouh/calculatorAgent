import requests
import json
import os

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY")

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

search_tool = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for current information. Use this for news, recent events, facts you're unsure about, or anything that requires up-to-date information.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query"}
            },
            "required": ["query"],
        },
    },
}


def execute_search(query):
    response = requests.post(
        "https://api.tavily.com/search",
        json={
            "api_key": TAVILY_API_KEY,
            "query": query,
            "search_depth": "advanced",
            "max_results": 5,
        },
    )
    data = response.json()

    # Format results for the LLM
    results = []
    for r in data.get("results", []):
        results.append(f"Title: {r['title']}\nURL: {r['url']}\nContent: {r['content']}")

    return "\n\n".join(results) if results else "No results found"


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
            "model": "qwen2.5:32b",
            # "model": "llama3.1:latest",
            "messages": messages,
            "tools": [calculator_tool, weather_tool, search_tool],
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


def run_agent(user_message, system_prompt=None):
    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": user_message})

    step = 0
    while True:
        step += 1
        print(f"\n--- Step {step}: Sending {len(messages)} messages to LLM ---")

        response = chat(messages)

        print(f"DEBUG response: {json.dumps(response, indent=2)}")  # Add this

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
                result = execute_weather(tool_args.get("city", "unknown"))
                print(f"  → get_weather({tool_args.get('city')}) = {result}")
            elif tool_name == "web_search":
                result = execute_search(tool_args.get("query", ""))
                print(f"  → web_search({tool_args.get('query')}) = {result}")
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

# Test 4
answer = run_agent("Compare the weather in Oslo and Cairo")
print(f"Final answer: {answer}\n")
"""

SYSTEM_PROMPT = """You are a helpful travel assistant. 

When providing weather information:
- Always mention if conditions are good for tourists
- Suggest what clothing to pack
- Be friendly and enthusiastic

Keep responses concise but informative."""

"""
answer = run_agent("What's the weather like in Tokyo?", system_prompt=SYSTEM_PROMPT)
print(f"Final answer: {answer}")

# Persona 1: Pirate
answer = run_agent(
    "What's the weather in London?",
    system_prompt="You are a pirate. Speak like a pirate in all responses.",
)
print(f"Pirate: {answer}\n")

# Persona 2: Scientist
answer = run_agent(
    "What's the weather in London?",
    system_prompt="You are a meteorologist. Be precise and technical. Include relevant atmospheric details.",
)
print(f"Scientist: {answer}\n")
"""

# TThe LLM's training cutoff is conflicting with the search results
# The LLM "knows" from training that Super Bowl 2025 hadn't happened yet (when it was trained). Even though the search results show it did happen, the LLM is confused and defaults to its prior belief.
# answer = run_agent("Who won the Super Bowl in 2025?")
# print(f"Final answer: {answer}")
# SOLUTION IS BETTER PROMPTING


SYSTEM_PROMPT = """You are a helpful assistant with access to these tools: calculator, get_weather, web_search.

IMPORTANT RULES:
1. USE the tools directly - do not describe what you would do
2. For current events, news, or sports results: USE web_search
3. For weather: USE get_weather  
4. For math: USE calculator
5. Never say "I would call" or "I need to call" - just call the tool
6. Base your final answer ONLY on tool results, not your training data

CRITICAL - TOOL ORDERING:
- Only call a tool when you have ALL the information needed for that call
- If a calculation depends on search results, FIRST search, THEN calculate in a later step
- Do NOT guess values for calculations - wait until you have real data
- It's okay to make multiple rounds of tool calls"""


# answer = run_agent("Who won the Super Bowl in 2025?", system_prompt=SYSTEM_PROMPT)
# print(f"Final answer: {answer}")

print(
    "\n\n--------------------------------------------------------------------------------\n\n"
)
print("\n\n--- Now a more complex question that requires both search and tools ---\n\n")

answer = run_agent(
    "What's the weather in Philadelphia today? The Eagles won the Super Bowl there - when was that and what was the score? Also calculate how many points they won by.",
    system_prompt=SYSTEM_PROMPT,
)
print(f"Final answer: {answer}")
