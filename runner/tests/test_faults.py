import base64
from typing import Any

from graybench_runner import faults, kube
from graybench_runner.faults import FaultAdminClient


class FakeTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, dict[str, Any] | None]] = []

    def request(
        self,
        method: str,
        url: str,
        token: str,
        body: dict[str, Any] | None = None,
    ) -> object:
        self.calls.append((method, url, token, body))
        return {"ok": True}


def test_typed_fault_admin_client() -> None:
    transport = FakeTransport()
    client = FaultAdminClient("http://127.0.0.1:1234", "secret", transport)
    assert client.start("F-CPU", {"base": 1}, 300, 60000) == {"ok": True}
    assert client.stop("F-CPU") == {"ok": True}
    assert client.status() == {"ok": True}
    assert client.run_switch("run-1") == {"ok": True}
    assert client.run_status() == {"ok": True}
    assert client.receipt_status() == {"ok": True}
    assert transport.calls[0][0:3] == (
        "POST",
        "http://127.0.0.1:1234/v1/faults/F-CPU/start",
        "secret",
    )
    assert transport.calls[4][0:3] == (
        "GET",
        "http://127.0.0.1:1234/v1/run",
        "secret",
    )


def test_faultd_token_is_read_via_kubectl_wrapper() -> None:
    class FakeKubectl(kube.Kubectl):
        def __init__(self) -> None:
            super().__init__(binary="kubectl")
            self.args: tuple[str, ...] = ()

        def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
            self.args = args
            assert read_only
            assert timeout_s == 15
            return base64.b64encode(b"token-sentinel").decode("ascii")

    kubectl = FakeKubectl()
    assert faults.read_faultd_token(kubectl) == "token-sentinel"
    assert kubectl.args[:3] == ("--request-timeout=10s", "-n", "graybench")
