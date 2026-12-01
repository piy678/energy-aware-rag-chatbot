import os
import re
import time

import redis
from fastapi import FastAPI, Header, HTTPException
from prometheus_client import make_asgi_app
from pydantic import BaseModel
from services.carbon_controller.signal import read_signal
from services.carbon_controller.tier import TIER_SETTINGS, choose_tier
from services.qa_service import cache, llm, metrics
from shared import policy

app = FastAPI(title="QA Service")
app.mount("/metrics", make_asgi_app())  # scraped by Prometheus

CORPUS_REVISION = "c1"  # later: taken from the document database
TIME_SENSITIVE_WORDS = {"weather", "time", "today", "now", "latest"}
# Demo only: shortens cache lifetimes so expiry can be shown live. 0 = off.
DEMO_TTL_SECONDS = int(os.getenv("DEMO_TTL_SECONDS", "0"))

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

DENIAL = "I cannot answer this from documents you are allowed to read."


class Question(BaseModel):
    question: str


def current_version(doc_id):
    return DOC_VERSIONS.get(doc_id, 1)


def current_intensity(region):
    """Carbon intensity of the region from the simulated signal, or None if unavailable."""
    path = os.getenv("CARBON_SIGNAL_FILE", "carbon_signal.json")
    values = read_signal(path, time.time())
    return None if values is None else values.get(region)


def effective_ttl(sources):
    """Policy TTL, optionally shortened for demos. Never raises it, never makes 0 cacheable."""
    ttl = policy.cache_ttl_seconds(sources)
    if ttl > 0 and DEMO_TTL_SECONDS > 0:
        return min(ttl, DEMO_TTL_SECONDS)
    return ttl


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

# Synthetic demo passages, used until real chunks come from the database.
DEMO_PASSAGES = {
    "campaign-eu": "Spring campaign (EU): the approved claims are 'made with 100% recycled "
                   "packaging' and 'free delivery from 30 euro'. Launch date: 15 March.",
    "pricing-global": "Global pricing rules: discounts above 20 percent need manager approval.",
    "sales-training-eu": "Sales training (EU): new staff finish the onboarding course within two weeks.",
    "sales-training-us": "Sales training (US): new staff finish the onboarding course within three weeks.",
    "company-policy": "Company policy: expense reports are due within 30 days.",
    "hr-salaries-eu": "Synthetic salary bands: junior 40-50k euro, senior 70-90k euro.",
    "unreleased-product-us": "The unreleased summer product has the synthetic codename 'Sunrise'.",
}


def generate_answer(question, sources, tier):
    """Real answer through Ollama when USE_OLLAMA=1, otherwise the stub."""
    if os.getenv("USE_OLLAMA") != "1":
        return stub_generate(question, sources, tier)
    passages = [DEMO_PASSAGES.get(d, "") for d in sources]  # later: chunks from the database
    settings = TIER_SETTINGS[tier]
    return llm.generate(question, passages, settings["model"], settings["max_tokens"])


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
    started = time.perf_counter()

    def observe(cached):
        metrics.ANSWER_LATENCY.labels(cached=str(cached).lower()).observe(
            time.perf_counter() - started)

    try:
        user = policy.get_user(x_demo_user)
    except policy.UnknownUser:
        metrics.REQUEST_ERRORS.labels(status="401").inc()
        raise HTTPException(status_code=401, detail="Unknown demo user")

    regions = policy.allowed_regions(x_demo_user)
    if not regions:
        metrics.REQUEST_ERRORS.labels(status="403").inc()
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
    intensity = current_intensity(region)

    if bypass:
        metrics.CACHE_REQUESTS.labels(result="bypass", region=region).inc()
    else:
        entry = safe_get(region, key)
        if entry and entry_is_valid(x_demo_user, entry):
            metrics.CACHE_REQUESTS.labels(result="hit", region=region).inc()
            saved = metrics.co2_grams("standard", intensity)
            if saved is not None:
                metrics.CO2_SAVED_GRAMS.inc(saved)
            observe(True)
            return {
                "answer": entry["answer"],
                "sources": entry["sources"],
                "cached": True,
                "region": region,
                "tier": entry.get("tier"),
            }
        result = "invalid" if entry else "miss"
        metrics.CACHE_REQUESTS.labels(result=result, region=region).inc()

    sources = stub_retrieve(request.question, authorized)
    if not sources:
        observe(False)
        return {"answer": DENIAL, "sources": [], "cached": False, "region": region}

    versions = {d: current_version(d) for d in sources}  # versions the answer is based on

    # Carbon adaptation changes the model tier, never the cache lifetime (ADR-010).
    tier = choose_tier(intensity)
    try:
        answer = generate_answer(request.question, sources, tier)
    except llm.LLMError:
        metrics.REQUEST_ERRORS.labels(status="502").inc()
        raise HTTPException(
            status_code=502,
            detail="The language model is not available. Nothing was stored.")
    metrics.LLM_CALLS.labels(tier=tier).inc()
    spent = metrics.co2_grams(tier, intensity)
    if spent is not None:
        metrics.CO2_GRAMS.labels(tier=tier).inc(spent)

    # Recheck after generation: permissions or documents may have changed meanwhile.
    if not policy.can_access(x_demo_user, sources):
        observe(False)
        return {"answer": DENIAL, "sources": [], "cached": False, "region": region}
    if any(current_version(d) != v for d, v in versions.items()):
        metrics.REQUEST_ERRORS.labels(status="409").inc()
        raise HTTPException(
            status_code=409,
            detail="Documents changed during generation. Nothing was stored, please retry.")

    ttl = 0 if bypass else effective_ttl(sources)
    stored = False
    if ttl > 0:
        stored = safe_store(region, key, answer, sources, versions, ttl, tier)
    observe(False)
    return {
        "answer": answer,
        "sources": sources,
        "cached": False,
        "stored": stored,
        "ttl_seconds": ttl,
        "region": region,
        "tier": tier,
    }