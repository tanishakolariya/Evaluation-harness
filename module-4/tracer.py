
import json
import time
import uuid
import os


class Tracer:

    def __init__(self, output_file="module-4/traces.jsonl"):
        self.output_file = output_file

        os.makedirs(
            os.path.dirname(output_file),
            exist_ok=True
        )

    def start_trace(self):
        return str(uuid.uuid4())

    def record_span(
        self,
        trace_id,
        span_name,
        input_data,
        output_data=None,
        tokens=None,
        cost=None,
        error=None,
        retries=0,
        latency_ms=None
    ):

        span = {
            "trace_id": trace_id,
            "span_id": str(uuid.uuid4()),
            "span_name": span_name,
            "input": input_data,
            "output": output_data,
            "latency_ms": latency_ms,
            "tokens": tokens,
            "cost": cost,
            "error": error,
            "retries": retries,
            "timestamp": time.time()
        }

        with open(
            self.output_file,
            "a",
            encoding="utf-8"
        ) as file:

            file.write(
                json.dumps(
                    span,
                    ensure_ascii=False,
                    default=str
                ) + "\n"
            )

        print(f"Trace saved: {span_name}")