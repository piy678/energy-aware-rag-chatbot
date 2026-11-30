import json

MAX_AGE_SECONDS = 300  # a signal older than this counts as stale


def read_signal(path, now, max_age=MAX_AGE_SECONDS):
    """Read the simulated carbon signal: {"timestamp": ..., "regions": {"EU": gCO2e/kWh, ...}}.

    Returns {region: value}, or None if the file is missing, broken or stale.
    """
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if now - float(data["timestamp"]) > max_age:
            return None
        values = {r: float(v) for r, v in data["regions"].items() if v is not None}
        return values or None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None