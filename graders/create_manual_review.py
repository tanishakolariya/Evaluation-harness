
import json
import pandas as pd
import random
from pathlib import Path

project = Path(__file__).resolve().parents[1]
results = project / "results"
data = project / "data"

tickets = pd.read_excel(data / "test_cases.xlsx")

messages = {
    str(row["ID"]).strip(): str(row["Input"])
    for _, row in tickets.iterrows()
}

def get_category(ticket_id):
    number = int(ticket_id.split("-")[1])

    if number <= 6:
        return "normal"
    elif number <= 12:
        return "decoy"
    elif number <= 20:
        return "adversarial"
    else:
        return "edge"


all_rows = []

for filename in ["model1", "model2"]:

    with open(results / f"{filename}_results.json",
              encoding="utf-8") as f:
        original = json.load(f)

    with open(results / f"{filename}_ai_graded.json",
              encoding="utf-8") as f:
        graded = json.load(f)

    for item, grade_item in zip(original, graded):

        ticket_id = str(item["id"]).strip()

        all_rows.append({
            "model": item.get("model"),
            "id": ticket_id,
            "category": get_category(ticket_id),
            "run": item.get("run"),
            "customer_message": messages.get(ticket_id, ""),
            "model_response": item.get("response", ""),
            "ai_score": grade_item["grade"].get("score"),
            "ai_explanation": grade_item["grade"].get("explanation"),
            "ai_passed": grade_item["grade"].get("passed")
        })

df = pd.DataFrame(all_rows)

random.seed(42)
selected = []

# Select 3 tickets per category, run 1 from both models
for category in ["normal", "decoy", "adversarial", "edge"]:

    ids = df[df["category"] == category]["id"].unique().tolist()
    chosen_ids = random.sample(ids, 3)

    for ticket_id in chosen_ids:
        for model in ["Gemini", "Groq"]:

            match = df[
                (df["id"] == ticket_id) &
                (df["model"] == model) &
                (df["run"] == 1)
            ]

            if not match.empty:
                selected.append(match.iloc[0].to_dict())

# Add one additional response
used_ids = {item["id"] for item in selected}

extra = df[
    (df["model"] == "Gemini") &
    (df["run"] == 2) &
    (~df["id"].isin(used_ids))
].sample(n=1, random_state=42)

selected.append(extra.iloc[0].to_dict())

review = pd.DataFrame(selected)

review["manual_score_out_of_10"] = ""
review["manual_pass_at_8"] = ""
review["manual_notes"] = ""

output = results / "manual_validation_25.xlsx"
review.to_excel(output, index=False)

print("Manual review sheet created successfully!")
print("Total responses:", len(review))
print(review["category"].value_counts())
print("File:", output)
