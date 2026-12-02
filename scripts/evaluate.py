"""Evaluation run against a running QA service (synthetic demo data only).

Usage:
    python scripts/evaluate.py                 # QA service on http://localhost:8001, 4 rounds
    python scripts/evaluate.py --repeats 6 --url http://localhost:8001

Every run starts with a cold cache: a short run tag is added to each question, so the first
ask of a question is always a miss and later asks can be hits.
Writes evaluation_results.csv (one row per request) and evaluation_summary.md.
"""
import argparse
import csv
import statistics
import time
import uuid

import httpx

# (user, question). anna = senior manager (EU), ben = line staff (EU), dana = line staff (US).
QUESTIONS = [
    ("ben", "When does the spring campaign launch and which claims are approved?"),
    ("ben", "How long does the onboarding training for new sales staff take?"),
    ("ben", "When are expense reports due according to the company policy?"),
    ("anna", "Which discounts need approval from a senior manager according to the pricing rules?"),
    ("anna", "What are the salary bands for senior sales staff?"),       # HR: allowed, never cached
    ("ben", "What are the salary bands for senior sales staff?"),        # denied: line staff
    ("dana", "When does the spring campaign launch and which claims are approved?"),  # denied: US user, EU document
]


def metric_sum(text, name):
    """Sum of all samples of a Prometheus counter, over all labels."""
    total = 0.0
    for line in text.splitlines():
        if line.startswith(name + "{") or line.startswith(name + " "):
            total += float(line.rsplit(" ", 1)[1])
    return total


def read_metrics(client, url):
    try:
        text = client.get(url + "/metrics/").text
    except httpx.HTTPError:
        return None
    return {
        "spent": metric_sum(text, "estimated_co2_grams_total"),
        "saved": metric_sum(text, "co2_saved_grams_total"),
    }


def percentile(values, p):
    values = sorted(values)
    if not values:
        return float("nan")
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8001")
    parser.add_argument("--repeats", type=int, default=4)
    args = parser.parse_args()

    tag = uuid.uuid4().hex[:6]
    rows = []
    with httpx.Client(timeout=300, follow_redirects=True) as client:
        before = read_metrics(client, args.url)
        for round_no in range(1, args.repeats + 1):
            for user, question in QUESTIONS:
                text = f"{question} [run {tag}]"
                started = time.perf_counter()
                try:
                    response = client.post(args.url + "/ask", json={"question": text},
                                           headers={"x-demo-user": user})
                    status = response.status_code
                    body = response.json() if status == 200 else {}
                except httpx.HTTPError:
                    status, body = 0, {}
                millis = (time.perf_counter() - started) * 1000
                print(f"round {round_no}  {user:5}  HTTP {status}  {millis:7.0f} ms  cached={body.get('cached')}", flush=True)
                sources = body.get("sources", [])
                rows.append({
                    "round": round_no, "user": user, "question": question, "status": status,
                    "answered": bool(sources), "cached": bool(body.get("cached")),
                    "stored": bool(body.get("stored")), "tier": body.get("tier") or "",
                    "ms": round(millis, 1),
                })
        after = read_metrics(client, args.url)

    with open("evaluation_results.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    ok = [r for r in rows if r["status"] == 200]
    errors = len(rows) - len(ok)
    answered = [r for r in ok if r["answered"]]
    denied = [r for r in ok if not r["answered"]]
    hits = [r for r in answered if r["cached"]]
    misses = [r for r in answered if not r["cached"]]
    never_cached = [r for r in misses if not r["stored"]]
    hit_ms = [r["ms"] for r in hits]
    miss_ms = [r["ms"] for r in misses]
    tiers = {}
    for r in misses:
        tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1

    def avg(values):
        return statistics.mean(values) if values else float("nan")

    lines = [
        f"# Evaluation run {tag}",
        "",
        f"- Requests: {len(rows)} ({len(QUESTIONS)} different questions x {args.repeats} rounds)",
        f"- Errors (not HTTP 200): {errors}",
        f"- Denied (no permitted source): {len(denied)}",
        f"- Answered from documents: {len(answered)}",
        f"- Cache hits: {len(hits)}, generated answers: {len(misses)} "
        f"(of which never cacheable, e.g. HR: {len(never_cached)})",
        f"- **Cache hit rate among answered requests: {100 * len(hits) / max(1, len(answered)):.0f} %**",
        f"- Mean response time, cache hit: {avg(hit_ms):.0f} ms (p95 {percentile(hit_ms, 95):.0f} ms)",
        f"- Mean response time, generated (no cache): {avg(miss_ms):.0f} ms (p95 {percentile(miss_ms, 95):.0f} ms)",
        f"- Model tier of generated answers: {tiers}",
    ]
    if before and after:
        spent = after["spent"] - before["spent"]
        saved = after["saved"] - before["saved"]
        without_cache = spent + saved
        share = 100 * saved / without_cache if without_cache else 0.0
        lines += [
            f"- Estimated CO2 with cache: {spent:.4f} g",
            f"- Estimated CO2 avoided by cache hits: {saved:.4f} g",
            f"- Estimated CO2 without cache: {without_cache:.4f} g ({share:.0f} % saved)",
            "",
            "CO2 values use the placeholder energy per answer (2.0 Wh standard, 0.7 Wh light) "
            "and the simulated carbon signal. They are estimates, not measurements.",
        ]
    else:
        lines += ["", "CO2 estimate unavailable (metrics endpoint not reachable)."]
    lines += [
        "",
        "Note: with the stub answer (USE_OLLAMA not 1) generation is almost instant, so the time "
        "difference between hit and miss is small. For meaningful times run the QA service with "
        "USE_OLLAMA=1.",
    ]
    summary = "\n".join(lines)
    with open("evaluation_summary.md", "w", encoding="utf-8") as handle:
        handle.write(summary + "\n")
    print(summary)
    print("\nWrote evaluation_results.csv and evaluation_summary.md")


if __name__ == "__main__":
    main()