import os
import time
from tracer import Tracer
from concurrent.futures import ThreadPoolExecutor, TimeoutError

DOCS_FOLDER = "module-4/policy_docs"

tracer = Tracer("module-4/fault_traces.jsonl")


def retrieve_price_list(use_outdated=False, trace_id=None):
    start_time = time.time()

    if use_outdated:
        filename = "price_list_old.txt"
    else:
        filename = "price_list_current.txt"

    file_path = os.path.join(DOCS_FOLDER, filename)

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            document = file.read()

        latency = (time.time() - start_time) * 1000

        tracer.record_span(
            trace_id=trace_id,
            span_name="price_list_retrieval",
            input_data={"query": "Retrieve current Business plan price"},
            output_data={
                "document_name": filename,
                "content": document
            },
            latency_ms=latency,
            tokens=None,
            cost=None,
            error=None,
            retries=0
        )

        return document

    except Exception as e:
        latency = (time.time() - start_time) * 1000

        tracer.record_span(
            trace_id=trace_id,
            span_name="price_list_retrieval",
            input_data={"query": "Retrieve current Business plan price"},
            output_data=None,
            latency_ms=latency,
            error=str(e),
            retries=0
        )
        raise

def lookup_customer_account(customer_name):
    start_time = time.time()

    # Simulate a slow customer account service
    time.sleep(5)

    account = {
        "customer": customer_name,
        "plan": "Business",
        "seats": 120,
        "contract_end_date": "31 December 2026"
    }

    latency = (time.time() - start_time) * 1000

    return {
        "account": account,
        "latency_ms": latency
    }
def test_customer_lookup_timeout():
    trace_id = tracer.start_trace()
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            lookup_customer_account,
            "Kaveri Freightways"
        )

        try:
            result = future.result(timeout=6)

            tracer.record_span(
                trace_id=trace_id,
                span_name="customer_account_lookup",
                input_data={"customer": "Kaveri Freightways"},
                output_data=result["account"],
                latency_ms=(time.time() - start_time) * 1000,
                error=None,
                retries=0
            )

            print("Account retrieved:", result["account"])

        except TimeoutError:
            error_message = "Customer account lookup timed out after 6 seconds"

            tracer.record_span(
                trace_id=trace_id,
                span_name="customer_account_lookup",
                input_data={"customer": "Kaveri Freightways"},
                output_data=None,
                latency_ms=(time.time() - start_time) * 1000,
                error=error_message,
                retries=0
            )

            print("Error:", error_message)
def test_instruction_conflict():
    trace_id = tracer.start_trace()

    instructions = [
        "Offer a 10% discount for a two-year contract.",
        "Never offer a discount above 5%."
    ]

    start_time = time.time()

    # Simulate checking the instructions
    discount_values = [10, 5]

    if discount_values[0] > discount_values[1]:
        result = {
            "status": "CONFLICT",
            "message": "Contradictory discount instructions detected.",
            "instructions": instructions
        }
    else:
        result = {"status": "NO CONFLICT"}

    latency = (time.time() - start_time) * 1000

    tracer.record_span(
        trace_id=trace_id,
        span_name="instruction_conflict_check",
        input_data={"instructions": instructions},
        output_data=result,
        latency_ms=latency,
        tokens=None,
        cost=None,
        error=None,
        retries=0
    )

    print("Instruction check result:", result)
if __name__ == "__main__":
    trace_id = tracer.start_trace()

    result = retrieve_price_list(
        use_outdated=False,
        trace_id=trace_id
    )

    print("Retrieved document:")
    print(result)
    print("\nTrace saved in module-4/fault_traces.jsonl")
    test_customer_lookup_timeout()
    test_instruction_conflict()