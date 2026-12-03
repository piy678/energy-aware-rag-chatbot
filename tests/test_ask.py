import psycopg
import pytest
import time
from shared import policy
import uuid

from fastapi.testclient import TestClient

from services.qa_service import main

client = TestClient(main.app)


def ask(user, question):
    return client.post("/ask", json={"question": question}, headers={"x-demo-user": user})


def fresh(text):
    return f"{text} {uuid.uuid4().hex}"


def test_first_question_generates_and_second_is_a_cache_hit():
    q = fresh("What is the campaign plan")
    first = ask("ben", q).json()
    assert first["cached"] is False and first["stored"] is True
    assert first["sources"] == ["campaign-eu"]
    second = ask("ben", q).json()
    assert second["cached"] is True
    assert second["sources"] == ["campaign-eu"]


def test_line_staff_gets_no_answer_from_manager_documents():
    q = fresh("What are the salaries")
    assert ask("ben", q).json()["sources"] == []
    manager = ask("anna", q).json()
    assert manager["sources"] == ["hr-salaries-eu"]


def test_hr_answers_are_never_cached():
    q = fresh("What are the salaries")
    first = ask("anna", q).json()
    assert first["stored"] is False and first["ttl_seconds"] == 0
    assert ask("anna", q).json()["cached"] is False


def test_different_permission_scope_does_not_share_cache_entries():
    q = fresh("What is the campaign plan")
    assert ask("ben", q).json()["stored"] is True
    assert ask("anna", q).json()["cached"] is False  # manager scope differs from line staff


def test_document_update_invalidates_cached_answer(monkeypatch):
    q = fresh("What is the campaign plan")
    ask("ben", q)
    assert ask("ben", q).json()["cached"] is True
    monkeypatch.setitem(main.DOC_VERSIONS, "campaign-eu", 2)
    assert ask("ben", q).json()["cached"] is False


def test_time_sensitive_question_bypasses_cache():
    q = fresh("campaign news today")
    first = ask("ben", q).json()
    assert first["stored"] is False
    assert ask("ben", q).json()["cached"] is False


def test_us_user_uses_us_region_and_documents():
    result = ask("carl", fresh("training")).json()
    assert result["region"] == "US"
    assert result["sources"] == ["sales-training-us"]


def test_unknown_user_is_rejected():
    assert ask("mallory", "campaign").status_code == 401

def test_dirty_grid_uses_light_tier_but_same_cache_lifetime(monkeypatch):
    monkeypatch.setattr(main, "current_intensity", lambda region: 450)
    result = ask("ben", fresh("What is the campaign plan")).json()
    assert result["tier"] == "light"
    assert result["ttl_seconds"] == policy.cache_ttl_seconds(["campaign-eu"])


def test_missing_signal_uses_standard_tier(monkeypatch):
    monkeypatch.setattr(main, "current_intensity", lambda region: None)
    assert ask("ben", fresh("What is the campaign plan")).json()["tier"] == "standard"


def test_cached_answer_keeps_its_tier(monkeypatch):
    monkeypatch.setattr(main, "current_intensity", lambda region: 450)
    q = fresh("What is the campaign plan")
    ask("ben", q)
    second = ask("ben", q).json()
    assert second["cached"] is True and second["tier"] == "light"

def test_answer_expires_after_ttl_and_is_generated_again(monkeypatch):
    monkeypatch.setattr(main, "DEMO_TTL_SECONDS", 2)
    q = fresh("What is the campaign plan")
    first = ask("ben", q).json()
    assert first["stored"] is True and first["ttl_seconds"] == 2
    assert ask("ben", q).json()["cached"] is True
    time.sleep(3)
    assert ask("ben", q).json()["cached"] is False


def test_demo_ttl_never_makes_hr_content_cacheable(monkeypatch):
    monkeypatch.setattr(main, "DEMO_TTL_SECONDS", 5)
    result = ask("anna", fresh("What are the salaries")).json()
    assert result["stored"] is False and result["ttl_seconds"] == 0


def test_revoked_permission_blocks_a_previously_cached_answer(monkeypatch):
    q = fresh("What is the campaign plan")
    ask("ben", q)
    assert ask("ben", q).json()["cached"] is True
    monkeypatch.setattr(main.policy, "can_access", lambda user_id, doc_ids: False)
    result = ask("ben", q).json()
    assert result["cached"] is False
    assert result["sources"] == []


def test_document_changed_during_generation_is_not_returned_or_cached(monkeypatch):
    monkeypatch.setitem(main.DOC_VERSIONS, "campaign-eu", 1)  # restored after the test
    original = main.stub_generate

    def generate_and_change(question, sources, tier):
        main.DOC_VERSIONS["campaign-eu"] = 2
        return original(question, sources, tier)

    monkeypatch.setattr(main, "stub_generate", generate_and_change)
    q = fresh("What is the campaign plan")
    assert ask("ben", q).status_code == 409
    key = main.cache.cache_key(q, main.policy.scope_fingerprint("ben"),
                               main.policy.POLICY_REVISION, main.CORPUS_REVISION, "EU")
    assert main.cache.get_answer("EU", key) is None


def test_no_permitted_region_means_no_cache_access(monkeypatch):
    def forbidden(region, key):
        raise AssertionError("cache must not be read without an allowed region")

    monkeypatch.setattr(main.policy, "allowed_regions", lambda user_id: [])
    monkeypatch.setattr(main, "safe_get", forbidden)
    assert ask("ben", fresh("What is the campaign plan")).status_code == 403


def test_unrelated_question_writes_nothing_to_the_cache():
    q = fresh("Tell me about bananas")
    result = ask("ben", q).json()
    assert result["sources"] == [] and result["cached"] is False
    key = main.cache.cache_key(q, main.policy.scope_fingerprint("ben"),
                               main.policy.POLICY_REVISION, main.CORPUS_REVISION, "EU")
    assert main.cache.get_answer("EU", key) is None

def test_llm_failure_returns_explicit_error_and_writes_nothing(monkeypatch):
    def broken(question, sources, tier):
        raise main.llm.LLMError("down")

    monkeypatch.setattr(main, "generate_answer", broken)
    q = fresh("What is the campaign plan")
    assert ask("ben", q).status_code == 502
    key = main.cache.cache_key(q, main.policy.scope_fingerprint("ben"),
                               main.policy.POLICY_REVISION, main.CORPUS_REVISION, "EU")
    assert main.cache.get_answer("EU", key) is None

def fake_db(monkeypatch, doc_id, category="campaign"):
    """Database mode with a fake database: one readable document whose version we can change."""
    state = {doc_id: 1}
    monkeypatch.setenv("USE_DB", "1")

    def search(question, role, regions, **kwargs):
        return [{"document_id": doc_id, "version": state[doc_id], "category": category,
                 "content": "Some text.", "distance": 0.1}]

    def current_state(ids, role, regions, **kwargs):
        return dict(state)

    monkeypatch.setattr(main.retrieval, "search", search)
    monkeypatch.setattr(main.retrieval, "current_state", current_state)
    return state


def test_database_mode_uses_retrieved_sources_and_the_category_lifetime(monkeypatch):
    doc = str(uuid.uuid4())
    fake_db(monkeypatch, doc)
    q = fresh("What does the campaign say")
    first = ask("ben", q).json()
    assert first["sources"] == [doc] and first["stored"] is True
    assert first["ttl_seconds"] == policy.CATEGORY_TTL_SECONDS["campaign"]
    assert ask("ben", q).json()["cached"] is True


def test_database_mode_new_document_version_invalidates_the_cached_answer(monkeypatch):
    doc = str(uuid.uuid4())
    state = fake_db(monkeypatch, doc)
    q = fresh("What does the campaign say")
    ask("ben", q)
    assert ask("ben", q).json()["cached"] is True
    state[doc] = 2
    assert ask("ben", q).json()["cached"] is False


def test_database_mode_never_caches_hr_documents(monkeypatch):
    fake_db(monkeypatch, str(uuid.uuid4()), category="hr_personal")
    first = ask("anna", fresh("What are the salaries")).json()
    assert first["stored"] is False and first["ttl_seconds"] == 0


def test_database_mode_returns_503_when_the_database_is_down(monkeypatch):
    monkeypatch.setenv("USE_DB", "1")

    def broken(*args, **kwargs):
        raise psycopg.OperationalError("down")

    monkeypatch.setattr(main.retrieval, "search", broken)
    assert ask("ben", fresh("What does the campaign say")).status_code == 503


def test_cache_hit_saves_co2_with_the_tier_a_new_call_would_use_today(monkeypatch):
    q = fresh("What is the campaign plan")
    monkeypatch.setattr(main, "current_intensity", lambda region: 450)  # dirty grid: light tier
    assert ask("ben", q).json()["cached"] is False
    dirty = ask("ben", q).json()
    assert dirty["cached"] is True
    assert dirty["co2_saved_grams"] == pytest.approx(0.7 / 1000 * 450)

    monkeypatch.setattr(main, "current_intensity", lambda region: 100)  # clean grid: standard tier
    clean = ask("ben", q).json()
    assert clean["cached"] is True
    assert clean["co2_saved_grams"] == pytest.approx(2.0 / 1000 * 100)
    assert clean["tier"] == "light"  # the stored answer keeps the tier it was generated with