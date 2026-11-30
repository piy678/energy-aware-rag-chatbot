import pytest

from shared import policy


def test_line_staff_cannot_read_manager_documents():
    ben = policy.authorized_documents("ben")
    anna = policy.authorized_documents("anna")
    assert "hr-salaries-eu" not in ben
    assert "pricing-global" not in ben
    assert "hr-salaries-eu" in anna
    assert "pricing-global" in anna


def test_regional_documents_stay_in_their_region():
    assert "sales-training-us" not in policy.authorized_documents("anna")
    assert "sales-training-eu" not in policy.authorized_documents("dana")


def test_global_documents_are_visible_in_both_regions():
    assert "pricing-global" in policy.authorized_documents("anna")
    assert "pricing-global" in policy.authorized_documents("carl")


def test_allowed_regions():
    assert policy.allowed_regions("ben") == ["EU"]
    assert policy.allowed_regions("dana") == ["US"]
    assert policy.regions_for_documents(["company-policy", "pricing-global"]) == ["EU", "US"]
    assert policy.regions_for_documents([]) == []


def test_scope_fingerprint():
    assert policy.scope_fingerprint("ben") == policy.scope_fingerprint("emil")
    assert policy.scope_fingerprint("ben") != policy.scope_fingerprint("anna")
    assert policy.scope_fingerprint("ben") != policy.scope_fingerprint("dana")


def test_ttl_uses_most_restrictive_source():
    assert policy.cache_ttl_seconds(["sales-training-eu"]) == 7 * 24 * 3600
    assert policy.cache_ttl_seconds(["campaign-eu", "pricing-global"]) == 24 * 3600
    assert policy.cache_ttl_seconds(["campaign-eu", "hr-salaries-eu"]) == 0


def test_can_access_checks_every_source():
    assert policy.can_access("anna", ["pricing-global", "hr-salaries-eu"])
    assert not policy.can_access("ben", ["company-policy", "hr-salaries-eu"])


def test_unknown_user_is_rejected():
    with pytest.raises(policy.UnknownUser):
        policy.authorized_documents("mallory")