#!/usr/bin/env bash
# Installs the pinned GrayBench developer tools into .tools/bin (project-local; git-ignored).
# Versions and SHA-256 values are pinned here and listed in deploy/VERSIONS.md.
# Each download is checked against the pinned SHA-256 before anything is installed.
# Supported platform: darwin/arm64 only (the development machine). Other platforms: add pins first.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/.tools/bin"

if [[ "$(uname -s)/$(uname -m)" != "Darwin/arm64" ]]; then
  echo "tools/install.sh: only darwin/arm64 is pinned; got $(uname -s)/$(uname -m)" >&2
  exit 1
fi

GOLANGCI_LINT_VERSION=2.15.0
GOLANGCI_LINT_SHA256=d1e409481a8ca846c4bc97e781eb5cb1bd5c23353a0b3977a1cbda1b1b6447d5
RUFF_VERSION=0.17.6
RUFF_SHA256=72a886253072cd1bb6a5978a33a5a7add848ee315a8b0f1589f164a11c26328d
KIND_VERSION=0.33.0
KIND_SHA256=0c8c7dbe5e23594a198b786c4bc13dacc101fa6196b0cb0b23a1ca44e61f4b4f
KUBECTL_VERSION=1.36.4
KUBECTL_SHA256=c9e4f713d6fee0043a3d835cca13077cda2bc0973840eb9779360df0b5bdfc69
HELM_VERSION=3.22.1
HELM_SHA256=e73da8a0b0d5193774fdff17ce6319c7436bb22ee229b45fd64f3c40368c753a

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$BIN"

# fetch URL FILE SHA256 — download into $WORK and verify, or fail.
fetch() {
  local url="$1" out="$WORK/$2" want="$3" got
  echo "download $url"
  curl -fsSL --retry 2 --max-time 300 -o "$out" "$url"
  got="$(shasum -a 256 "$out" | cut -d' ' -f1)"
  if [[ "$got" != "$want" ]]; then
    echo "SHA-256 MISMATCH for $2: want $want got $got" >&2
    exit 1
  fi
  echo "  sha256 ok  $got"
}

fetch "https://github.com/golangci/golangci-lint/releases/download/v${GOLANGCI_LINT_VERSION}/golangci-lint-${GOLANGCI_LINT_VERSION}-darwin-arm64.tar.gz" golangci-lint.tgz "$GOLANGCI_LINT_SHA256"
tar -xzf "$WORK/golangci-lint.tgz" -C "$WORK"
install -m 0755 "$WORK/golangci-lint-${GOLANGCI_LINT_VERSION}-darwin-arm64/golangci-lint" "$BIN/golangci-lint"

fetch "https://github.com/astral-sh/ruff/releases/download/${RUFF_VERSION}/ruff-aarch64-apple-darwin.tar.gz" ruff.tgz "$RUFF_SHA256"
tar -xzf "$WORK/ruff.tgz" -C "$WORK"
install -m 0755 "$WORK/ruff-aarch64-apple-darwin/ruff" "$BIN/ruff"

fetch "https://github.com/kubernetes-sigs/kind/releases/download/v${KIND_VERSION}/kind-darwin-arm64" kind "$KIND_SHA256"
install -m 0755 "$WORK/kind" "$BIN/kind"

fetch "https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/darwin/arm64/kubectl" kubectl "$KUBECTL_SHA256"
install -m 0755 "$WORK/kubectl" "$BIN/kubectl"

fetch "https://get.helm.sh/helm-v${HELM_VERSION}-darwin-arm64.tar.gz" helm.tgz "$HELM_SHA256"
tar -xzf "$WORK/helm.tgz" -C "$WORK"
install -m 0755 "$WORK/darwin-arm64/helm" "$BIN/helm"

echo "installed into $BIN:"
ls -1 "$BIN"
