from types import SimpleNamespace as NS

from services.carbon_controller.kube import KubeMover, LABEL


class FakeCluster:
    """Tiny stand-in for the Kubernetes API: one Deployment, one pod, two labelled nodes."""

    def __init__(self, selector="eu-a", schedulable=("eu-a", "eu-b")):
        self.selector = selector
        self.schedulable = schedulable
        self.generation = 1
        self.patches = []

    # Apps API
    def read_namespaced_deployment(self, name, namespace):
        ready = self.selector in self.schedulable
        count = 1 if ready else 0
        return NS(
            metadata=NS(generation=self.generation),
            spec=NS(replicas=1, template=NS(spec=NS(node_selector={LABEL: self.selector}))),
            status=NS(observed_generation=self.generation, replicas=1 if ready else 2,
                      updated_replicas=count, ready_replicas=count))

    def patch_namespaced_deployment(self, name, namespace, body):
        self.patches.append(body)
        self.selector = body["spec"]["template"]["spec"]["nodeSelector"][LABEL]
        self.generation += 1

    # Core API
    def list_namespaced_pod(self, namespace, label_selector=None):
        pod = NS(status=NS(phase="Running"), metadata=NS(deletion_timestamp=None),
                 spec=NS(node_name="node-" + self.selector))
        return NS(items=[pod] if self.selector in self.schedulable else [])

    def read_node(self, name):
        return NS(metadata=NS(labels={LABEL: name.replace("node-", "")}))


def make(cluster, outcomes):
    return KubeMover(cluster, cluster, timeout=10, poll=1, on_outcome=outcomes.append,
                     sleep=lambda s: ticker.append(s), clock=clock_factory())


ticker = []


def clock_factory():
    state = {"t": 0.0}

    def clock():
        state["t"] += 1.0
        return state["t"]
    return clock


def test_successful_move_patches_node_selector_and_is_verified():
    cluster, outcomes = FakeCluster(), []
    assert make(cluster, outcomes).move("eu-b") == "success"
    assert cluster.patches == [{"spec": {"template": {"spec": {"nodeSelector": {LABEL: "eu-b"}}}}}]
    assert outcomes == ["success"]


def test_move_to_the_current_region_does_nothing():
    cluster, outcomes = FakeCluster(), []
    assert make(cluster, outcomes).move("eu-a") == "success"
    assert cluster.patches == [] and outcomes == []


def test_failed_rollout_is_rolled_back_and_verified():
    cluster, outcomes = FakeCluster(schedulable=("eu-a",)), []  # eu-b cannot start the pod
    assert make(cluster, outcomes).move("eu-b") == "rolled_back"
    assert cluster.selector == "eu-a"  # back on the previous node
    assert outcomes == ["rolled_back"]


def test_api_error_is_rolled_back():
    cluster, outcomes = FakeCluster(), []
    original = cluster.patch_namespaced_deployment
    calls = {"n": 0}

    def flaky(name, namespace, body):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("api down")
        original(name, namespace, body)

    cluster.patch_namespaced_deployment = flaky
    assert make(cluster, outcomes).move("eu-b") == "rolled_back"
    assert cluster.selector == "eu-a"
