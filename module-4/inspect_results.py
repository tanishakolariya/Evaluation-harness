import json

for path in [
    "results/model1_results.json",
    "results/model2_results.json"
]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("\nFile:", path)
    print("Number of records:", len(data) if isinstance(data, list) else "Not a list")

    if isinstance(data, list) and data:
        print("First record keys:", list(data[0].keys()))