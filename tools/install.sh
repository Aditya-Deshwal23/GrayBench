#!/usr/bin/env bash
# Installs the pinned GrayBench developer tools into .tools/bin (project-local; git-ignored).
# Versions and SHA-256 values are pinned here and listed in deploy/VERSIONS.md.
# Each download is checked against the pinned SHA-256 before anything is installed.
# Supported platforms: darwin/arm64 (the development machine) and linux/amd64 (CI). Same versions on both; any
# other platform is refused. Other platforms: add pins first.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/.tools/bin"

GOLANGCI_LINT_VERSION=2.15.0
RUFF_VERSION=0.17.6
KIND_VERSION=0.33.0
KUBECTL_VERSION=1.36.4
HELM_VERSION=3.22.1
# Node.js: the Active LTS (v26 "Lithium") for console/web (D-046; task C2). SHA-256 from the official
# https://nodejs.org/dist/v${NODE_VERSION}/SHASUMS256.txt (accessed 2026-12-06).
NODE_VERSION=26.14.0

PLATFORM="$(uname -s)/$(uname -m)"
case "$PLATFORM" in
  Darwin/arm64)
    OS=darwin; ARCH=arm64; RUFF_TRIPLE=aarch64-apple-darwin
    GOLANGCI_LINT_SHA256=d1e409481a8ca846c4bc97e781eb5cb1bd5c23353a0b3977a1cbda1b1b6447d5
    RUFF_SHA256=72a886253072cd1bb6a5978a33a5a7add848ee315a8b0f1589f164a11c26328d
    KIND_SHA256=0c8c7dbe5e23594a198b786c4bc13dacc101fa6196b0cb0b23a1ca44e61f4b4f
    KUBECTL_SHA256=c9e4f713d6fee0043a3d835cca13077cda2bc0973840eb9779360df0b5bdfc69
    HELM_SHA256=e73da8a0b0d5193774fdff17ce6319c7436bb22ee229b45fd64f3c40368c753a
    NODE_PLATFORM=darwin-arm64
    NODE_SHA256=1c65aaa7d4f1a86e3448f09c536ea45f6e23e2ef472390eee080e9a8deb9a1fe
    ;;
  Linux/x86_64)
    OS=linux; ARCH=amd64; RUFF_TRIPLE=x86_64-unknown-linux-gnu
    GOLANGCI_LINT_SHA256=9b7fe6a6bf6334b98decf8d86b11415ea7889afdabdd1959fdce23af2a9ebcea
    RUFF_SHA256=94b33791f48cd54ab35ad673a443a5c001d3e6d87effeaba9899070b700d45f3
    KIND_SHA256=aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d
    KUBECTL_SHA256=8b8f088da2dab964f853b38464033b1be15ede2839eca751482357c45abdd05a
    HELM_SHA256=896cf63684a42a723d61c980369d6e588330927deb13676ca0d85006dd6da0ea
    NODE_PLATFORM=linux-x64
    NODE_SHA256=a7fa9204c3f21869de0e3e6658ad8fbd119ade99de373d5791c3b72a7f34341c
    ;;
  *)
    echo "tools/install.sh: only darwin/arm64 and linux/amd64 are pinned; got $PLATFORM" >&2
    exit 1
    ;;
esac

# sha256 FILE — print the SHA-256 of FILE (sha256sum on Linux, shasum on macOS).
sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$BIN"

# fetch URL FILE SHA256 — download into $WORK and verify, or fail.
fetch() {
  local url="$1" out="$WORK/$2" want="$3" got
  echo "download $url"
  curl -fsSL --retry 2 --max-time 300 -o "$out" "$url"
  got="$(sha256 "$out")"
  if [[ "$got" != "$want" ]]; then
    echo "SHA-256 MISMATCH for $2: want $want got $got" >&2
    exit 1
  fi
  echo "  sha256 ok  $got"
}

fetch "https://github.com/golangci/golangci-lint/releases/download/v${GOLANGCI_LINT_VERSION}/golangci-lint-${GOLANGCI_LINT_VERSION}-${OS}-${ARCH}.tar.gz" golangci-lint.tgz "$GOLANGCI_LINT_SHA256"
tar -xzf "$WORK/golangci-lint.tgz" -C "$WORK"
install -m 0755 "$WORK/golangci-lint-${GOLANGCI_LINT_VERSION}-${OS}-${ARCH}/golangci-lint" "$BIN/golangci-lint"

fetch "https://github.com/astral-sh/ruff/releases/download/${RUFF_VERSION}/ruff-${RUFF_TRIPLE}.tar.gz" ruff.tgz "$RUFF_SHA256"
tar -xzf "$WORK/ruff.tgz" -C "$WORK"
install -m 0755 "$WORK/ruff-${RUFF_TRIPLE}/ruff" "$BIN/ruff"

fetch "https://github.com/kubernetes-sigs/kind/releases/download/v${KIND_VERSION}/kind-${OS}-${ARCH}" kind "$KIND_SHA256"
install -m 0755 "$WORK/kind" "$BIN/kind"

fetch "https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/${OS}/${ARCH}/kubectl" kubectl "$KUBECTL_SHA256"
install -m 0755 "$WORK/kubectl" "$BIN/kubectl"

fetch "https://get.helm.sh/helm-v${HELM_VERSION}-${OS}-${ARCH}.tar.gz" helm.tgz "$HELM_SHA256"
tar -xzf "$WORK/helm.tgz" -C "$WORK"
install -m 0755 "$WORK/${OS}-${ARCH}/helm" "$BIN/helm"

# Node.js keeps its own tree (npm resolves its lib/ relative to the binary): .tools/node, plus
# node/npm/npx links in .tools/bin. The Makefile and CI put .tools/node/bin first on PATH.
fetch "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-${NODE_PLATFORM}.tar.gz" node.tgz "$NODE_SHA256"
tar -xzf "$WORK/node.tgz" -C "$WORK"
rm -rf "$ROOT/.tools/node"
mv "$WORK/node-v${NODE_VERSION}-${NODE_PLATFORM}" "$ROOT/.tools/node"
for b in node npm npx; do ln -sf "../node/bin/$b" "$BIN/$b"; done

echo "installed into $BIN:"
ls -1 "$BIN"
