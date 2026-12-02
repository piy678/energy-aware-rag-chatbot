import uuid

from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from services.qa_service import main

client = TestClient(main.app)


def ask(question):
    return client.post("/ask", json={"question": question}, headers={"x-demo-user": "ben"})


def count(result):
    return REGISTRY.get_sample_value(
        "cache_requests_total", {"result": result, "region": "EU"}) or 0


def test_miss_then_hit_are_counted():
    q = f"What is the campaign plan {uuid.uuid4().hex}"
    miss_before, hit_before = count("miss"), count("hit")
    ask(q)
    ask(q)
    assert count("miss") == miss_before + 1
    assert count("hit") == hit_before + 1


def test_metrics_endpoint_exposes_the_counters():
    ask(f"What is the campaign plan {uuid.uuid4().hex}")
    text = client.get("/metrics/").text
    assert "cache_requests_total" in text
    assert "answer_latency_seconds" in text
    assert "llm_calls_total" in text