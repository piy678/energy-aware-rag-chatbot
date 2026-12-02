import hashlib
import json
import os
import time

import redis

# One logical Redis per region (separate instances, as in the architecture).
REGION_PORTS = {
    "EU": int(os.getenv("REDIS_EU_PORT", "6379")),
    "US": int(os.getenv("REDIS_US_PORT", "6380")),
}
# In Kubernetes the two caches are two services (redis-eu, redis-us); locally one host, two ports.
REGION_HOSTS = {
    "EU": os.getenv("REDIS_EU_HOST", os.getenv("REDIS_HOST", "localhost")),
    "US": os.getenv("REDIS_US_HOST", os.getenv("REDIS_HOST", "localhost")),
}
_clients = {}


def get_client(region):
    if region not in REGION_PORTS:
        raise ValueError(f"No cache configured for region {region}")
    if region not in _clients:
        _clients[region] = redis.Redis(
            host=REGION_HOSTS[region],
            port=REGION_PORTS[region],
            decode_responses=True,
        )
    return _clients[region]


def cache_key(question, scope_fingerprint, policy_revision, corpus_revision, region):
    """Same normalized question + same permissions scope + same revisions = same key."""
    payload = [
        " ".join(question.split()).casefold(),
        scope_fingerprint,
        policy_revision,
        corpus_revision,
        region,
    ]
    return "answer:" + hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def store_answer(region, key, answer, sources, source_versions, ttl_seconds, tier=None):
    """Store an answer. A TTL of 0 means 'never cache' (for example HR data)."""
    if ttl_seconds <= 0:
        return False
    record = {
        "answer": answer,
        "sources": sources,
        "source_versions": source_versions,
        "tier": tier,
        "created_at": time.time(),
    }
    get_client(region).setex(key, ttl_seconds, json.dumps(record))
    return True


def get_answer(region, key):
    raw = get_client(region).get(key)
    return json.loads(raw) if raw else None
