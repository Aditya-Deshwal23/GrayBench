# GrayBench monorepo. Pinned versions: deploy/VERSIONS.md.
# Never pushes anything anywhere (CLAUDE.md, standing rule 1).

# Pinned tools live in .tools/bin (installed by `make tools`, i.e. tools/install.sh).
TOOLS_BIN     := $(CURDIR)/.tools/bin

GO            ?= go
PYTHON        ?= python3
GOLANGCI_LINT ?= $(TOOLS_BIN)/golangci-lint
RUFF          ?= $(TOOLS_BIN)/ruff
KIND          ?= $(TOOLS_BIN)/kind
HELM          ?= $(TOOLS_BIN)/helm
KUBECTL       ?= $(TOOLS_BIN)/kubectl

# Use the locally installed Go toolchain only; never download another one.
export GOTOOLCHAIN := local

GO_CMDS     := service loadgen faultd
BIN_DIR     := bin
EG_VERSION  := v1.9.4
KIND_CONFIG := deploy/kind/cluster.yaml

.PHONY: help tools tool-versions build test lint fmt clean up down verify-frozen

help:
	@echo "tools  - install pinned golangci-lint, ruff, kind, kubectl, helm into .tools/bin (SHA-256 checked)"
	@echo "tool-versions - print the versions of the installed tools"
	@echo "build  - compile Go commands into $(BIN_DIR)/ and byte-compile runner/"
	@echo "test   - go test ./... and the runner unittest suite"
	@echo "lint   - golangci-lint v2.15.0 and ruff 0.17.6 (must be installed)"
	@echo "fmt    - format Go (gofmt) and Python (ruff format)"
	@echo "verify-frozen - check every frozen file (sim/PROVENANCE.json, PREREG5, FREEZE5, FREEZE3, PREREG4, AUDIT6)"
	@echo "up / down - idempotent testbed bring-up / tear-down (scripts/up.sh, scripts/down.sh; need Docker)"

tools:
	./tools/install.sh

tool-versions:
	@$(GO) version
	@$(PYTHON) --version
	@$(GOLANGCI_LINT) --version
	@$(RUFF) --version
	@$(KIND) version
	@$(KUBECTL) version --client
	@$(HELM) version --short

build:
	@mkdir -p $(BIN_DIR)
	@for c in $(GO_CMDS); do \
		echo "go build -o $(BIN_DIR)/$$c ./$$c"; \
		$(GO) build -o $(BIN_DIR)/$$c ./$$c || exit 1; \
	done
	$(PYTHON) -m compileall -q runner

test:
	$(GO) test ./...
	$(PYTHON) -m unittest discover -s runner/tests -t . -v
	$(PYTHON) -m unittest discover -s experiments/b0/tests -t experiments/b0 -v

lint:
	$(GOLANGCI_LINT) run ./...
	$(RUFF) check .
	$(RUFF) format --check .

# Formats only GrayBench's own code (the packages in GO_CMDS; ruff is limited by pyproject.toml).
# evidence/, sim/ and docs/ are frozen and must never be formatted:
# `golangci-lint fmt ./...` would also rewrite evidence/gobench (a separate module).
GO_FMT_PKGS := $(foreach c,$(GO_CMDS),./$(c)/...)

fmt:
	$(GOLANGCI_LINT) fmt $(GO_FMT_PKGS)
	$(RUFF) format .

clean:
	rm -rf $(BIN_DIR)
	find runner -name __pycache__ -type d -prune -exec rm -rf {} +

# Testbed lifecycle. Both scripts are idempotent; versions are pinned inside them and in
# deploy/VERSIONS.md (EG $(EG_VERSION), cluster config $(KIND_CONFIG)).
up:
	./scripts/up.sh

down:
	./scripts/down.sh

# Frozen-file integrity (R1). Standard library only; exit code 0 only if every check passes.
verify-frozen:
	python3 -I tools/verify_frozen.py
