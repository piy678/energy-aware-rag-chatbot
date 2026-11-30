import os
import re
import time

import redis
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from services.carbon_controller.signal import read_signal
from services.carbon_controller.tier import TIER_SETTINGS, choose_tier
from services.qa_service import cache
from shared import policy

app = FastAPI(title="QA Service")

CORPUS_REVISION = "c1"  # later: taken from the document database
TIME_SENSITIVE_WORDS = {"weather", "time", "today", "now", "latest"}

# Demo only: stands in for embedding search + pgvector until the database is connected.
KEYWORD_DOCS = {
    "salary": ["hr-salaries-eu"],
    "salaries": ["hr-salaries-eu"],
    "price": ["pricing-global"],
    "pricing": ["pricing-global"],
    "campaign": ["campaign-eu"],
    "training": ["sales-training-eu", "sales-training-us"],
    "policy": ["company-policy"],
    "unreleased": ["unreleased-product-us"],
}
DOC_VERSIONS = {}  # demo: document id -> current version (default 1)


class Question(BaseModel):
    question: str


def current_version(doc_id):
    return DOC_VERSIONS.get(doc_id, 1)


def current_intensity(region):
    """Carbon intensity of the region from the simulated signal, or None if unavailable."""
    path = os.getenv("CARBON_SIGNAL_FILE", "carbon_signal.json")
    values = read_signal(path, time.time())
    return None if values is None else values.get(region)


def is_time_sensitive(question):
    return bool(set(re.findall(r"\w+", question.casefold())) & TIME_SENSITIVE_WORDS)


def stub_retrieve(question, authorized):
    words = set(re.findall(r"\w+", question.casefold()))
    matched = []
    for word, docs in KEYWORD_DOCS.items():
        if word in words:
            matched += docs
    return sorted({d for d in matched if d in authorized})


def stub_generate(question, sources, tier):
    model = TIER_SETTINGS[tier]["model"]
    return f"(stub answer, {tier} model: {model}) Based on: " + ", ".join(sources)


def safe_get(region, key):
    try:
        return cache.get_answer(region, key)
    except redis.exceptions.RedisError:
        return None  # a cache outage must not stop answers


def safe_store(region, key, answer, sources, versions, ttl, tier):
    try:
        return cache.store_answer(region, key, answer, sources, versions, ttl, tier)
    except redis.exceptions.RedisError:
        return False


def entry_is_valid(user_id, entry):
    """Freshness and permission checks on EVERY hit (ADR-004 and ADR-006)."""
    if not policy.can_access(user_id, entry["sources"]):
        return False
    return all(current_version(d) == v for d, v in entry["source_versions"].items())


@app.get("/health")
def health():
    return {"status": "healthy"}


# x-demo-user is a labelled DEMO identity, not real authentication.
@app.post("/ask")
def ask(request: Question, x_demo_user: str = Header(...)):
    try:
        user = policy.get_user(x_demo_user)
    except policy.UnknownUser:
        raise HTTPException(status_code=401, detail="Unknown demo user")

    regions = policy.allowed_regions(x_demo_user)
    if not regions:
        raise HTTPException(status_code=403, detail="No region is allowed for this user")
    region = user["region"] if user["region"] in regions else regions[0]

    authorized = policy.authorized_documents(x_demo_user)
    key = cache.cache_key(
        request.question,
        policy.scope_fingerprint(x_demo_user),
        policy.POLICY_REVISION,
        CORPUS_REVISION,
        region,
    )
    bypass = is_time_sensitive(request.question)

    if not bypass:
        entry = safe_get(region, key)
        if entry and entry_is_valid(x_demo_user, entry):
            return {
                "answer": entry["answer"],
                "sources": entry["sources"],
                "cached": True,
                "region": region,
                "tier": entry.get("tier"),
            }
        # no entry, or an invalid one: fall through to generation

    sources = stub_retrieve(request.question, authorized)
    if not sources:
        return {
            "answer": "I cannot answer this from documents you are allowed to read.",
            "sources": [],
            "cached": False,
            "region": region,
        }

    # Carbon adaptation changes the model tier, never the cache lifetime (ADR-010).
    tier = choose_tier(current_intensity(region))
    answer = stub_generate(request.question, sources, tier)
    ttl = 0 if bypass else policy.cache_ttl_seconds(sources)
    stored = False
    if ttl > 0:
        versions = {d: current_version(d) for d in sources}
        stored = safe_store(region, key, answer, sources, versions, ttl, tier)
    return {
        "answer": answer,
        "sources": sources,
        "cached": False,
        "stored": stored,
        "ttl_seconds": ttl,
        "region": region,
        "tier": tier,
    }