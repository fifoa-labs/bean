SHELL := /bin/bash
.DEFAULT_GOAL := help
IMAGE ?= pybean rustbean
REGISTRY ?= ghcr.io/fifoa-labs
export IMAGE PLATFORM REGISTRY
TRANSACTIONS ?= 50000
RUNS ?= 5
export TRANSACTIONS RUNS

.PHONY: help install lint pre-push build build-all test smoke scan verify push inspect versions login check-updates clean
help: ## Show local workflows
	@awk 'BEGIN {FS=":.*## "} /^[[:alnum:]-]+:.*## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Check local build dependencies
	@python3 --version && docker version && docker buildx version && docker compose version

lint: ## Check scripts, input pins, and fixture packaging
	@sh -n runtime/bean
	@python3 scripts/lint.py
	@git diff --check HEAD

pre-push: lint ## Run static checks and validate Compose configuration
	@docker compose -f examples/compose.yaml config -q

build: ## Load image(s) into local Docker; optionally set PLATFORM
build-all: ## Export both architectures to dist/<image>.tar
test: ## Test the locally built image(s), including the offline web UI
smoke: test ## Run local container acceptance tests
scan: ## Scan local image(s) for fixable HIGH and CRITICAL findings
verify: pre-push ## Build, test and scan the selected image(s)
push: pre-push ## Build, validate, sign and publish both platforms
inspect: ## Inspect published multi-architecture manifests
versions: ## Display distribution and upstream pins
build build-all test scan verify push inspect versions:
	@set -eu; test -n "$$IMAGE"; for image in $$IMAGE; do python3 scripts/images.py $@ "$$image"; done

login: ## Sign in to the configured registry
	@docker login "$${REGISTRY%%/*}"

check-updates: ## Compare installed upstream pins against available releases
	@python3 scripts/updates.py

clean: ## Remove locally exported OCI archives
	@rm -f dist/pybean.tar dist/rustbean.tar

.PHONY: benchmark benchmark-ledger
benchmark: ## Compare both local images on the same generated ledger
	@python3 benchmarks/run.py --transactions "$$TRANSACTIONS" --runs "$$RUNS"

benchmark-ledger: ## Generate a synthetic ledger without running Docker
	@python3 benchmarks/run.py --transactions "$$TRANSACTIONS" --generate-only
