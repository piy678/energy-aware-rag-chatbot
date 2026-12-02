import logging
import os
import time

from prometheus_client import Counter, Gauge, start_http_server

from services.carbon_controller.decision import Decision, choose_target
from services.carbon_controller.signal import read_signal
from shared import policy

log = logging.getLogger("carbon_controller")
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))

INTENSITY = Gauge("rag_carbon_intensity", "Simulated carbon intensity (gCO2e/kWh)", ["region"])
RELOCATIONS = Counter("rag_workload_relocations_total", "Workload moves by outcome", ["outcome"])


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

        for region, value in values.items():
            INTENSITY.labels(region=region).set(value)

        decision = choose_target(self.current, values, self.permitted, now, self.last_move_at)
        if decision.action == "move":
            if self.apply_move(decision.target):
                self.current = decision.target
                self.last_move_at = now
            else:
                self.last_move_at = now  # a failed move also starts the cooldown
                log.error("move to %s failed, keeping placement", decision.target)
                return Decision("stay", self.current, "move failed: keep placement")
        log.info("%s -> %s (%s, signal: %s)", decision.action, decision.target,
                 decision.reason, source)
        return decision

    def run_forever(self, interval=INTERVAL_SECONDS):
        while True:  # never a one-time decision
            self.step()
            time.sleep(interval)


def build_from_env():
    """Inside Kubernetes: move the Deployment between nodes. Elsewhere: log decisions only."""
    path = os.getenv("CARBON_SIGNAL_FILE", "carbon_signal.json")
    if not os.getenv("KUBERNETES_SERVICE_HOST"):
        return Controller(path, list(policy.ALL_REGIONS), current="EU")

    from kubernetes import client, config
    from services.carbon_controller.kube import KubeMover

    config.load_incluster_config()
    mover = KubeMover(
        client.AppsV1Api(), client.CoreV1Api(),
        namespace=os.getenv("NAMESPACE", "default"),
        deployment=os.getenv("TARGET_DEPLOYMENT", "rag-qa"),
        selector=os.getenv("TARGET_SELECTOR", "app=rag-qa"),
        timeout=int(os.getenv("ROLLOUT_TIMEOUT_SECONDS", "180")),
        on_outcome=lambda outcome: RELOCATIONS.labels(outcome=outcome).inc(),
    )
    # Regions the policy allows. A prohibited node (for example us-a) is simply not listed.
    permitted = [r for r in os.getenv("PERMITTED_REGIONS", "eu-a,eu-b").split(",") if r]
    current = mover.current_region() or permitted[0]
    log.info("permitted=%s, current placement=%s", permitted, current)
    return Controller(path, permitted, current, apply_move=lambda t: mover.move(t) == "success")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    start_http_server(int(os.getenv("METRICS_PORT", "9100")))
    build_from_env().run_forever()
