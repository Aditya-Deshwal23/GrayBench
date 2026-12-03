"""Deterministic reference controller for CAPS-LB.

This is deliberately small and executable.  It models a per-gateway controller
that will only learn a service-time residual from a backend-attested server
start timestamp, never from a gateway-local inflight count.  Certificates are
an interface contract, not simulator ground truth.
"""
from __future__ import annotations
from collections import defaultdict, deque
from dataclasses import dataclass
import math
from statistics import median


@dataclass(frozen=True)
class Certificate:
    backend: str
    issued_ms: int
    capacity: int
    inflight: int
    epoch: int
    verified: bool = True


@dataclass(frozen=True)
class Observation:
    backend: str
    request_class: str
    dispatched_ms: int
    server_start_ms: int | None
    completed_ms: int
    certificate_epoch: int


class CapsController:
    """A bounded, fail-open controller.

    The reference uses a log-EWMA residual over queue-free, server-attested
    samples.  Hard exclusion needs three consecutive control epochs, nine
    samples, an available receiving capacity certificate and a peer-relative
    residual.  Stale/unverified data results in ordinary least-inflight
    selection; it can never cause a hard action.
    """
    def __init__(self, classes, *, cert_ttl_ms=2_000, reserve_slots=1,
                 max_excluded_fraction=.5, max_shift_fraction=.10,
                 ewma=.25, min_samples=9, bad_epochs=3, threshold=math.log(1.8)):
        self.classes = set(classes)
        self.cert_ttl_ms, self.reserve_slots = cert_ttl_ms, reserve_slots
        self.max_excluded_fraction, self.max_shift_fraction = max_excluded_fraction, max_shift_fraction
        self.ewma, self.min_samples, self.bad_epochs, self.threshold = ewma, min_samples, bad_epochs, threshold
        self.certificates: dict[str, Certificate] = {}
        self.mean = defaultdict(float); self.count = defaultdict(int); self.bad = defaultdict(int)
        self.excluded: set[tuple[str, str]] = set()
        self.window = defaultdict(lambda: deque())
        self.events: list[tuple[str, str, str]] = []

    def update_certificate(self, cert: Certificate) -> None:
        if cert.verified and cert.capacity >= 0 and 0 <= cert.inflight:
            prior = self.certificates.get(cert.backend)
            if prior is None or cert.epoch >= prior.epoch:
                self.certificates[cert.backend] = cert

    def _fresh(self, backend: str, now_ms: int) -> bool:
        c = self.certificates.get(backend)
        return bool(c and c.verified and now_ms - c.issued_ms <= self.cert_ttl_ms)

    def eligible(self, request_class: str, backends, now_ms: int):
        """Endpoints that are safe receiving candidates.  Empty means callers
        must fail open to their native policy rather than force a choice."""
        return [b for b in backends if self._fresh(b, now_ms)
                and self.certificates[b].capacity - self.certificates[b].inflight > self.reserve_slots
                and (b, request_class) not in self.excluded]

    def observe(self, o: Observation, healthy_service_ms: float) -> bool:
        """Ingest only backend-attested queue-free service time.

        `server_start_ms == dispatched_ms` is the explicit contract in this
        reference model.  The real implementation uses a monotonic server
        ingress/start pair rather than wall clocks.  A delayed start is useful
        for queue metrics but is *not* cell-attribution evidence.
        """
        if o.request_class not in self.classes or o.server_start_ms is None:
            return False
        cert = self.certificates.get(o.backend)
        if not cert or not cert.verified or cert.epoch != o.certificate_epoch:
            return False
        if o.server_start_ms != o.dispatched_ms or o.completed_ms <= o.server_start_ms:
            return False
        key = (o.backend, o.request_class)
        residual = math.log((o.completed_ms - o.server_start_ms) / healthy_service_ms)
        self.mean[key] += self.ewma * (residual - self.mean[key])
        self.count[key] += 1
        return True

    def reconcile(self, request_class: str, backends, now_ms: int) -> None:
        """Apply or roll back exclusion after capacity, peer, and evidence gates."""
        fresh = [b for b in backends if self._fresh(b, now_ms)]
        if len(fresh) < 3:
            return
        values = [self.mean[(b, request_class)] for b in fresh if self.count[(b, request_class)] >= self.min_samples]
        if len(values) < 3:
            return
        peer = median(values)
        fleet_bad = sum(v - peer > self.threshold for v in values) >= math.ceil(len(values) / 2)
        for b in fresh:
            key = (b, request_class); degraded = self.count[key] >= self.min_samples and self.mean[key] - peer > self.threshold
            if fleet_bad:
                degraded = False
            self.bad[key] = self.bad[key] + 1 if degraded else 0
            if key not in self.excluded and self.bad[key] >= self.bad_epochs:
                # Never isolate >= configured fraction and require a certified receiver.
                limit = math.floor(len(fresh) * self.max_excluded_fraction)
                if sum((x, request_class) in self.excluded for x in fresh) < limit and self.eligible(request_class, fresh, now_ms):
                    self.excluded.add(key); self.events.append(("exclude", b, request_class))
            elif key in self.excluded and not degraded:
                self.excluded.remove(key); self.events.append(("reintegrate", b, request_class))

    def choose(self, request_class: str, backends, now_ms: int) -> str | None:
        """Return a bounded safe candidate, or None for the gateway fail-open path."""
        candidates = self.eligible(request_class, backends, now_ms)
        if not candidates:
            return None
        # Low residual first; capacity is an explicit tie-breaker.  Per-window
        # movement is capped by allowing no candidate to receive >10% above an
        # equal share of the last 100 choices.
        hist = self.window[request_class]
        while hist and hist[0][0] < now_ms - 1_000: hist.popleft()
        counts = defaultdict(int)
        for _, b in hist: counts[b] += 1
        ceiling = math.ceil(max(1, len(hist)) / len(candidates) * (1 + self.max_shift_fraction))
        bounded = [b for b in candidates if counts[b] < ceiling] or candidates
        chosen = min(bounded, key=lambda b: (self.mean[(b, request_class)], self.certificates[b].inflight, b))
        hist.append((now_ms, chosen))
        return chosen
