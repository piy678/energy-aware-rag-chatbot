import logging
import os
import time

from services.carbon_controller.decision import Decision, choose_target
from services.carbon_controller.signal import read_signal
from shared import policy

log = logging.getLogger("carbon_controller")
INTERVAL_SECONDS = 60


class Controller:
    def __init__(self, signal_path, permitted, current, apply_move=None,
                 read=read_signal, clock=time.time):
        self.signal_path = signal_path
        self.permitted = permitted
        self.current = current
        self.apply_move = apply_move or (lambda target: True)  # later: Kubernetes patch
        self.read = read
        self.clock = clock
        self.last_known = None
        self.last_move_at = None

    def read_with_fallback(self, now):
        """Try twice, then use the last known values, else nothing."""
        for _ in range(2):
            values = self.read(self.signal_path, now)
            if values:
                self.last_known = values
                return values, "fresh"
        if self.last_known:
            return self.last_known, "last-known"
        return None, "none"

    def step(self):
        now = self.clock()
        values, source = self.read_with_fallback(now)
        if values is None:
            log.warning("no carbon signal, keeping placement in %s", self.current)
            return Decision("stay", self.current, "no signal: keep placement")

        decision = choose_target(self.current, values, self.permitted, now, self.last_move_at)
        if decision.action == "move":
            if self.apply_move(decision.target):
                self.current = decision.target
                self.last_move_at = now
            else:
                log.error("move to %s failed, keeping placement", decision.target)
                return Decision("stay", self.current, "move failed: keep placement")
        log.info("%s -> %s (%s, signal: %s)", decision.action, decision.target,
                 decision.reason, source)
        return decision

    def run_forever(self, interval=INTERVAL_SECONDS):
        while True:  # never a one-time decision
            self.step()
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    path = os.getenv("CARBON_SIGNAL_FILE", "carbon_signal.json")
    Controller(path, list(policy.ALL_REGIONS), current="EU").run_forever()