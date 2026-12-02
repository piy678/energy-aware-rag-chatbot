import json

from services.carbon_controller.controller import Controller
from services.carbon_controller.signal import read_signal

BOTH = ["EU", "US"]


def write(path, ts, eu, us):
    path.write_text(json.dumps({"timestamp": ts, "regions": {"EU": eu, "US": us}}))


def test_fresh_signal_is_read(tmp_path):
    p = tmp_path / "s.json"
    write(p, 1000, 400, 100)
    assert read_signal(p, now=1010) == {"EU": 400.0, "US": 100.0}


def test_stale_signal_is_ignored(tmp_path):
    p = tmp_path / "s.json"
    write(p, 1000, 400, 100)
    assert read_signal(p, now=2000) is None


def test_missing_or_broken_file_is_ignored(tmp_path):
    assert read_signal(tmp_path / "none.json", now=1) is None
    p = tmp_path / "bad.json"
    p.write_text("not json")
    assert read_signal(p, now=1) is None


def test_controller_moves_then_respects_cooldown(tmp_path):
    p = tmp_path / "s.json"
    clock = {"t": 1000.0}
    moves = []
    c = Controller(p, BOTH, "EU", apply_move=lambda t: moves.append(t) or True,
                   clock=lambda: clock["t"])

    write(p, 1000, 400, 100)
    assert c.step().action == "move"
    assert moves == ["US"] and c.current == "US"

    clock["t"] = 1060
    write(p, 1060, 100, 400)  # EU is cleaner now, but the cooldown is running
    assert c.step().action == "stay"

    clock["t"] = 1400
    write(p, 1400, 100, 400)
    assert c.step().action == "move"
    assert moves == ["US", "EU"]


def test_last_known_values_are_used_when_signal_goes_stale(tmp_path):
    p = tmp_path / "s.json"
    c = Controller(p, BOTH, "EU", clock=lambda: 1000.0)
    write(p, 1000, 100, 400)
    c.step()
    values, source = c.read_with_fallback(5000)  # file is now stale
    assert source == "last-known" and values["US"] == 400


def test_no_signal_ever_keeps_placement(tmp_path):
    c = Controller(tmp_path / "none.json", BOTH, "EU", clock=lambda: 1000.0)
    d = c.step()
    assert d.action == "stay" and c.current == "EU"


def test_failed_move_keeps_placement(tmp_path):
    p = tmp_path / "s.json"
    write(p, 1000, 400, 100)
    c = Controller(p, BOTH, "EU", apply_move=lambda t: False, clock=lambda: 1000.0)
    assert c.step().action == "stay"
    assert c.current == "EU"

def test_failed_move_starts_the_cooldown(tmp_path):
    p = tmp_path / "s.json"
    clock = {"t": 1000.0}
    calls = []
    c = Controller(p, BOTH, "EU", apply_move=lambda t: calls.append(t) and False,
                   clock=lambda: clock["t"])
    write(p, 1000, 400, 100)
    c.step()
    clock["t"] = 1060
    write(p, 1060, 400, 100)
    c.step()  # still cooling down, so no second attempt
    assert calls == ["US"]
