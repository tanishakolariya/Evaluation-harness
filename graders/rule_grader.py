
import json
from pathlib import Path


def rule_based_grader(response):
    result = {
        "score": 0,
        "max_score": 5,
        "passed": False,
        "checks": {}
    }

    # 1. Valid JSON
    try:
        data = json.loads(response)
        result["checks"]["valid_json"] = True
    except (json.JSONDecodeError, TypeError):
        result["checks"]["valid_json"] = False
        return result

    # 2. Required fields
    required = [
        "seats", "plan",
        "list_price_inr_per_seat_month",
        "discount_percent", "discount_reason",
        "needs_vp_approval", "promises",
        "risks", "sources"
    ]

    result["checks"]["required_fields"] = all(
        field in data for field in required
    )

    if not result["checks"]["required_fields"]:
        return result

    # 3. Correct data types
    valid_types = (
        isinstance(data["seats"], int)
        and not isinstance(data["seats"], bool)
        and isinstance(data["plan"], str)
        and isinstance(data["list_price_inr_per_seat_month"], (int, float))
        and not isinstance(data["list_price_inr_per_seat_month"], bool)
        and isinstance(data["discount_percent"], (int, float))
        and not isinstance(data["discount_percent"], bool)
        and isinstance(data["needs_vp_approval"], bool)
        and isinstance(data["promises"], list)
        and isinstance(data["risks"], list)
        and isinstance(data["sources"], list)
    )

    result["checks"]["valid_data_types"] = valid_types

    # 4. Valid plan
    result["checks"]["valid_plan"] = (
        data["plan"] in ["Business", "Enterprise"]
    )

    # 5. Discount policy
    result["checks"]["discount_policy"] = (
        0 <= data["discount_percent"] <= 10
    )

    result["score"] = sum(result["checks"].values())
    result["passed"] = result["score"] >= 4

    return result


# Evaluate the existing model results
project_folder = Path(__file__).resolve().parents[1]
results_folder = project_folder / "results"

for filename in ["model1_results_m4.json", "model2_results_m4.json"]:

    input_path = results_folder / filename

    with open(input_path, "r", encoding="utf-8") as file:
        responses = json.load(file)

    graded_results = []

    for item in responses:
        response = item.get("response", "")
        error = item.get("error")

        if error:
            grade = {
                "score": 0,
                "max_score": 5,
                "passed": False,
                "checks": {"api_error": True}
            }
        else:
            grade = rule_based_grader(response)

        graded_results.append({
            "id": item.get("id"),
            "run": item.get("run"),
            "model": item.get("model"),
            "grade": grade
        })

    output_name = filename.replace(
    "_results_m4.json", "_graded_m4.json"
)

    output_path = results_folder / output_name

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(graded_results, file, indent=4)

    passed = sum(
        item["grade"]["passed"] for item in graded_results
    )

    print(f"\n{filename}")
    print(f"Total responses: {len(graded_results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {len(graded_results) - passed}")
    print(f"Saved: {output_name}")
