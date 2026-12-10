# GrayBench monorepo. Pinned versions: deploy/VERSIONS.md. Targets: brief §R4 (decision D-025).
# No target pushes anything, and no target writes into sim/ (except sim/golden/: make sim-parity) or docs/.

# Pinned tools live in .tools/bin (installed by `make tools`, i.e. tools/install.sh).
TOOLS_BIN     := $(CURDIR)/.tools/bin

GO            ?= go
# Python 3.13.18 in the project virtualenv (decision D-024). Create it once:
#   python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev,console]' -r sim/requirements-frozen.txt
VENV          := $(CURDIR)/.venv
PY            ?= $(VENV)/bin/python
GOLANGCI_LINT ?= $(TOOLS_BIN)/golangci-lint
RUFF          ?= $(TOOLS_BIN)/ruff
KIND          ?= $(TOOLS_BIN)/kind
HELM          ?= $(TOOLS_BIN)/helm
KUBECTL       ?= $(TOOLS_BIN)/kubectl
NODE_BIN      := $(CURDIR)/.tools/node/bin
WEB           := console/web
# npm and the scripts it runs use the pinned Node.js (tools/install.sh), never a system node.
NPM           := PATH="$(NODE_BIN):$$PATH" $(NODE_BIN)/npm --prefix $(WEB)

# Use the locally installed Go toolchain only; never download another one.
export GOTOOLCHAIN := local

GO_CMDS     := svc picker loadgen
BIN_DIR     := bin
EG_VERSION  := v1.9.4
KIND_CONFIG := deploy/kind/cluster.yaml
B0_DIR      := experiments/b0-realism
GATE_A_DIR  := experiments/gate-a

# Container images (P-M1.6; svc since P-M1.3; picker since P-M5.1, built with the testbed tag below).
# The binary is cross-compiled for the Docker server's architecture (kind runs there), then copied onto the pinned
# distroless/static base (deploy/images/go-static.Dockerfile, deploy/VERSIONS.md) and loaded into the kind cluster.
IMAGES       := loadgen svc picker
KIND_CLUSTER := graybench
IMAGE_DIR    := $(BIN_DIR)/image

# Testbed-only picker hooks (--inject-delay-ms, --debug-received-headers) exist only with this build tag (P-M5.1,
# D-037); make test and make lint also run these packages with it, and make images builds the picker image with it.
TESTBED_TAG  := graybench_testbed
TESTBED_PKGS := ./internal/picker/... ./cmd/picker/...

# Only GrayBench's own Go code. sim/ and docs/ are frozen and never formatted:
# `golangci-lint fmt ./...` would also rewrite sim/gobench (a separate module).
GO_OWN_DIRS := cmd internal
GO_FMT_PKGS := $(foreach d,$(GO_OWN_DIRS),./$(d)/...)

# The frozen suites must not leave bytecode or caches inside sim/.
SIM_ENV     := PYTHONDONTWRITEBYTECODE=1

.PHONY: help tools tool-versions build test lint fmt fmt-check golden verify-frozen design-check demo-data design-explorations sim-test sim-parity \
	check console-api console-openapi web-deps web-check console-web console console-e2e console-screens \
	kind-up kind-down up down it images deploy-testbed clean venv-check

help:
	@echo "tools          - install pinned golangci-lint, ruff, kind, kubectl, helm into .tools/bin (SHA-256 checked)"
	@echo "tool-versions  - print the versions of the installed tools"
	@echo "build          - compile cmd/{$(GO_CMDS)} into $(BIN_DIR)/ and byte-compile the runner"
	@echo "test           - go test -race; pytest runner, tools/it, tools/design, console/api, $(B0_DIR), $(GATE_A_DIR) tests (needs .venv)"
	@echo "lint           - golangci-lint, ruff check, mypy (strict: graybench_runner, gate-a tally, design check, console/api), helm"
	@echo "fmt / fmt-check - format / check formatting of own code only (cmd, internal, ruff include list)"
	@echo "golden         - regenerate the C3-CG2.1 golden vectors in a temp dir, compare with sim/golden/vectors; Go parity"
	@echo "verify-frozen  - check every frozen file (sim/PROVENANCE.json, PREREG5, FREEZE5, FREEZE3, PREREG4, AUDIT6)"
	@echo "design-explorations - stage-1 design prototypes: embed demo data, take screenshots (D-056)"
	@echo "demo-data      - console demo fixtures from the recorded runs and sim/gb5 (needs .graybench-data; D-056)"
	@echo "sim-test       - frozen suites in .venv: sim/frozen (unittest), sim/gb5 and sim/audit6 (pytest); sim/golden tests"
	@echo "design-check   - WCAG 2.2 contrast of docs/design/tokens.json (tools/design/contrast.py; Switchyard, D-067)"
	@echo "check          - fmt-check lint test golden verify-frozen design-check"
	@echo "console-api    - console API on http://127.0.0.1:8787 (GET endpoints + the Testbed run start, D-067; docs at /docs)"
	@echo "console-openapi - export console/api/openapi.json (sorted keys) and check it matches the app"
	@echo "web-check      - console/web: format:check, lint, typecheck, unit tests, client + token drift (in check)"
	@echo "console-web    - console API + Vite dev server on http://127.0.0.1:5173 (WEB_PORT=… to change)"
	@echo "console        - build console/web, then API + vite preview on http://127.0.0.1:4173; Ctrl+C stops both"
	@echo "console-e2e    - Playwright (chromium) + axe against API + vite preview (builds first)"
	@echo "console-screens - Playwright screenshots of five console pages, both themes, into docs/design/screens/"
	@echo "kind-up / kind-down (aliases up / down) - idempotent testbed bring-up / tear-down (need Docker)"
	@echo "it TEST=<name> - run tools/it/test_<name>.sh on kind"
	@echo "images         - build the images ($(IMAGES)) on distroless/static and load them into kind $(KIND_CLUSTER)"
	@echo "deploy-testbed - images + helm upgrade --install (profile testbed) + generated routes (needs kind-up);"
	@echo "                 TESTBED_PROFILE=m4 TESTBED_HOST=<mac-m5|cs-epyc7763> adds the 4-CPU overlay"
	@echo "                 values-testbed-m4.yaml and the host calibration values-host-<host>.yaml (D-053, D-058)"
	@echo "clean          - remove $(BIN_DIR)/ and runner bytecode"

tools:
	./tools/install.sh

venv-check:
	@test -x "$(PY)" || { echo "missing $(PY) — create it: python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev,console]' -r sim/requirements-frozen.txt" >&2; exit 1; }

tool-versions: venv-check
	@$(GO) version
	@$(PY) --version
	@$(GOLANGCI_LINT) --version
	@$(RUFF) --version
	@$(KIND) version
	@$(KUBECTL) version --client
	@$(HELM) version --short

build: venv-check
	@mkdir -p $(BIN_DIR)
	@for c in $(GO_CMDS); do \
		echo "go build -o $(BIN_DIR)/$$c ./cmd/$$c"; \
		$(GO) build -o $(BIN_DIR)/$$c ./cmd/$$c || exit 1; \
	done
	$(PY) -m compileall -q runner/graybench_runner

test: venv-check
	$(GO) test ./... -race -count=1
	$(GO) test -race -count=1 -tags $(TESTBED_TAG) $(TESTBED_PKGS)
	$(PY) -m pytest -q -p no:cacheprovider runner/tests
	$(PY) -m pytest -q -p no:cacheprovider tools/it/tests
	$(PY) -m pytest -q -p no:cacheprovider tools/design/tests
	$(PY) -m pytest -q -p no:cacheprovider tools/console/tests
	$(PY) -m pytest -q -p no:cacheprovider console/api/tests
	cd $(B0_DIR) && $(PY) -m pytest -q -p no:cacheprovider tests
	cd $(GATE_A_DIR) && $(PY) -m pytest -q -p no:cacheprovider tests

# helm lint + helm template of the testbed profile (code-standards §10); the product profile must refuse to render
# until P-M7.5.
CHART       := deploy/helm/graybench
CHART_ARGS  := -f $(CHART)/values-testbed.yaml --set-file classesYaml=deploy/classes.yaml --set images.svc=graybench/svc:lint --set images.picker=graybench/picker:lint

lint: venv-check
	$(GOLANGCI_LINT) run ./...
	$(GOLANGCI_LINT) run --build-tags $(TESTBED_TAG) $(TESTBED_PKGS)
	$(RUFF) check .
	$(PY) -m mypy
	$(HELM) lint $(CHART) $(CHART_ARGS)
	$(HELM) lint $(CHART) $(CHART_ARGS) -f $(CHART)/values-testbed-m4.yaml -f $(CHART)/values-host-mac-m5.yaml
	$(HELM) lint $(CHART) $(CHART_ARGS) -f $(CHART)/values-testbed-m4.yaml -f $(CHART)/values-host-cs-epyc7763.yaml
	@for h in mac-m5 cs-epyc7763; do \
		TESTBED_PROFILE=m4 TESTBED_HOST=$$h TESTBED_RENDER=1 ./tools/deploy-testbed.sh >/dev/null || exit 1; done; \
	if TESTBED_PROFILE=m4 TESTBED_RENDER=1 ./tools/deploy-testbed.sh >/dev/null 2>&1; then \
		echo "helm: TESTBED_PROFILE=m4 without TESTBED_HOST must be refused (D-058)"; exit 1; fi; \
	echo "helm: profile M4 renders with host overlays mac-m5, cs-epyc7763; m4 without TESTBED_HOST refused (D-058)"
	@$(HELM) lint $(CHART) $(CHART_ARGS) -f $(CHART)/values-testbed-m4.yaml -f $(CHART)/values-host-cs-epyc7763.yaml \
		-f $(CHART)/values-exp-b0.yaml >/dev/null; \
	b0="$$(TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763 TESTBED_EXPERIMENT=b0 TESTBED_RENDER=1 ./tools/deploy-testbed.sh)" \
		|| exit 1; \
	printf '%s\n' "$$b0" | grep -Fq -- '--feedback=log' && printf '%s\n' "$$b0" | grep -Fq '"b0-idle"' || { \
		echo "helm: TESTBED_EXPERIMENT=b0 must render svc --feedback=log with run ID b0-idle (D-064)"; exit 1; }; \
	if TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763 TESTBED_EXPERIMENT=nope TESTBED_RENDER=1 \
		./tools/deploy-testbed.sh >/dev/null 2>&1; then \
		echo "helm: an unknown TESTBED_EXPERIMENT must be refused"; exit 1; fi; \
	echo "helm: experiment overlay b0 renders feedback=log, run ID b0-idle; unknown experiment refused (D-064)"
	@rendered="$$($(HELM) template graybench $(CHART) -n graybench $(CHART_ARGS))" || exit; \
		printf '%s\n' "$$rendered" | grep -Fq 'mountPath: /graybench-data' || { \
			echo "helm: testbed svc is missing its /graybench-data mount"; exit 1; }; \
		printf '%s\n' "$$rendered" | grep -Fq 'path: /graybench-data' || { \
			echo "helm: testbed svc is missing its /graybench-data hostPath"; exit 1; }; \
		printf '%s\n' "$$rendered" | grep -Fq -- '--feedback=off' || { \
			echo "helm: testbed svc feedback default must be off"; exit 1; }; \
		echo "helm: testbed run-data mount present"; \
		if printf '%s\n' "$$rendered" | grep -Eq '^kind: (EnvoyExtensionPolicy|BackendTrafficPolicy|HTTPRoute)$$'; then \
			echo "helm: the chart must not change routing (arms are applied by graybench arms apply)"; exit 1; fi; \
		if printf '%s\n' "$$rendered" | grep -Eq -- '--(inject-delay-ms|debug-received-headers|decision-log|debug-header-log)'; then \
			echo "helm: testbed debug options must be off by default"; exit 1; fi; \
		echo "helm: picker deploys no routing objects; debug options off"
	@if $(HELM) template graybench $(CHART) --set profile=product >/dev/null 2>&1; then \
		echo "helm: profile=product rendered (must fail until P-M7.5)"; exit 1; fi

fmt:
	$(GOLANGCI_LINT) fmt $(GO_FMT_PKGS)
	$(RUFF) format .

fmt-check:
	@out="$$(gofmt -l $(GO_OWN_DIRS))"; if [ -n "$$out" ]; then echo "gofmt: not formatted:"; echo "$$out"; exit 1; fi
	$(RUFF) format --check .

# Golden vectors (P-M0.3, AT-U01 inputs): regenerate in a temporary directory and compare with the committed set
# (structure, states, decisions, reasons and draws exact; floats 1e-12 relative; sim/golden/compare.py), then the
# Go parity tests (none until P-M6.2).
golden: venv-check
	$(SIM_ENV) $(PY) sim/golden/compare.py --regenerate sim/golden/vectors
	@echo "Go parity: no tests yet (P-M6.2)"

# Frozen-file integrity (R1). Standard library only; exit code 0 only if every check passes.
verify-frozen:
	python3 -I tools/verify_frozen.py

# Console demo data (task C3, D-056; console/demo-data/CONTRACT.md): extract the fixtures from the recorded run
# archive, the P-M5.1 IT reports and the frozen sim/gb5 results. Needs the git-ignored raw data (.graybench-data);
# the committed fixtures are validated by the tools/console tests in make test.
DEMO_DATA := console/demo-data/v1
demo-data:
	python3 -I tools/console/demo_data.py extract --archive .graybench-data/archive/p-ops1a.tar.gz \
		--it-dir .graybench-data/it --sim-results sim/gb5/results --out $(DEMO_DATA)

# Stage-1 design explorations (task C3, D-056; docs/design/EXPLORATIONS.md): embed the demo fixtures and take the
# Playwright screenshots (Chromium of console/web; pages open from disk). Checked by tools/design/tests in make test.
EXPLORATIONS := docs/design/explorations/2026-12-08
design-explorations: web-deps
	python3 -I tools/console/demo_data.py bundle --fixtures $(DEMO_DATA) --out $(EXPLORATIONS)/data/demo-data.js
	$(NODE_BIN)/node tools/design/shoot_explorations.mjs $(EXPLORATIONS)

# Console design tokens (D-046; Switchyard values since D-067): every text pair >= 4.5:1 and every UI boundary >= 3:1 on the backgrounds it is used
# on; chart colours are reported, not gated. Standard library only; reads docs/design/tokens.json.
design-check:
	python3 -I tools/design/contrast.py > /dev/null
	@echo "design-check: WCAG 2.2 AA contrast OK (docs/design/tokens.json)"

# The frozen suites, run in place from their own folders (their imports are relative: ../frozen, ../gb5).
sim-test: venv-check
	cd sim/frozen && $(SIM_ENV) $(PY) -m unittest discover -s tests
	cd sim/gb5 && $(SIM_ENV) $(PY) -m pytest -q -p no:cacheprovider tests
	cd sim/audit6 && $(SIM_ENV) $(PY) -m pytest -q -p no:cacheprovider -rx tests
	$(SIM_ENV) $(PY) -m pytest -q -p no:cacheprovider sim/golden/tests

# 540-row C3-CG2.1 stored-row parity (P-M0.2, AT-S02); slow, not part of check. JOBS defaults to 8.
sim-parity: venv-check
	$(SIM_ENV) $(PY) tools/sim/parity_c3cg2_1.py --jobs $(or $(JOBS),8)

check: fmt-check lint test golden verify-frozen design-check web-check

# Console API (task C1, D-045): bound to 127.0.0.1 only; GET endpoints plus, since D-067, one POST that starts
# the allow-listed healthy check (console/api/demo.py). Interactive docs at /docs.
# console/web (task C2): npm ci only when package-lock.json changed since the last install.
web-deps:
	@test -x "$(NODE_BIN)/node" || { echo "missing pinned Node.js in .tools/node: run make tools" >&2; exit 1; }
	@if [ ! -f $(WEB)/node_modules/.package-lock.json ] || [ $(WEB)/package-lock.json -nt $(WEB)/node_modules/.package-lock.json ]; then \
		$(NPM) ci --ignore-scripts; fi

web-check: web-deps
	$(NPM) run format:check
	$(NPM) run lint
	$(NPM) run typecheck
	$(NPM) test -- --run
	$(NPM) run check:api
	$(NPM) run check:tokens

console-web: venv-check web-deps
	./tools/console/serve.sh dev

console: venv-check web-deps
	$(NPM) run build
	./tools/console/serve.sh preview

console-e2e: venv-check web-deps
	$(NPM) run build
	$(NPM) run e2e:smoke

console-screens: venv-check web-deps
	$(NPM) run build
	$(NPM) run screenshots

console-api: venv-check
	$(PY) -m uvicorn console.api.app:app --host 127.0.0.1 --port 8787

# The OpenAPI contract of the console API (committed; a pytest test fails on drift, so make check catches it).
console-openapi: venv-check
	$(PY) -m console.api.openapi_export > console/api/openapi.json.tmp
	mv console/api/openapi.json.tmp console/api/openapi.json
	$(PY) -m console.api.openapi_export --check console/api/openapi.json

# Testbed lifecycle. Both scripts are idempotent; versions are pinned inside them and in
# deploy/VERSIONS.md (EG $(EG_VERSION), cluster config template $(KIND_CONFIG), which tools/kind-up.sh renders with
# the absolute run-data path; P-M1.1, deploy/TESTBED.md).
kind-up:
	./tools/kind-up.sh

kind-down:
	./tools/kind-down.sh

up: kind-up
down: kind-down

it:
	@if [ -z "$(TEST)" ]; then echo "usage: make it TEST=<name>  (tools/it/test_<name>.sh)" >&2; exit 2; fi
	@if [ ! -d tools/it ]; then echo "it: no tests yet (P-M1.1)"; \
	elif [ ! -x tools/it/test_$(TEST).sh ]; then echo "it: tools/it/test_$(TEST).sh not found" >&2; exit 1; \
	else ./tools/it/test_$(TEST).sh; fi

# Tag = git describe (with -dirty for uncommitted changes); the binary reports it with -version. Each image's
# reference and image ID go to $(IMAGE_DIR)/<name>.ref for the ITs and the runner.
images:
	@arch="$$(docker version --format '{{.Server.Arch}}')" && tag="$$(git describe --always --dirty --abbrev=12)" && \
	for c in $(IMAGES); do \
		ctx="$(IMAGE_DIR)/$$c"; ref="graybench/$$c:$$tag"; \
		rm -rf "$$ctx" && mkdir -p "$$ctx" || exit 1; \
		echo "go build linux/$$arch ./cmd/$$c (version $$tag$$( [ "$$c" = picker ] && echo ", tags $(TESTBED_TAG)"))"; \
		tags=""; if [ "$$c" = picker ]; then tags="$(TESTBED_TAG)"; fi; \
		CGO_ENABLED=0 GOOS=linux GOARCH="$$arch" $(GO) build -trimpath -tags "$$tags" \
			-ldflags "-s -w -X main.version=$$tag" -o "$$ctx/$$c" ./cmd/$$c || exit 1; \
		docker build --platform "linux/$$arch" -f deploy/images/go-static.Dockerfile --build-arg BIN=$$c \
			-t "$$ref" "$$ctx" || exit 1; \
		$(KIND) load docker-image "$$ref" --name $(KIND_CLUSTER) || exit 1; \
		id="$$(docker image inspect --format '{{.Id}}' "$$ref")" || exit 1; \
		printf '%s %s\n' "$$ref" "$$id" > "$(IMAGE_DIR)/$$c.ref"; \
		echo "image $$ref $$id loaded into kind $(KIND_CLUSTER)"; \
	done

# Testbed workloads (P-M1.3): svc (+ Toxiproxy sidecar), depstub, Postgres + migration Job, HTTPRoutes and the
# early-header-removal ClientTrafficPolicy (tools/deploy-testbed.sh; deploy/TESTBED.md §8).
# TESTBED_PROFILE=m4: 4-CPU profile M4 overlay (values-testbed-m4.yaml; P-M1.7c, D-053); empty = budget v2.
# TESTBED_HOST: host calibration overlay values-host-<host>.yaml, required with m4 (D-058); the deploy writes a record.
TESTBED_PROFILE ?=
TESTBED_HOST ?=
deploy-testbed: images venv-check
	TESTBED_PROFILE=$(TESTBED_PROFILE) TESTBED_HOST=$(TESTBED_HOST) ./tools/deploy-testbed.sh

clean:
	rm -rf $(BIN_DIR)
	find runner -name __pycache__ -type d -prune -exec rm -rf {} +
