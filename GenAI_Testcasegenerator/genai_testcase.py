import requests
import json

OLLAMA_URL = "http://localhost:11434/api/generate"

def generate_test_cases(requirement):
    prompt = f"""
    You are a Senior System Test Engineer.

    Input Requirement:
    {requirement}

    Generate:
    1. Functional test cases
    2. Negative test cases
    3. Boundary conditions
    4. Edge cases

    Return strictly in JSON format:
    [
      {{
        "id": "TC_01",
        "title": "",
        "steps": "",
        "expected_result": "",
        "priority": "High/Medium/Low",
        "type": "Functional/Negative/Boundary/Edge"
      }}
    ]
    """

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": "llama3",
            "prompt": prompt,
            "stream": False
        }
    )

    if response.status_code != 200:
        print("❌ Ollama error:", response.text)
        return []

    output = response.json()["response"]

    # Extract JSON safely
    try:
        start = output.find("[")
        end = output.rfind("]") + 1
        json_str = output[start:end]
        return json.loads(json_str)
    except:
        print("❌ Failed to parse JSON:\n", output)
        return []


# ------------------ RUN ------------------
if __name__ == "__main__":
    requirement = """
    Remotely adjust welding parameters using primary and secondary controls.
    """

    print("🚀 Using LOCAL LLM (Ollama)\n")

    test_cases = generate_test_cases(requirement)

    for tc in test_cases:
        print(tc)