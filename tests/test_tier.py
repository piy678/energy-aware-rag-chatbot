from services.carbon_controller.tier import LIGHT, STANDARD, TIER_SETTINGS, choose_tier


def test_clean_grid_uses_standard_tier():
    assert choose_tier(80) == STANDARD


def test_dirty_grid_uses_light_tier():
    assert choose_tier(450) == LIGHT
    assert choose_tier(300) == LIGHT  # at the threshold counts as dirty


def test_missing_signal_uses_standard_tier():
    assert choose_tier(None) == STANDARD


def test_light_tier_has_a_smaller_answer_limit():
    assert TIER_SETTINGS[LIGHT]["max_tokens"] < TIER_SETTINGS[STANDARD]["max_tokens"]