import requests
import json
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment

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

    try:
        start = output.find("[")
        end = output.rfind("]") + 1
        json_str = output[start:end]
        return json.loads(json_str)
    except:
        print("❌ Failed to parse JSON:\n", output)
        return []
#
# def export_to_excel(test_cases):
#     df = pd.DataFrame(test_cases)
#     df.to_excel("test_cases.xlsx", index=False)
#     print("✅ Exported to test_cases.xlsx")
def export_to_excel(test_cases):

    # Add default columns for demo
    for i, tc in enumerate(test_cases, start=1):
        tc["Test Case ID"] = f"TC_{i:03}"
        tc["Module"] = "WQD SORTING"
        tc["Execution Type"] = "Manual"
        tc["Status"] = "Not Executed"

    df = pd.DataFrame(test_cases)

    # Reorder columns
    df = df[[
        "Test Case ID",
        "title",
        "type",
        "priority",
        "steps",
        "expected_result",
        "Module",
        "Execution Type",
        "Status"
    ]]

    df.columns = [
        "Test Case ID",
        "Title",
        "Type",
        "Priority",
        "Steps",
        "Expected Result",
        "Module",
        "Execution Type",
        "Status"
    ]

    df.to_excel("test_cases.xlsx", index=False)

    print("✅ Excel generated: test_cases.xlsx")

def format_excel(file="test_cases.xlsx"):
    wb = load_workbook(file)
    ws = wb.active

    # Header styling
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")

    # Auto wrap text
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True)

    # Adjust column width
    column_widths = {
        "A": 15, "B": 40, "C": 15, "D": 10,
        "E": 60, "F": 40, "G": 20, "H": 20, "I": 15
    }

    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width

    wb.save(file)

#
# if __name__ == "__main__":
#     print("✅ USING OLLAMA VERSION")
#
#     requirement = """
#                     Weld quality data sorting
#                     Requirement ID:
#                     Handle:
#                     Verification method:
#                     3431
#                     x04000000000178CA
#                     Version:
#                     Legacy ID:
#                     1
#                     Description:
#                     It shall be possible to sort the displayed weld quality data."""
#
#     test_cases = generate_test_cases(requirement)
#     export_to_excel(test_cases)
#     for tc in test_cases:
#         tc["steps"] = "\n".join(tc["steps"])
#         tc["expected_result"] = "\n".join(tc["expected_result"])
#     export_to_excel(test_cases)
if __name__ == "__main__":
    print("🧠 GenAI Test Case Generator (Ollama)\n")

    requirement = input("👉 Enter Requirement:\n")

    test_cases = generate_test_cases(requirement)

    for tc in test_cases:
        if isinstance(tc["steps"], list):
            tc["steps"] = "\n".join(tc["steps"])

    export_to_excel(test_cases)
    format_excel()