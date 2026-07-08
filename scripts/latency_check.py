"""
Hits an endpoint N times, computes p95 latency, fails if over budget.
Used by CI to enforce the plan's latency gates:
  - /classify p95 < 500ms (ONNX CPU inference)
  - /chat p95 < 2.5s (full turn: classify -> gate -> checklist/extract)

Usage:
  python scripts/latency_check.py --endpoint URL --n 20 --p95-budget-ms 500
"""
import argparse
import statistics
import sys
import time

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--p95-budget-ms", type=float, required=True)
    parser.add_argument(
        "--payload",
        default='{"text": "Someone sent a UPI request pretending to be my bank"}',
        help="JSON body to POST for each timed request",
    )
    args = parser.parse_args()

    latencies_ms = []
    with httpx.Client(timeout=10.0) as client:
        for i in range(args.n):
            start = time.perf_counter()
            try:
                resp = client.post(
                    args.endpoint,
                    content=args.payload,
                    headers={"Content-Type": "application/json"},
                )
                resp.raise_for_status()
            except Exception as e:
                print(f"Request {i} failed: {e}")
                sys.exit(1)
            elapsed_ms = (time.perf_counter() - start) * 1000
            latencies_ms.append(elapsed_ms)

    latencies_ms.sort()
    p95_index = min(int(len(latencies_ms) * 0.95), len(latencies_ms) - 1)
    p95 = latencies_ms[p95_index]
    mean = statistics.mean(latencies_ms)

    print(f"Endpoint: {args.endpoint}")
    print(f"n={args.n} mean={mean:.1f}ms p95={p95:.1f}ms budget={args.p95_budget_ms}ms")

    if p95 > args.p95_budget_ms:
        print(f"FAIL: p95 {p95:.1f}ms exceeds budget {args.p95_budget_ms}ms")
        sys.exit(1)

    print("PASS")


if __name__ == "__main__":
    main()