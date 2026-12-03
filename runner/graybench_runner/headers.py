"""Python mirror of internal/feedback/headers.go (P-M1.3).

EARLY_REMOVED_REQUEST_HEADERS is the list the Gateway's ClientTrafficPolicy removes with
spec.headers.earlyRequestHeaders.remove before routing (architecture amendment A7; threats T1-T2):
the override header and every x-graybench-* header name, as exact names (the EG v1.9 API documents
no prefix match, deploy/EG_V1_9_4_DOC_CHECK.md row P2-4). The Go list is canonical;
runner/tests/test_headers_xlang.py checks that both lists agree. Change both in the same commit.
"""

from __future__ import annotations

HEADER_DESTINATION_ENDPOINT = "x-gateway-destination-endpoint"
HEADER_CLASS = "x-graybench-class"
HEADER_FEEDBACK = "x-graybench-feedback"
HEADER_POD = "x-graybench-pod"

EARLY_REMOVED_REQUEST_HEADERS: tuple[str, ...] = (
    HEADER_DESTINATION_ENDPOINT,
    HEADER_CLASS,
    HEADER_FEEDBACK,
    HEADER_POD,
)
