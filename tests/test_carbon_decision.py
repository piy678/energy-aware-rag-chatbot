from services.carbon_controller.decision import choose_target

BOTH = ["EU", "US"]


def test_moves_to_clearly_cleaner_region():
    d = choose_target("EU", {"EU": 400, "US": 100}, BOTH, now=1000)
    assert (d.action, d.target) == ("move", "US")


def test_small_improvement_is_ignored():
    d = choose_target("EU", {"EU": 150, "US": 120}, BOTH, now=1000)
    assert d.action == "stay"


def test_cooldown_blocks_a_second_move():
    d = choose_target("EU", {"EU": 400, "US": 100}, BOTH, now=1000, last_move_at=900)
    assert d.action == "stay"
    d = choose_target("EU", {"EU": 400, "US": 100}, BOTH, now=1000, last_move_at=0)
    assert d.action == "move"


def test_never_moves_to_a_region_that_is_not_permitted():
    d = choose_target("EU", {"EU": 400, "US": 10}, ["EU"], now=1000)
    assert (d.action, d.target) == ("stay", "EU")


def test_missing_signal_keeps_placement():
    assert choose_target("EU", {"EU": None, "US": 100}, BOTH, now=1000).action == "stay"
    assert choose_target("EU", {}, BOTH, now=1000).action == "stay"


def test_law_overrides_cooldown_and_carbon():
    d = choose_target("US", {"EU": 500, "US": 10}, ["EU"], now=1000, last_move_at=999)
    assert (d.action, d.target) == ("move", "EU")


def test_equal_regions_stay_put():
    assert choose_target("US", {"EU": 200, "US": 200}, BOTH, now=1000).action == "stay"