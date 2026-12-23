# =========================================
# GenAI QA Agent - Streamlit UI (Groq + Render Ready)
# =========================================

import json
import os
from io import BytesIO

import pandas as pd
import requests
import streamlit as st
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# ------------------------------
# Page Config
# ------------------------------
st.set_page_config(page_title="GenAI QA Agent", layout="wide")

# ------------------------------
# Groq Config
# ------------------------------
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")


# ------------------------------
# Load Embedding Model (Cached)
# ------------------------------
@st.cache_resource
def load_embed_model():
    return SentenceTransformer("all-MiniLM-L6-v2")


model_embed = load_embed_model()


# ------------------------------
# Data Loaders
# ------------------------------
def load_test_history():
    try:
        with open("test_history.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def retrieve_similar_tests(requirement, history, top_k=3):
    if not history:
        return []

    texts = [
        f"{item.get('title', '')} {item.get('steps', '')}" for item in history
    ]
    embeddings = model_embed.encode(texts)
    query_embedding = model_embed.encode([requirement])

    scores = cosine_similarity(query_embedding, embeddings)[0]
    k = min(top_k, len(history))
    top_indices = scores.argsort()[-k:][::-1]

    return [history[i] for i in top_indices]


# ------------------------------
# Generate Test Cases (Groq API)
# ------------------------------
def generate_test_cases(requirement):
    if not GROQ_API_KEY:
        st.error("❌ Missing GROQ_API_KEY environment variable in Render.")
        return []

    history = load_test_history()
    similar_tests = retrieve_similar_tests(requirement, history)

    context = "\n".join(
        [
            f"- {t.get('title', '')}: {t.get('expected_result', '')}"
            for t in similar_tests
        ]
    )

    prompt = f"""
You are a Senior QA Engineer.

Requirement:
{requirement}

Existing Test Knowledge:
{context if context else "None"}

Instructions:
- Generate Functional, Negative, Boundary, and Edge test cases
- Do not duplicate existing tests
- Improve coverage using past defects
- Return strictly valid JSON array only (no markdown, no explanation)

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
        "Content-Type": "application/json",
    }

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are a Senior QA Engineer. Respond with valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }

    try:
        response = requests.post(
            GROQ_API_URL, headers=headers, json=payload, timeout=60
        )
    except requests.RequestException as e:
        st.error(f"❌ Network error calling Groq API: {e}")
        return []

    if response.status_code != 200:
        st.error(f"❌ Groq API error ({response.status_code}): {response.text}")
        return []

    output = response.json()["choices"][0]["message"]["content"]

    try:
        start = output.find("[")
        end = output.rfind("]") + 1
        json_str = output[start:end]
        return json.loads(json_str)
    except Exception:
        st.error("❌ Failed to parse JSON response from Groq.")
        st.code(output)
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

        expected = tc.get("expected_result", "")
        if isinstance(expected, list):
            expected = "\n".join(str(e) for e in expected)

        rows.append(
            {
                "Test Case ID": f"TC_{i:03}",
                "Title": tc.get("title", ""),
                "Type": tc.get("type", ""),
                "Priority": tc.get("priority", ""),
                "Steps": steps,
                "Expected Result": expected,
            }
        )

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
st.title("🧠 GenAI Test Case Generator (From: Ashique)")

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
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

            st.subheader("📋 Detailed View")
            for _, row in df.iterrows():
                st.markdown(f"### {row['Title']}")
                st.write(
                    f"**Type:** {row['Type']} | **Priority:** {row['Priority']}"
                )
                st.write("**Steps:**")
                st.text(row["Steps"])
                st.write(f"**Expected Result:** {row['Expected Result']}")
                st.markdown("---")
