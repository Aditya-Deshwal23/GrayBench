"""Typed testbed client for the svc faultd admin API."""

from __future__ import annotations

import base64
import json
from typing import Protocol
from urllib import request

from graybench_runner import kube


class Transport(Protocol):
    def request(
        self, method: str, url: str, token: str, body: dict[str, object] | None = None
    ) -> object: ...


class HTTPTransport:
    def __init__(self, timeout_s: float = 2.0) -> None:
        self.timeout_s = timeout_s

    def request(
        self,
        method: str,
        url: str,
        token: str,
        body: dict[str, object] | None = None,
    ) -> object:
        data = None
        headers = {"Authorization": f"Bearer {token}"}
        if body is not None:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url, data=data, headers=headers, method=method)
        with request.urlopen(req, timeout=self.timeout_s) as response:
            return json.loads(response.read().decode("utf-8"))


class FaultAdminClient:
    def __init__(self, base_url: str, token: str, transport: Transport) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.transport = transport

    def start(
        self,
        fault_id: str,
        params: dict[str, object] | None,
        ramp_ms: int,
        max_duration_ms: int,
    ) -> object:
        return self.transport.request(
            "POST",
            f"{self.base_url}/v1/faults/{fault_id}/start",
            self.token,
            {"params": params or {}, "ramp_ms": ramp_ms, "max_duration_ms": max_duration_ms},
        )

    def stop(self, fault_id: str) -> object:
        return self.transport.request(
            "POST",
            f"{self.base_url}/v1/faults/{fault_id}/stop",
            self.token,
            {},
        )

    def status(self) -> object:
        return self.transport.request("GET", f"{self.base_url}/v1/faults", self.token)

    def run_switch(self, run_id: str) -> object:
        return self.transport.request(
            "POST",
            f"{self.base_url}/v1/run",
            self.token,
            {"run_id": run_id},
        )

    def run_status(self) -> object:
        return self.transport.request("GET", f"{self.base_url}/v1/run", self.token)

    def receipt_status(self) -> object:
        return self.transport.request("GET", f"{self.base_url}/v1/receipt-log", self.token)


def read_faultd_token(kubectl: kube.Kubectl, namespace: str = "graybench") -> str:
    encoded = kubectl.run(
        "--request-timeout=10s",
        "-n",
        namespace,
        "get",
        "secret",
        "faultd-token",
        "-o",
        "jsonpath={.data.token}",
        read_only=True,
        timeout_s=15,
    )
    token = base64.b64decode(encoded).decode("utf-8").strip()
    if not token:
        raise ValueError("faultd token secret is empty")
    return token
