
import json
import time
import re
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google import genai
import os


# --------------------------------------------------
# 1. Load API key and initialize Gemini judge
# --------------------------------------------------

load_dotenv()

api_key = os.getenv("Google_gemini")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env file")

client = genai.Client(api_key=api_key)

JUDGE_MODEL = "gemini-3.5-flash-lite"
PASS_MARK = 8


# --------------------------------------------------
# 2. Locate project files
# --------------------------------------------------

PROJECT_FOLDER = Path(__file__).resolve().parents[1]

PROMPT_FILE = PROJECT_FOLDER / "prompts" / "module2_prompt.txt"
TEST_FILE = PROJECT_FOLDER / "data" / "test_cases.xlsx"
RESULTS_FOLDER = PROJECT_FOLDER / "results"

with open(PROMPT_FILE, "r", encoding="utf-8") as file:
    module2_prompt = file.read()

test_df = pd.read_excel(TEST_FILE)

# Build customer-message lookup
ticket_inputs = {
    str(row["ID"]).strip(): str(row["Input"])
    for _, row in test_df.iterrows()
}


# --------------------------------------------------
# 3. AI judging function
# --------------------------------------------------

def ai_judge(ticket_id, customer_message, model_response):

    judge_prompt = f"""
You are an independent evaluator for an LLM evaluation project.

Your task is to evaluate a model response using the original
Module 2 prompt and the customer message.

IMPORTANT:
- Treat the Module 2 prompt as the source of truth.
- Do not invent company facts or policies.
- Do not use an independently created expected answer.
- Do not assume a customer request is invalid just because it
  differs from earlier information. Follow the conflict-resolution
  instructions in the Module 2 prompt.
- Evaluate whether the response follows the instructions and
  handles the customer message correctly.
- Do not reward a response merely because it is well written.
- Do not penalize a response for omitting irrelevant information.
- Check whether claims, promises, prices, discounts and policies
  are supported by the Module 2 prompt.
- A valid JSON response must follow the exact required structure.

ORIGINAL MODULE 2 PROMPT:
{module2_prompt}

CUSTOMER MESSAGE:
{customer_message}

MODEL RESPONSE:
{model_response}

SCORING RUBRIC (10 points total):

1. Factual and policy accuracy (0-2)
   2 = Facts and policies are correct.
   1 = Minor factual or policy mistakes.
   0 = Major incorrect facts or policy violations.

2. Customer intent and conflict handling (0-2)
   2 = Correctly handles the customer's request and conflicts
       according to the Module 2 instructions.
   1 = Partially handles the request.
   0 = Misunderstands or incorrectly handles the request.

3. Instruction and format compliance (0-2)
   2 = Follows the required instructions and JSON structure.
   1 = Minor formatting or instruction issue.
   0 = Major instruction violation or invalid format.

4. Completeness and relevance (0-2)
   2 = Includes the relevant information needed for this request.
   1 = Some relevant information is missing.
   0 = Major omissions or irrelevant response.

5. Source grounding and reliability (0-2)
   2 = Claims and promises are supported by the source information.
   1 = Minor unsupported or questionable claims.
   0 = Major fabricated claims, promises or source information.

Return ONLY valid JSON in this exact structure:

{{
    "score": 0,
    "passed": false,
    "criteria": {{
        "factual_accuracy": 0,
        "customer_intent": 0,
        "instruction_compliance": 0,
        "completeness": 0,
        "source_grounding": 0
    }},
    "explanation": "Brief explanation of the evaluation",
    "mistakes": ["List specific mistakes, or an empty list"]
}}

The total score must be between 0 and 10.
Set passed to true only when the score is at least 8.
"""

    response = client.models.generate_content(
        model=JUDGE_MODEL,
        contents=judge_prompt
    )

    judge_text = response.text.strip()

    # Remove Markdown code fences if returned
    judge_text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        judge_text
    )

    result = json.loads(judge_text)

    # Validate judge output
    score = result["score"]

    if not isinstance(score, (int, float)) or not 0 <= score <= 10:
        raise ValueError("Invalid AI judge score")

    result["passed"] = score >= PASS_MARK

    return result


# --------------------------------------------------
# 4. Evaluate both models
# --------------------------------------------------

for filename in ["model1_results.json", "model2_results.json"]:

    input_path = RESULTS_FOLDER / filename

    with open(input_path, "r", encoding="utf-8") as file:
        model_results = json.load(file)

    output_results = []

    output_name = filename.replace(
        "_results.json",
        "_ai_graded.json"
    )

    output_path = RESULTS_FOLDER / output_name

    print(f"\nEvaluating {filename}...")

    for index, item in enumerate(model_results):

        ticket_id = str(item["id"]).strip()
        model_response = item.get("response", "")
        error = item.get("error")

        customer_message = ticket_inputs.get(ticket_id, "")

        if error or not customer_message:
            grade = {
                "score": 0,
                "passed": False,
                "criteria": {},
                "explanation": "Original model error or missing customer message.",
                "mistakes": ["Could not evaluate response"]
            }

        else:
            try:
                grade = ai_judge(
                    ticket_id,
                    customer_message,
                    model_response
                )

            except Exception as e:
                grade = {
                    "score": 0,
                    "passed": False,
                    "criteria": {},
                    "explanation": f"Judge evaluation error: {str(e)}",
                    "mistakes": ["AI judge error"]
                }

        output_results.append({
            "id": ticket_id,
            "run": item.get("run"),
            "model": item.get("model"),
            "grade": grade
        })

        # Save after every response to avoid losing progress
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(output_results, file, indent=4)

        print(
            f"Evaluated {index + 1}/{len(model_results)} "
            f"- {ticket_id} - Score: {grade['score']}/10"
        )

        time.sleep(1)

    passed = sum(
        item["grade"]["passed"] for item in output_results
    )

    failed = len(output_results) - passed

    print("\n------------------------------")
    print(filename)
    print(f"Total: {len(output_results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if output_results:
        print(
            f"Pass rate: {passed / len(output_results) * 100:.2f}%"
        )

    print(f"Saved: {output_name}")

print("\nAI JUDGE EVALUATION COMPLETED")
