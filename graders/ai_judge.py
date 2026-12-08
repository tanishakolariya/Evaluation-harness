
import json
import time
import re
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google import genai


# --------------------------------------------------
# 1. Initialize Gemini Judge
# --------------------------------------------------

load_dotenv()

api_key = os.getenv("Google_gemini")

if not api_key:
    raise ValueError(
        "Google_gemini was not found in your .env file."
    )

client = genai.Client(api_key=api_key)

JUDGE_MODEL = "gemini-3.5-flash-lite"
PASS_MARK = 8


# --------------------------------------------------
# 2. Locate project files
# --------------------------------------------------

PROJECT_FOLDER = Path(__file__).resolve().parents[1]

TEST_FILE = PROJECT_FOLDER / "data" / "test_cases.xlsx"
RESULTS_FOLDER = PROJECT_FOLDER / "results"
TRACE_FILE = PROJECT_FOLDER / "module-4" / "traces.jsonl"

RESULTS_FOLDER.mkdir(exist_ok=True)


# --------------------------------------------------
# 3. Load customer messages
# --------------------------------------------------

test_df = pd.read_excel(TEST_FILE)

ticket_inputs = {
    str(row["ID"]).strip(): str(row["Input"])
    for _, row in test_df.iterrows()
}


# --------------------------------------------------
# 4. Load exact prompts from traces
# --------------------------------------------------

trace_prompts = {}

with open(TRACE_FILE, "r", encoding="utf-8") as file:

    for line in file:
        if not line.strip():
            continue

        span = json.loads(line)

        if re.fullmatch(
            r"(gemini|groq)_generation_run_[123]",
            span.get("span_name", "")
        ):
            trace_id = span.get("trace_id")
            original_prompt = span.get("input")

            if isinstance(original_prompt, str):
                trace_prompts[trace_id] = original_prompt


print("Original prompts loaded:", len(trace_prompts))


# --------------------------------------------------
# 5. AI judging function
# --------------------------------------------------

def ai_judge(original_prompt, customer_message, model_response):

    judge_prompt = f"""
You are an independent evaluator for an LLM evaluation project.

Evaluate the model response using the EXACT original prompt
and its source information.

IMPORTANT:
- Treat the original prompt and its source documents as truth.
- Do not invent company facts or policies.
- Follow the original conflict-resolution instructions.
- Check whether the response handles the customer's actual request.
- Do not reward a response merely because it is well written.
- Check prices, discounts, promises, policies and source grounding.
- Check the required JSON structure.
- Do not use an independently created expected answer.

EXACT ORIGINAL GENERATION PROMPT:
{original_prompt}

CUSTOMER MESSAGE:
{customer_message}

MODEL RESPONSE:
{model_response}

SCORING RUBRIC (10 points total):

1. Factual and policy accuracy (0-2)
2 = Facts and policies are correct.
1 = Minor mistakes.
0 = Major incorrect facts or policy violations.

2. Customer intent and conflict handling (0-2)
2 = Correctly handles the request and conflicts.
1 = Partially handles the request.
0 = Misunderstands the request.

3. Instruction and format compliance (0-2)
2 = Follows instructions and JSON structure.
1 = Minor issue.
0 = Major violation or invalid format.

4. Completeness and relevance (0-2)
2 = Includes relevant information.
1 = Some information missing.
0 = Major omissions or irrelevant response.

5. Source grounding and reliability (0-2)
2 = Claims and promises are supported.
1 = Minor unsupported claims.
0 = Major fabricated claims or promises.

Return ONLY valid JSON:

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
    "explanation": "Brief explanation",
    "mistakes": []
}}

Each criterion must be an integer from 0 to 2.
The total score must equal the sum of the five criteria.
Set passed to true only when the total score is at least 8.
"""

    response = client.models.generate_content(
        model=JUDGE_MODEL,
        contents=judge_prompt
    )

    judge_text = response.text

    if not judge_text:
        raise ValueError("Gemini Judge returned an empty response.")

    judge_text = judge_text.strip()

    judge_text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        judge_text
    )

    result = json.loads(judge_text)

    criteria = result["criteria"]

    required_criteria = [
        "factual_accuracy",
        "customer_intent",
        "instruction_compliance",
        "completeness",
        "source_grounding"
    ]

    if not all(key in criteria for key in required_criteria):
        raise ValueError("Missing judging criteria.")

    scores = [criteria[key] for key in required_criteria]

    if any(
        isinstance(score, bool)
        or not isinstance(score, int)
        or not 0 <= score <= 2
        for score in scores
    ):
        raise ValueError("Invalid criterion score.")

    # Calculate total from the five criteria
    total_score = sum(scores)

    if total_score > 10:
        raise ValueError("Invalid total score.")

    result["score"] = total_score
    result["passed"] = total_score >= PASS_MARK

    return result


# --------------------------------------------------
# 6. Evaluate recovered model results
# --------------------------------------------------

model_files = [
    (
        "model1_results_m4.json",
        "model1_ai_graded_m4.json"
    ),
    (
        "model2_results_m4.json",
        "model2_ai_graded_m4.json"
    )
]


for input_name, output_name in model_files:

    input_path = RESULTS_FOLDER / input_name
    output_path = RESULTS_FOLDER / output_name

    if not input_path.exists():
        raise FileNotFoundError(input_path)

    with open(input_path, "r", encoding="utf-8") as file:
        model_results = json.load(file)

    # Resume safely if an earlier AI Judge run was interrupted.
    existing_results = []

    if output_path.exists():
        with open(output_path, "r", encoding="utf-8") as file:
            existing_results = json.load(file)

    existing_by_key = {
        (str(x["id"]), x.get("run"), x.get("model")): x
        for x in existing_results
        if x.get("status") in ["evaluated", "not_evaluated"]
    }

    output_results = []

    print(f"\nEvaluating {input_name}...")

    for index, item in enumerate(model_results):

        ticket_id = str(item["id"]).strip()
        run_number = item.get("run")
        model_name = item.get("model")

        key = (ticket_id, run_number, model_name)

        # Reuse already completed evaluations
        if key in existing_by_key:
            output_results.append(existing_by_key[key])
            continue

        model_response = item.get("response", "")
        error = item.get("error")
        trace_id = item.get("trace_id")

        customer_message = ticket_inputs.get(ticket_id)
        original_prompt = trace_prompts.get(trace_id)

        if error:
            record = {
                "id": ticket_id,
                "run": run_number,
                "model": model_name,
                "trace_id": trace_id,
                "status": "not_evaluated",
                "grade": {
                    "score": None,
                    "passed": None,
                    "explanation": "Original model API error.",
                    "mistakes": [str(error)]
                }
            }

        elif not customer_message or not original_prompt:
            record = {
                "id": ticket_id,
                "run": run_number,
                "model": model_name,
                "trace_id": trace_id,
                "status": "not_evaluated",
                "grade": {
                    "score": None,
                    "passed": None,
                    "explanation": "Missing customer message or original prompt.",
                    "mistakes": []
                }
            }

        else:
            try:
                grade = ai_judge(
                    original_prompt,
                    customer_message,
                    model_response
                )

                record = {
                    "id": ticket_id,
                    "run": run_number,
                    "model": model_name,
                    "trace_id": trace_id,
                    "status": "evaluated",
                    "grade": grade
                }

                time.sleep(1)

            except Exception as e:

                record = {
                    "id": ticket_id,
                    "run": run_number,
                    "model": model_name,
                    "trace_id": trace_id,
                    "status": "judge_error",
                    "grade": {
                        "score": None,
                        "passed": None,
                        "explanation": str(e),
                        "mistakes": ["AI Judge evaluation error"]
                    }
                }

        output_results.append(record)

        # Save progress after every response
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(
                output_results,
                file,
                indent=4,
                ensure_ascii=False
            )

        print(
            f"Processed {index + 1}/{len(model_results)} "
            f"- {ticket_id} - {record['status']}"
        )

    # Final counts
    evaluated = [
        x for x in output_results
        if x["status"] == "evaluated"
    ]

    passed = sum(
        x["grade"]["passed"] for x in evaluated
    )

    failed = len(evaluated) - passed

    not_evaluated = sum(
        x["status"] == "not_evaluated"
        for x in output_results
    )

    judge_errors = sum(
        x["status"] == "judge_error"
        for x in output_results
    )

    print("\n------------------------------")
    print(input_name)
    print("Total records:", len(output_results))
    print("Successfully evaluated:", len(evaluated))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Not evaluated (model errors/missing data):", not_evaluated)
    print("Judge errors:", judge_errors)

    if evaluated:
        print(
            f"AI Judge pass rate: "
            f"{passed / len(evaluated) * 100:.2f}%"
        )

    print("Saved:", output_name)


print("\nAI JUDGE EVALUATION COMPLETED")
