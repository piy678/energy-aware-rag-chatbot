import hashlib
import json

POLICY_REVISION = "p1"  # bump when roles or documents change
ALL_REGIONS = ["EU", "US"]

# Synthetic demo data only.
USERS = {
    "anna": {"role": "senior_manager", "region": "EU"},
    "ben": {"role": "line_staff", "region": "EU"},
    "emil": {"role": "line_staff", "region": "EU"},
    "carl": {"role": "senior_manager", "region": "US"},
    "dana": {"role": "line_staff", "region": "US"},
}

# scope "global": any region may read it (if the role allows).
# scope "regional": only users in the document's own region.
DOCUMENTS = {
    "company-policy": {"region": "EU", "scope": "global", "allowed_roles": ["line_staff", "senior_manager"], "category": "company_policy"},
    "pricing-global": {"region": "EU", "scope": "global", "allowed_roles": ["senior_manager"], "category": "pricing"},
    "sales-training-eu": {"region": "EU", "scope": "regional", "allowed_roles": ["line_staff", "senior_manager"], "category": "sales_training"},
    "campaign-eu": {"region": "EU", "scope": "regional", "allowed_roles": ["line_staff", "senior_manager"], "category": "campaign"},
    "hr-salaries-eu": {"region": "EU", "scope": "regional", "allowed_roles": ["senior_manager"], "category": "hr_personal"},
    "sales-training-us": {"region": "US", "scope": "regional", "allowed_roles": ["line_staff", "senior_manager"], "category": "sales_training"},
    "unreleased-product-us": {"region": "US", "scope": "regional", "allowed_roles": ["senior_manager"], "category": "unreleased_product"},
}

# Example TTLs from the project assumptions. 0 means never cache.
DAY = 24 * 3600
CATEGORY_TTL_SECONDS = {
    "sales_training": 7 * DAY,
    "company_policy": 7 * DAY,
    "campaign": 48 * 3600,
    "pricing": 24 * 3600,
    "unreleased_product": 0,
    "hr_personal": 0,
}


class UnknownUser(Exception):
    pass


def get_user(user_id):
    try:
        return USERS[user_id]
    except KeyError:
        raise UnknownUser(user_id)


def _can_read(user, doc):
    if user["role"] not in doc["allowed_roles"]:
        return False
    if doc["scope"] == "global":
        return True
    return doc["region"] == user["region"]  # regional data stays in its region


def authorized_documents(user_id):
    user = get_user(user_id)
    return sorted(d for d, doc in DOCUMENTS.items() if _can_read(user, doc))


def can_access(user_id, doc_ids):
    """Used on every cache hit: may this user see ALL sources of the answer?"""
    allowed = set(authorized_documents(user_id))
    return all(d in allowed for d in doc_ids)


def regions_for_documents(doc_ids):
    """Regional documents pin the question to their region; global-only may use any."""
    if not doc_ids:
        return []
    regional = {DOCUMENTS[d]["region"] for d in doc_ids if DOCUMENTS[d]["scope"] == "regional"}
    return sorted(regional) if regional else list(ALL_REGIONS)


def allowed_regions(user_id):
    return regions_for_documents(authorized_documents(user_id))


def scope_fingerprint(user_id):
    """Users with the same role and readable documents share cached answers."""
    user = get_user(user_id)
    payload = [user["role"], authorized_documents(user_id)]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:16]


def cache_ttl_seconds(doc_ids):
    """The most restrictive source decides. Any 0 means the answer is never cached."""
    ttls = [CATEGORY_TTL_SECONDS[DOCUMENTS[d]["category"]] for d in doc_ids]
    return min(ttls) if ttls else 0