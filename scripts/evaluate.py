"""Run the repository's labeled regression benchmark against the PS7 API."""

import argparse
import json
import os
import statistics
import time
from pathlib import Path

import httpx


def run_benchmark(client, cases):
    results = []
    for case in cases:
        request = {key: case[key] for key in ("question", "user_id", "use_llm") if key in case}
        started = time.perf_counter()
        response = client.post("/api/v1/ask", json=request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.raise_for_status()
        data = response.json()
        source_ids = [source["record_id"] for source in data["sources"]]
        expected = case.get("source_prefixes", [])
        if case.get("refuse"):
            passed = not source_ids and data["confidence"] == 0 and "grounded information" in data["answer"]
            precision = None
        else:
            passed = (
                all(value.casefold() in data["answer"].casefold() for value in case["contains"])
                and all(any(record.startswith(prefix) for record in source_ids) for prefix in expected)
                and bool(data["sources"])
                and all(source["snippet"].strip() for source in data["sources"])
            )
            precision = (
                sum(any(record.startswith(prefix) for prefix in expected) for record in source_ids) / len(source_ids)
                if source_ids else 0.0
            )
        results.append({
            "id": case["id"], "passed": passed, "citation_precision": precision,
            "latency_ms": round(elapsed_ms, 2), "route": data.get("route"),
            "source_ids": source_ids, "response": data["answer"],
        })

    precisions = [item["citation_precision"] for item in results if item["citation_precision"] is not None]
    return {
        "benchmark": "Repository sample regression benchmark",
        "passed": sum(item["passed"] for item in results),
        "total": len(results),
        "mean_returned_citation_precision": round(statistics.mean(precisions), 4),
        "median_latency_ms": round(statistics.median(item["latency_ms"] for item in results), 2),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("docs/benchmark-sample.json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:9000")
    args = parser.parse_args()

    password = os.getenv("PS7_OPERATOR_PASSWORD")
    auth = ("operator", password) if password else None
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    with httpx.Client(base_url=args.url, auth=auth, timeout=90, trust_env=False) as client:
        report = run_benchmark(client, cases)
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    raise SystemExit(report["passed"] != report["total"])


if __name__ == "__main__":
    main()
