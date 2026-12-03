# GrayBench Go binaries (P-M1.6): one static binary on distroless/static, non-root (brief §R3 "Images").
# Built by `make images`: the binary is cross-compiled on the host (CGO_ENABLED=0, -trimpath) into the build context,
# so this file needs no Go image. The base is pinned by its multi-arch index digest (deploy/VERSIONS.md, "M1.6").
# The image has no ENTRYPOINT (Dockerfile ARGs do not expand in it): the Pod spec names the command, e.g. ["/loadgen"].
# Read-only root filesystem, requests = limits and the seccomp profile are set in the Pod spec
# (deploy/testbed/templates/loadgen-job.yaml).
FROM gcr.io/distroless/static-debian13:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5
ARG BIN
COPY --chmod=0555 ${BIN} /${BIN}
USER 65532:65532
