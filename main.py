
import os
import sys
import json
import time
import pandas as pd

from dotenv import load_dotenv
from google import genai
from groq import Groq

sys.path.append("module-4")
from tracer import Tracer


# --------------------------------------------------
# 1. INITIALIZATION
# --------------------------------------------------

load_dotenv()

tracer = Tracer()

gemini_key = os.getenv("Google_gemini")
groq_key = os.getenv("Groq_api")


# --------------------------------------------------
# 2. CONFIGURATION
# --------------------------------------------------

GEMINI_MODEL = "gemini-3.5-flash-lite"
GROQ_MODEL = "openai/gpt-oss-20b"

# Run one model at a time.
# First run: Gemini True, Groq False.
# Second run: Gemini False, Groq True.

RUN_GEMINI = True
RUN_GROQ = True 

# Estimated rates in USD per million tokens.
# These are estimates, not actual billing data.

GEMINI_INPUT_RATE = 0.30
GEMINI_OUTPUT_RATE = 2.50

GROQ_INPUT_RATE = 0.17
GROQ_OUTPUT_RATE = 0.36

RUNS_PER_TICKET = 3
MAX_RETRIES = 2


# --------------------------------------------------
# 3. API CLIENT INITIALIZATION
# --------------------------------------------------

if not RUN_GEMINI and not RUN_GROQ:
    raise ValueError("Enable at least one model.")

if RUN_GEMINI and not gemini_key:
    raise ValueError("Gemini API key missing. Check .env.")

if RUN_GROQ and not groq_key:
    raise ValueError("Groq API key missing. Check .env.")

gemini_client = (
    genai.Client(api_key=gemini_key)
    if RUN_GEMINI else None
)

groq_client = (
    Groq(api_key=groq_key)
    if RUN_GROQ else None
)


# --------------------------------------------------
# 4. LOAD PROMPT AND TEST CASES
# --------------------------------------------------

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

print("Total test cases loaded:", len(df))

if len(df) != 40:
    raise ValueError(
        f"Expected 40 test cases, but found {len(df)}. "
        "Check data/test_cases.xlsx before running."
    )


# --------------------------------------------------
# 5. RESULTS FILES
# --------------------------------------------------

os.makedirs("results", exist_ok=True)

gemini_file = "results/model1_results_m4.json"
groq_file = "results/model2_results_m4.json"

# Prevent accidental overwriting of a previous Module 4 run.

if RUN_GEMINI and os.path.exists(gemini_file):
    raise FileExistsError(
        f"{gemini_file} already exists. "
        "Back it up or choose a different filename before rerunning."
    )

if RUN_GROQ and os.path.exists(groq_file):
    raise FileExistsError(
        f"{groq_file} already exists. "
        "Back it up or choose a different filename before rerunning."
    )


# --------------------------------------------------
# 6. TOKEN EXTRACTION AND COST CALCULATION
# --------------------------------------------------

def calculate_cost(tokens, input_rate, output_rate):

    if tokens is None:
        return None

    cost = (
        tokens["input"] * input_rate
        + tokens["output"] * output_rate
    ) / 1_000_000

    return round(cost, 10)


# --------------------------------------------------
# 7. MODEL CALL FUNCTIONS
# --------------------------------------------------

def run_gemini(prompt):

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )

    usage = response.usage_metadata

    tokens = None

    if usage:
        tokens = {
            "input": getattr(usage, "prompt_token_count", 0) or 0,
            "output": getattr(usage, "candidates_token_count", 0) or 0,
            "total": getattr(usage, "total_token_count", 0) or 0
        }

    return response.text, tokens


def run_groq(prompt):

    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    usage = response.usage

    tokens = None

    if usage:
        tokens = {
            "input": usage.prompt_tokens or 0,
            "output": usage.completion_tokens or 0,
            "total": usage.total_tokens or 0
        }

    return response.choices[0].message.content, tokens


# --------------------------------------------------
# 8. ERROR HANDLING AND RETRIES
# --------------------------------------------------

class ModelCallFailure(Exception):

    def __init__(
        self,
        original_error,
        retries,
        latency_ms
    ):

        self.original_error = original_error
        self.retries = retries
        self.latency_ms = latency_ms

        super().__init__(str(original_error))


def get_status_code(error):

    status_code = (
        getattr(error, "status_code", None)
        or getattr(error, "code", None)
    )

    if hasattr(status_code, "value"):
        status_code = status_code.value

    try:
        return int(status_code)
    except (TypeError, ValueError):
        return None


def is_retryable_error(error):

    status_code = get_status_code(error)

    retryable_status_codes = {
        408, 409, 429, 500, 502, 503, 504
    }

    if status_code in retryable_status_codes:
        return True

    error_name = type(error).__name__.lower()

    retryable_error_names = (
        "timeout",
        "connection",
        "internalserver",
        "servererror"
    )

    return any(
        name in error_name
        for name in retryable_error_names
    )


def call_with_retries(
    model_function,
    stop_on_rate_limit=False
):

    start_time = time.perf_counter()

    for attempt in range(MAX_RETRIES + 1):

        try:

            output, tokens = model_function()

            latency = (
                time.perf_counter() - start_time
            ) * 1000

            return output, tokens, attempt, latency

        except Exception as error:

            status_code = get_status_code(error)

            # Never retry a Groq 429 response.
            # Stop immediately to avoid repeated quota calls.

            if stop_on_rate_limit and status_code == 429:

                latency = (
                    time.perf_counter() - start_time
                ) * 1000

                raise ModelCallFailure(
                    error,
                    attempt,
                    latency
                ) from error

            if (
                attempt >= MAX_RETRIES
                or not is_retryable_error(error)
            ):

                latency = (
                    time.perf_counter() - start_time
                ) * 1000

                raise ModelCallFailure(
                    error,
                    attempt,
                    latency
                ) from error

            wait_time = min(2 ** attempt, 8)

            print(
                f"Temporary error. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


# --------------------------------------------------
# 9. SAVE RESULTS AND TRACE SAVING
# --------------------------------------------------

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


def save_results_with_trace(
    results,
    filename,
    trace_id,
    span_name
):

    start_time = time.perf_counter()

    try:

        save_results(results, filename)

        latency = (
            time.perf_counter() - start_time
        ) * 1000

        tracer.record_span(
            trace_id=trace_id,
            span_name=span_name,
            input_data={
                "filename": filename,
                "records_to_save": len(results)
            },
            output_data={
                "status": "success",
                "records_saved": len(results)
            },
            latency_ms=latency,
            tokens=None,
            cost=None,
            error=None,
            retries=0
        )

    except Exception as error:

        latency = (
            time.perf_counter() - start_time
        ) * 1000

        tracer.record_span(
            trace_id=trace_id,
            span_name=span_name,
            input_data={
                "filename": filename,
                "records_to_save": len(results)
            },
            output_data=None,
            latency_ms=latency,
            tokens=None,
            cost=None,
            error=str(error),
            retries=0
        )

        raise


# --------------------------------------------------
# 10. EVALUATION SETUP
# --------------------------------------------------

gemini_results = []
groq_results = []

enabled_models = int(RUN_GEMINI) + int(RUN_GROQ)

total_runs = (
    len(df) * RUNS_PER_TICKET * enabled_models
)

completed = 0

# Once Groq returns a 429, no more Groq calls are made.

groq_stopped = False

print("\nStarting Evaluation Harness")
print("--------------------------------")

print("Total test cases:", len(df))
print("Runs per ticket:", RUNS_PER_TICKET)
print("Gemini enabled:", RUN_GEMINI)
print("Groq enabled:", RUN_GROQ)
print("Maximum retries:", MAX_RETRIES)
print("Total responses expected:", total_runs)


# --------------------------------------------------
# 11. MAIN EVALUATION LOOP
# --------------------------------------------------

for _, ticket in df.iterrows():

    ticket_id = str(ticket["ID"]).strip()

    category = ticket_id.split("-")[0].upper()

    for run_number in range(1, RUNS_PER_TICKET + 1):

        print(
            f"\nTesting {ticket_id} | Run {run_number}"
        )

        trace_id = tracer.start_trace()

        # ------------------------------------------
        # STEP 1: PROMPT CONSTRUCTION
        # ------------------------------------------

        prompt_start = time.perf_counter()

        customer_input = str(ticket["Input"])

        full_prompt = (
            base_prompt
            + "\n\nCustomer message:\n"
            + customer_input
        )

        prompt_latency = (
            time.perf_counter() - prompt_start
        ) * 1000

        tracer.record_span(
            trace_id=trace_id,
            span_name="prompt_construction",
            input_data={
                "ticket_id": ticket_id,
                "customer_input": customer_input
            },
            output_data=full_prompt,
            latency_ms=prompt_latency,
            tokens=None,
            cost=None,
            error=None,
            retries=0
        )

        # ------------------------------------------
        # STEP 2: GEMINI GENERATION
        # ------------------------------------------

        if RUN_GEMINI:

            try:

                output, tokens, retries, latency = (
                    call_with_retries(
                        lambda: run_gemini(full_prompt)
                    )
                )

                cost = calculate_cost(
                    tokens,
                    GEMINI_INPUT_RATE,
                    GEMINI_OUTPUT_RATE
                )

                tracer.record_span(
                    trace_id=trace_id,
                    span_name=f"gemini_generation_run_{run_number}",
                    input_data=full_prompt,
                    output_data=output,
                    latency_ms=latency,
                    tokens=tokens,
                    cost=cost,
                    error=None,
                    retries=retries
                )

                gemini_results.append({
                    "id": ticket_id,
                    "category": category,
                    "run": run_number,
                    "model": "Gemini",
                    "response": output,
                    "error": None
                })

                print("Gemini: Success")

            except ModelCallFailure as failure:

                tracer.record_span(
                    trace_id=trace_id,
                    span_name=f"gemini_generation_run_{run_number}",
                    input_data=full_prompt,
                    output_data=None,
                    latency_ms=failure.latency_ms,
                    tokens=None,
                    cost=None,
                    error=str(failure.original_error),
                    retries=failure.retries
                )

                gemini_results.append({
                    "id": ticket_id,
                    "category": category,
                    "run": run_number,
                    "model": "Gemini",
                    "response": None,
                    "error": str(failure.original_error)
                })

                print("Gemini Error:", failure.original_error)

            save_results_with_trace(
                results=gemini_results,
                filename=gemini_file,
                trace_id=trace_id,
                span_name="save_gemini_results"
            )

            completed += 1

            print(f"Progress: {completed}/{total_runs}")

            time.sleep(1)

        # ------------------------------------------
        # STEP 3: GROQ GENERATION
        # ------------------------------------------

        if RUN_GROQ:

            if not groq_stopped:

                try:

                    output, tokens, retries, latency = (
                        call_with_retries(
                            lambda: run_groq(full_prompt),
                            stop_on_rate_limit=True
                        )
                    )

                    cost = calculate_cost(
                        tokens,
                        GROQ_INPUT_RATE,
                        GROQ_OUTPUT_RATE
                    )

                    tracer.record_span(
                        trace_id=trace_id,
                        span_name=f"groq_generation_run_{run_number}",
                        input_data=full_prompt,
                        output_data=output,
                        latency_ms=latency,
                        tokens=tokens,
                        cost=cost,
                        error=None,
                        retries=retries
                    )

                    groq_results.append({
                        "id": ticket_id,
                        "category": category,
                        "run": run_number,
                        "model": "Groq",
                        "response": output,
                        "error": None
                    })

                    print("Groq: Success")

                except ModelCallFailure as failure:

                    error_text = str(failure.original_error)

                    tracer.record_span(
                        trace_id=trace_id,
                        span_name=f"groq_generation_run_{run_number}",
                        input_data=full_prompt,
                        output_data=None,
                        latency_ms=failure.latency_ms,
                        tokens=None,
                        cost=None,
                        error=error_text,
                        retries=failure.retries
                    )

                    groq_results.append({
                        "id": ticket_id,
                        "category": category,
                        "run": run_number,
                        "model": "Groq",
                        "response": None,
                        "error": error_text
                    })

                    print("Groq Error:", error_text)

                    if get_status_code(failure.original_error) == 429:

                        groq_stopped = True

                        print(
                            "\nGROQ RATE LIMIT DETECTED."
                            "\nFurther Groq API calls are stopped."
                        )

            else:

                # Record skipped attempts without calling the API.

                skipped_error = (
                    "Skipped: Groq calls stopped after "
                    "a previous HTTP 429 rate-limit response."
                )

                tracer.record_span(
                    trace_id=trace_id,
                    span_name=f"groq_generation_run_{run_number}",
                    input_data=full_prompt,
                    output_data=None,
                    latency_ms=0,
                    tokens=None,
                    cost=None,
                    error=skipped_error,
                    retries=0
                )

                groq_results.append({
                    "id": ticket_id,
                    "category": category,
                    "run": run_number,
                    "model": "Groq",
                    "response": None,
                    "error": skipped_error
                })

                print("Groq: Skipped (rate limit protection)")

            save_results_with_trace(
                results=groq_results,
                filename=groq_file,
                trace_id=trace_id,
                span_name="save_groq_results"
            )

            completed += 1

            print(f"Progress: {completed}/{total_runs}")

            time.sleep(1)


# --------------------------------------------------
# 12. EVALUATION COMPLETED
# --------------------------------------------------

print("\n--------------------------------")
print("EVALUATION COMPLETED")
print("--------------------------------")

if RUN_GEMINI:
    print("Gemini records:", len(gemini_results))
    print("Gemini file:", gemini_file)

if RUN_GROQ:
    print("Groq records:", len(groq_results))
    print("Groq file:", groq_file)

    if groq_stopped:
        print(
            "WARNING: Groq stopped after a 429 response. "
            "Some records are skipped."
        )

print("\nTracing file:")
print("module-4/traces.jsonl")

print("\nCheck the results and module-4 folders.")
