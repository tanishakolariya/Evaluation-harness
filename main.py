
import os
import json
import time
import pandas as pd
from dotenv import load_dotenv
from google import genai
from groq import Groq

load_dotenv()

gemini_key = os.getenv("Google_gemini")
groq_key = os.getenv("Groq_api")

if not gemini_key or not groq_key:
    raise ValueError("API keys missing. Check your .env file.")

gemini_client = genai.Client(api_key=gemini_key)
groq_client = Groq(api_key=groq_key)

with open(
    "prompts/module2_prompt.txt",
    "r",
    encoding="utf-8"
) as f:
    base_prompt = f.read()

df = pd.read_excel("data/test_cases.xlsx")

required_columns = {"ID", "Input"}

if not required_columns.issubset(df.columns):
    raise ValueError("Excel must contain ID and Input columns.")

if df.empty:
    raise ValueError("No test cases found.")

if df["ID"].isna().any() or df["Input"].isna().any():
    raise ValueError("Test case IDs and inputs cannot be empty.")

if df["ID"].astype(str).str.strip().duplicated().any():
    raise ValueError("Duplicate test case IDs found.")

os.makedirs("results", exist_ok=True)

gemini_file = "results/model1_results.json"
groq_file = "results/model2_results.json"

def run_gemini(prompt):

    response = gemini_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text


def run_groq(prompt):

    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response.choices[0].message.content

def save_results(results, filename):

    with open(
        filename,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            results,
            f,
            indent=4,
            ensure_ascii=False
        )

gemini_results = []
groq_results = []

runs_per_ticket = 3

total_runs = len(df) * runs_per_ticket * 2
completed = 0

print("\nStarting Evaluation Harness")
print("--------------------------------")

print("Total test cases:", len(df))
print("Runs per ticket:", runs_per_ticket)
print("Models: Gemini and Groq")
print("Total model responses expected:", total_runs)


for _, ticket in df.iterrows():

    ticket_id = str(ticket["ID"]).strip()

    category = ticket_id.split("-")[0].upper()

    full_prompt = (
        base_prompt
        + "\n\nCustomer message:\n"
        + str(ticket["Input"])
    )

    for run_number in range(1, runs_per_ticket + 1):

        print(
            f"\nTesting {ticket_id} | Run {run_number}"
        )

        try:

            output = run_gemini(full_prompt)

            gemini_results.append({
                "id": ticket_id,
                "category": category,
                "run": run_number,
                "model": "Gemini",
                "response": output,
                "error": None
            })

            print("Gemini: Success")

        except Exception as e:

            gemini_results.append({
                "id": ticket_id,
                "category": category,
                "run": run_number,
                "model": "Gemini",
                "response": None,
                "error": str(e)
            })

            print("Gemini Error:", e)

        save_results(gemini_results, gemini_file)

        completed += 1
        print(f"Progress: {completed}/{total_runs}")

        time.sleep(1)

        try:

            output = run_groq(full_prompt)

            groq_results.append({
                "id": ticket_id,
                "category": category,
                "run": run_number,
                "model": "Groq",
                "response": output,
                "error": None
            })

            print("Groq: Success")

        except Exception as e:

            groq_results.append({
                "id": ticket_id,
                "category": category,
                "run": run_number,
                "model": "Groq",
                "response": None,
                "error": str(e)
            })

            print("Groq Error:", e)

        save_results(groq_results, groq_file)

        completed += 1
        print(f"Progress: {completed}/{total_runs}")

        time.sleep(1)

print("\n--------------------------------")
print("EVALUATION COMPLETED")
print("--------------------------------")

print("Gemini responses:", len(gemini_results))
print("Groq responses:", len(groq_results))

print("\nFiles saved successfully:")
print(gemini_file)
print(groq_file)

print("\nCheck the results folder in your project.")