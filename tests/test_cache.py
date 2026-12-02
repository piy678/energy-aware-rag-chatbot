import time
import uuid

from services.qa_service import cache


def make_key(region="EU", policy="p1", question=None):
    question = question or f"test question {uuid.uuid4()}"
    return cache.cache_key(question, "scope-a", policy, "c1", region)


def test_miss_then_hit():
    key = make_key()
    assert cache.get_answer("EU", key) is None
    assert cache.store_answer("EU", key, "42", ["doc1"], {"doc1": 1}, 60)
    hit = cache.get_answer("EU", key)
    assert hit["answer"] == "42"
    assert hit["sources"] == ["doc1"]
    assert hit["source_versions"] == {"doc1": 1}


def test_entry_expires():
    key = make_key()
    cache.store_answer("EU", key, "short-lived", ["doc1"], {"doc1": 1}, 1)
    time.sleep(2)
    assert cache.get_answer("EU", key) is None


def test_ttl_zero_is_never_cached():
    key = make_key()
    assert cache.store_answer("EU", key, "secret", ["hr1"], {"hr1": 1}, 0) is False
    assert cache.get_answer("EU", key) is None


def test_regions_are_separate():
    key = make_key()
    cache.store_answer("EU", key, "eu only", ["doc1"], {"doc1": 1}, 60)
    assert cache.get_answer("US", key) is None


def test_key_changes_with_policy_revision_and_whitespace():
    q = "What is the pricing policy?"
    assert make_key(policy="p1", question=q) != make_key(policy="p2", question=q)
    k1 = cache.cache_key("What  is the   PRICING policy? ", "s", "p1", "c1", "EU")
    k2 = cache.cache_key("what is the pricing policy?", "s", "p1", "c1", "EU")
    assert k1 == k2