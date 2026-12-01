import uuid

from services.qa_service import retrieval
from shared import policy

DOC_A = uuid.uuid4()
DOC_B = uuid.uuid4()


class FakeCursor:
    def __init__(self, rows, log):
        self.rows, self.log = rows, log

    def __enter__(self):
        return self

    def __exit__(self, *exc): 
        return False

    def execute(self, sql, params):
        self.log.append((sql, params))

    def fetchall(self):
        return self.rows


class FakeConn:
    def __init__(self, rows):
        self.rows, self.log, self.closed = rows, [], False

    def cursor(self):
        return FakeCursor(self.rows, self.log)

    def close(self):
        self.closed = True


def no_model(monkeypatch):
    monkeypatch.setattr(retrieval.embeddings, "embed_text", lambda text: [0.0] * 384)


def test_search_returns_close_chunks_and_drops_far_ones(monkeypatch):
    no_model(monkeypatch)
    rows = [(DOC_A, 1, "campaign", "text a", 0.2), (DOC_B, 3, "pricing", "text b", 0.9)]
    result = retrieval.search("q", "line_staff", ["EU"], conn=FakeConn(rows))
    assert result == [{"document_id": str(DOC_A), "version": 1, "category": "campaign",
                       "content": "text a", "distance": 0.2}]


def test_search_sends_role_regions_limit_and_a_384_dimension_vector(monkeypatch):
    no_model(monkeypatch)
    conn = FakeConn([])
    retrieval.search("q", "line_staff", ["EU"], conn=conn)
    _, params = conn.log[0]
    assert params["role"] == "line_staff" and params["regions"] == ["EU"]
    assert params["k"] == retrieval.TOP_K and len(params["vec"]) == 384
    assert conn.closed is False  # a connection passed in is not closed here


def test_search_sql_keeps_the_safety_conditions():
    sql = retrieval.SEARCH_SQL
    assert "d.status = 'ready'" in sql
    assert "ANY(d.allowed_roles)" in sql
    assert "d.scope = 'global'" in sql and "ANY(%(regions)s)" in sql


def test_current_state_returns_versions_of_accessible_documents():
    conn = FakeConn([(DOC_A, 2)])
    state = retrieval.current_state([str(DOC_A), str(DOC_B)], "line_staff", ["EU"], conn=conn)
    assert state == {str(DOC_A): 2}


def test_ttl_uses_the_shortest_lifetime_and_zero_wins():
    ttls = policy.CATEGORY_TTL_SECONDS
    positive = [c for c, v in ttls.items() if v > 0]
    zero = [c for c, v in ttls.items() if v == 0]
    assert retrieval.ttl_for_categories(positive) == min(ttls[c] for c in positive)
    assert retrieval.ttl_for_categories(positive + zero[:1]) == 0
    assert retrieval.ttl_for_categories([]) == 0


def test_unknown_category_is_never_cached():
    assert retrieval.ttl_for_categories(["something_new"]) == 0