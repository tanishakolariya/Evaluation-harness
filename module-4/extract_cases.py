import json

seen = set()
count = 0

with open("module-4/traces.jsonl", "r", encoding="utf-8") as file:
    for line in file:
        span = json.loads(line)

        if span["span_name"] != "gemini_generation_run_1":
            continue

        prompt = span.get("input", "")
        if "Customer message:" not in prompt:
            continue

        customer_message = prompt.split("Customer message:")[-1].strip()

        if customer_message not in seen:
            seen.add(customer_message)
            count += 1

            print(f"\n--- Case {count} ---")
            print("Trace ID:", span["trace_id"])
            print("Customer request:", customer_message)

        if count == 10:
            break