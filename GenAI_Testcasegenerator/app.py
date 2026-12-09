import os
import json
from io import BytesIO
import requests
import pandas as pd
import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ------------------------------
# Groq API Config (Free Cloud Llama 3)
# ------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "llama-3.3-70b-versatile"


# ------------------------------
# Data Loaders (Safe for Missing Files)
# ------------------------------
def load_defects():
    try:
        with open("defects.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def load_test_history():
    try:
        with open("test_history.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


# ------------------------------
# Lightweight Similarity Search (TF-IDF)
# ------------------------------
def retrieve_similar_tests(requirement, history, top_k=3):
    if not history:
        return []

    texts = []
    for item in history:
        steps = item.get("steps", "")
        if isinstance(steps, list):
            steps = " ".join(steps)
        texts.append(f"{item.get('title', '')} {steps}")

    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform(texts + [requirement])

    scores = cosine_similarity(tfidf_matrix[-1], tfidf_matrix[:-1])[0]
    k = min(top_k, len(history))
    top_indices = scores.argsort()[-k:][::-1]

    return [history[i] for i in top_indices]


# ------------------------------
# Generate Test Cases via Groq
# ------------------------------
def generate_test_cases(requirement):
    if not GROQ_API_KEY:
        st.error("❌ Missing GROQ_API_KEY environment variable in Render.")
        return []

    history = load_test_history()
    similar_tests = retrieve_similar_tests(requirement, history)

    context = "\n".join([
        f"- {t.get('title', '')}: {t.get('expected_result', '')}"
        for t in similar_tests
    ]) or "None"

    prompt = f"""
    You are a Senior QA Engineer.

    Requirement:
    {requirement}

    Existing Test Knowledge:
    {context}

    Instructions:
    - Do not duplicate existing tests
    - Improve coverage using past defects
    - Generate Functional, Negative, Boundary, and Edge test cases
    - Return strictly valid JSON array only (no markdown, no extra text)

    Output format:
    [
      {{
        "title": "",
        "steps": ["Step 1", "Step 2"],
        "expected_result": "",
        "priority": "High/Medium/Low",
        "type": "Functional/Negative/Boundary/Edge"
      }}
    ]
    """

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3
    }

    try:
        response = requests.post(GROQ_URL, headers=headers, json=payload, timeout=60)
        if response.status_code != 200:
            st.error(f"❌ API error ({response.status_code}): {response.text}")
            return []

        output = response.json()["choices"][0]["message"]["content"]
        start = output.find("[")
        end = output.rfind("]") + 1
        return json.loads(output[start:end])
    except Exception as e:
        st.error(f"❌ Failed to generate or parse response: {e}")
        return []


# ------------------------------
# Convert to DataFrame
# ------------------------------
def convert_to_df(test_cases):
    rows = []
    for i, tc in enumerate(test_cases, start=1):
        steps = tc.get("steps", "")
        if isinstance(steps, list):
            steps = "\n".join(str(s) for s in steps)

        rows.append({
            "Test Case ID": f"TC_{i:03}",
            "Title": tc.get("title", ""),
            "Type": tc.get("type", ""),
            "Priority": tc.get("priority", ""),
            "Steps": steps,
            "Expected Result": tc.get("expected_result", "")
        })

    return pd.DataFrame(rows)


# ------------------------------
# Excel Download Function
# ------------------------------
def generate_excel(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="TestCases")
    return output.getvalue()


# ------------------------------
# Streamlit UI
# ------------------------------
st.set_page_config(page_title="GenAI QA Agent", layout="wide")

st.title("🧠 GenAI Test Case Generator (From:Ashique)")

requirement = st.text_area("👉 Enter Requirement", height=200)

if st.button("🚀 Generate Test Cases"):
    if requirement.strip() == "":
        st.warning("Please enter a requirement")
    else:
        with st.spinner("Generating test cases..."):
            test_cases = generate_test_cases(requirement)

        if test_cases:
            df = convert_to_df(test_cases)

            st.success("✅ Test Cases Generated")

            st.subheader("📊 Test Case Table View")
            st.dataframe(df, use_container_width=True)

            excel_data = generate_excel(df)
            st.download_button(
                label="📥 Download Excel",
                data=excel_data,
                file_name="test_cases.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            st.subheader("📋 Detailed View")
            for _, row in df.iterrows():
                st.markdown(f"### {row['Title']}")
                st.write(f"**Type:** {row['Type']} | **Priority:** {row['Priority']}")
                st.write("**Steps:**")
                st.text(row["Steps"])
                st.write(f"**Expected Result:** {row['Expected Result']}")
                st.markdown("---")