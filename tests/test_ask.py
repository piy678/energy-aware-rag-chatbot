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