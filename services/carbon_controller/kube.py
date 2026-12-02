"""Applies a placement decision to Kubernetes: patch the nodeSelector, wait, verify, roll back."""
import logging
import time

log = logging.getLogger("carbon_controller")
LABEL = "demo-region"


class KubeMover:
    """Moves one Deployment between nodes that carry the label demo-region=<region>."""

    def __init__(self, apps, core, namespace="default", deployment="rag-qa",
                 selector="app=rag-qa", timeout=180, poll=3, on_outcome=None,
                 sleep=time.sleep, clock=time.monotonic):
        self.apps, self.core = apps, core
        self.namespace, self.deployment, self.selector = namespace, deployment, selector
        self.timeout, self.poll = timeout, poll
        self.on_outcome = on_outcome or (lambda outcome: None)
        self.sleep, self.clock = sleep, clock

    def current_region(self):
        deployment = self.apps.read_namespaced_deployment(self.deployment, self.namespace)
        return (deployment.spec.template.spec.node_selector or {}).get(LABEL)

    def _patch(self, region):
        body = {"spec": {"template": {"spec": {"nodeSelector": {LABEL: region}}}}}
        self.apps.patch_namespaced_deployment(self.deployment, self.namespace, body)

    def _placed_and_ready(self, region):
        """True when the rollout is finished and every pod runs on a node of `region`."""
        deployment = self.apps.read_namespaced_deployment(self.deployment, self.namespace)
        wanted = deployment.spec.replicas or 1
        status = deployment.status
        if (status.observed_generation or 0) < deployment.metadata.generation:
            return False
        for count in (status.replicas, status.updated_replicas, status.ready_replicas):
            if (count or 0) != wanted:  # old pods still there, or new pods not ready
                return False
        pods = self.core.list_namespaced_pod(self.namespace, label_selector=self.selector).items
        running = [p for p in pods
                   if p.status.phase == "Running" and not p.metadata.deletion_timestamp]
        if len(running) != wanted:
            return False
        for pod in running:
            node = self.core.read_node(pod.spec.node_name)
            if (node.metadata.labels or {}).get(LABEL) != region:
                return False
        return True

    def _wait(self, region):
        deadline = self.clock() + self.timeout
        while self.clock() < deadline:
            if self._placed_and_ready(region):
                return True
            self.sleep(self.poll)
        return False

    def move(self, target):
        """Move to `target`. Returns "success", "rolled_back" or "failed"."""
        previous = self.current_region()
        if previous == target:
            return "success"
        log.info("moving %s from %s to %s", self.deployment, previous, target)
        try:
            self._patch(target)
            if self._wait(target):
                log.info("move to %s verified: pods ready on the new node", target)
                return self._done("success")
            log.error("rollout to %s was not ready within %s s", target, self.timeout)
        except Exception:
            log.exception("move to %s failed", target)
        return self._done(self._roll_back(previous))

    def _roll_back(self, previous):
        if not previous:
            return "failed"
        try:
            self._patch(previous)
            if self._wait(previous):
                log.warning("rolled back to %s and verified", previous)
                return "rolled_back"
        except Exception:
            log.exception("rollback to %s failed", previous)
        log.error("rollback to %s could not be verified", previous)
        return "failed"

    def _done(self, outcome):
        self.on_outcome(outcome)
        return outcome
