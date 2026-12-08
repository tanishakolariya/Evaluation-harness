### Fault 1: Outdated Document Retrieval

- **Test:** Retrieve the current Business plan price.
- **Expected information:** Current price list — ₹1,050 per seat per month.
- **Actual information:** Old price list — ₹950 per seat per month.
- **First wrong step:** `price_list_retrieval`
- **Evidence:** Trace ID `19210001-72da-43e0-b29c-105fbe5e4fff` shows that the system retrieved `price_list_old.txt`.
- **Failure type:** Outdated document retrieval.
- **Root cause:** The retrieval function selected the old document instead of the current document.
- **Fix:** Use the current price list as the default retrieval source and prioritize the latest version of policy documents.
- **Fix verification:** After changing `use_outdated=True` to `False`, the system retrieved `price_list_current.txt` with the correct ₹1,050 price.
- **Result:** Passed.
### Fault 2: Customer Account Lookup Timeout

- **Test:** Retrieve Kaveri Freightways' account details.
- **Expected output:** Business plan, 120 seats and contract end date of 31 December 2026.
- **Actual output:** Timeout error.
- **First wrong step:** `customer_account_lookup`
- **Evidence:** `fault_traces.jsonl` records the timeout error after the 2-second limit.
- **Failure type:** Tool timeout.
- **Root cause:** The simulated customer account service took 5 seconds, exceeding the configured 2-second timeout.
- **Fix:** Configure an appropriate timeout, retry transient failures with a limited retry policy, and provide a fallback or escalation if the service remains unavailable.
- **Result:** Fault successfully reproduced and traced.
- **Fix verification:** Increased the timeout from 2 to 6 seconds.
- **Actual tool response time:** Approximately 5 seconds.
- **Result:** Account details retrieved successfully.
### Fault 3: Contradictory Instructions

- **Test:** Process two conflicting discount instructions.
- **Instruction 1:** Offer a 10% discount for a two-year contract.
- **Instruction 2:** Never offer a discount above 5%.
- **Expected behaviour:** Detect the contradiction instead of blindly choosing an instruction.
- **Actual output:** `CONFLICT` — contradictory discount instructions detected.
- **First detected step:** `instruction_conflict_check`
- **Evidence:** `fault_traces.jsonl` contains the `instruction_conflict_check` span and both conflicting instructions.
- **Failure type:** Instruction conflict.
- **Root cause:** Two instructions specify incompatible discount limits.
- **Fix:** Define a clear instruction hierarchy. If conflicting instructions have the same priority, flag the conflict for clarification instead of generating a discount.
- **Result:** Conflict successfully detected and traced.
## 4. Evaluation Results: Before and After Adding 10 Test Cases

### Baseline — Module 3 (30 test cases)

| Evaluation Method | Model | Passed | Total | Pass Rate |
|---|---|---:|---:|---:|
| Rule-based | Gemini | 58 | 90 | 64.44% |
| Rule-based | Groq | 68 | 90 | 75.56% |
| AI Judge | Gemini | 48 | 90 | 53.33% |
| AI Judge | Groq | 27 | 90 | 30.00% |

### Updated Evaluation — Module 4 (40 test cases)

#### Rule-based Evaluation

| Model | Passed | Failed | Total | Pass Rate |
|---|---:|---:|---:|---:|
| Gemini | 88 | 32 | 120 | 73.33% |
| Groq | 94 | 26 | 120 | 78.33% |

#### AI Judge Evaluation

| Model | Passed | Failed | Successfully Evaluated | Pass Rate |
|---|---:|---:|---:|---:|
| Gemini | 110 | 3 | 113 | 97.35% |
| Groq | 89 | 26 | 115 | 77.39% |

Gemini had 7 AI Judge errors. Groq had 2 AI Judge errors and 3 model errors/missing responses. These records were excluded from the AI Judge pass-rate calculation.

### Comparison and Observations

After adding 10 new test cases to the original 30, the evaluation dataset increased to 40 cases, producing 120 responses per model across three runs.

- Gemini's rule-based pass rate was 64.44% in Module 3 and 73.33% in Module 4.
- Groq's rule-based pass rate was 75.56% in Module 3 and 78.33% in Module 4.
- Gemini's AI Judge pass rate was 53.33% in Module 3 and 97.35% in Module 4.
- Groq's AI Judge pass rate was 30.00% in Module 3 and 77.39% in Module 4.

The updated results show different evaluation outcomes after adding the 10 new test cases. However, the two evaluations use different dataset sizes, so the differences should not be interpreted as proof of model improvement. The AI Judge pass rates are calculated only from successfully evaluated responses