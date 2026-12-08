import json

seen = set()

with open("module-4/traces.jsonl", "r", encoding="utf-8") as file:
    spans = [json.loads(line) for line in file]

for span in spans:
    if span["span_name"] != "gemini_generation_run_1":
        continue

    trace_id = span["trace_id"]

    if trace_id in seen:
        continue

    seen.add(trace_id)

    prompt = span["input"]
    request = prompt.split("Customer message:")[-1].strip()

    print("\n" + "=" * 60)
    print("TRACE ID:", trace_id)
    print("CUSTOMER REQUEST:", request)
    print("GEMINI RESPONSE:")
    print(span["output"])