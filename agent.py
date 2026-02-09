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


def chat(messages):
    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "llama3.1:latest",
            "messages": messages,
            "tools": [calculator_tool],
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
                print(f"  → {tool_args['expression']} = {result}")
            else:
                result = f"Unknown tool: {tool_name}"

            messages.append(
                {"role": "tool", "tool_call_id": tool_call["id"], "content": result}
            )


# Test it
answer = run_agent(
    "What is 7847 divided by 23? Then multiply that result by 17. Do each step separately."
)
print(f"\nFinal answer: {answer}")
