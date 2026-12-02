import os
from dataclasses import dataclass

MIN_IMPROVEMENT = 50        # gCO2e/kWh the target must be better by (guide: 50)
COOLDOWN_SECONDS = int(os.getenv("COOLDOWN_SECONDS", "300"))  # no second move right after a move


@dataclass
class Decision:
    action: str             # "move" or "stay"
    target: str             # region the workload should run in
    reason: str


def choose_target(current, intensities, permitted, now, last_move_at=None,
                  min_improvement=MIN_IMPROVEMENT, cooldown_seconds=COOLDOWN_SECONDS):
    """Decide where the QA workload should run. Law before carbon.

    current      region the workload runs in now
    intensities  {region: gCO2e/kWh}, a missing or None value means no usable signal
    permitted    regions the policy allows (data residency)
    now          current time in seconds
    last_move_at time of the last move, or None
    """
    candidates = {r: v for r, v in intensities.items()
                  if r in permitted and v is not None}

    # 1. Law first: a workload outside the permitted regions must move, no cooldown.
    if current not in permitted:
        if not candidates:
            return Decision("stay", current, "current region not permitted but no signal: alert")
        best = min(sorted(candidates), key=lambda r: candidates[r])
        return Decision("move", best, "current region is not permitted")

    # 2. No usable signal for the current region or any other: keep placement.
    if current not in candidates:
        return Decision("stay", current, "no signal for current region: keep placement")

    best = min(sorted(candidates), key=lambda r: candidates[r])
    gain = candidates[current] - candidates[best]

    # 3. Not worth moving.
    if best == current or gain < min_improvement:
        return Decision("stay", current, f"improvement {gain} is below {min_improvement}")

    # 4. Cooldown stops flapping.
    if last_move_at is not None and now - last_move_at < cooldown_seconds:
        return Decision("stay", current, "cooling down after last move")

    return Decision("move", best, f"{best} is {gain} gCO2e/kWh cleaner")
