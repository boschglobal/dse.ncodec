# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

REPO_DIR       ?= $(abspath $(CURDIR)/../..)
LIB_DIR        ?= $(REPO_DIR)/dse/build/_out/abcodec/lib
UV_CACHE_DIR   ?= $(HOME)/.cache/uv
UV_OFFLINE     ?= false
PYTHON_IMAGE   ?= ghcr.io/astral-sh/uv:python3.12-bookworm
PYTHON_PACKAGE_VERSION ?=
WHEEL_PLATFORM ?=
DSE_WHEEL_DIR  ?= $(wildcard $(REPO_DIR)/../dse.modelc/extra/python/dist/python)
TESTSCRIPT_PYTHON_IMAGE ?= dse-ncodec-testscript-python:local
E2E_TESTS      ?= $(sort $(wildcard $(CURDIR)/tests/e2e/*.txtar))

LICENSE_FILES = \
	licenses/boschglobal/dse.clib/LICENSE:boschglobal/dse.clib/LICENSE \
	licenses/boschglobal/dse.clib/NOTICE:boschglobal/dse.clib/NOTICE \
	dse/ncodec/schema/abs/flatcc/src/LICENSE:dvidelabs/flatcc/LICENSE \
	dse/ncodec/schema/abs/flatcc/include/flatcc/portable/LICENSE:dvidelabs/flatcc/LICENSE.portable \
	licenses/dlfcn-win32/dlfcn-win32/COPYING:dlfcn-win32/dlfcn-win32/COPYING

ifdef SAVE
TESTSCRIPT_E2E_SAVE := -work
endif
ifdef LOG
TESTSCRIPT_E2E_LOG := -v
endif

ifneq ($(strip $(DSE_WHEEL_DIR)),)
DEPENDENCY_WHEELS = \
	--mount 'type=bind,source=$(abspath $(DSE_WHEEL_DIR)),target=/dse-wheels,readonly' \
	--env UV_FIND_LINKS=/dse-wheels
endif

PYTHON_RUN = docker run --rm \
	--network=host \
	--user $$(id -u):$$(id -g) \
	--volume '$(REPO_DIR)':/repo \
	--volume '$(abspath $(UV_CACHE_DIR))':/uv-cache \
	--workdir /repo/extra/python \
	--env HOME=/tmp \
	--env UV_CACHE_DIR=/uv-cache \
	--env UV_PROJECT_ENVIRONMENT=/tmp/venv \
	--env UV_LINK_MODE=copy \
	--env UV_OFFLINE \
	--env HTTP_PROXY --env HTTPS_PROXY --env NO_PROXY \
	--env PIP_INDEX_URL --env PIP_EXTRA_INDEX_URL \
	--env UV_INDEX_URL --env UV_EXTRA_INDEX_URL

PYTHON_CLEAN_RUN = docker run --rm \
	--user $$(id -u):$$(id -g) \
	--volume '$(REPO_DIR)':/repo \
	--workdir /repo/extra/python

.PHONY: all help build test test_pytest test_e2e lint
.PHONY: clean cleanall prepare-cache prepare-dependencies
.PHONY: .do-cleanall .do-build .do-sync .do-prepare .do-licenses .do-package
.PHONY: .do-test-pytest .do-test_testscript-e2e .do-testscript-image .do-lint
all: build

help:
	@echo "All Python commands run in Docker images; no host Python/uv needed."
	@echo "  build        Build the wheel and release archive in dist; requires the native build."
	@echo "  test         Run all pytest and Python e2e tests."
	@echo "  test_pytest  Run unit/integration tests (TEST=packages/dse-ncodec/tests to select)."
	@echo "  test_e2e     Run Python e2e fixtures in the Python testscript container."
	@echo "  lint         Apply Ruff fixes/formatting, then run Mypy and Pyright."
	@echo "  clean        Remove Python build outputs and tool caches; retain uv cache."
	@echo "  cleanall     Also remove local environments/bytecode/lockfile, project uv entries and e2e image."
	@echo "  DSE_WHEEL_DIR  Preferred dependency wheels (auto-detect sibling dse.modelc/extra/python/dist/python)."
	@echo "                 Set empty for index-only resolution; other dependencies still use the index."

prepare-cache:
	@mkdir -p '$(UV_CACHE_DIR)'

prepare-dependencies: prepare-cache
	@test -z '$(DSE_WHEEL_DIR)' || test -d '$(DSE_WHEEL_DIR)' || \
		{ echo "Dependency wheel directory missing: $(DSE_WHEEL_DIR). Run make build in dse.modelc/extra/python first or set DSE_WHEEL_DIR= for index-only resolution."; exit 1; }

build: prepare-cache
	@test -d '$(LIB_DIR)' || { echo "C library directory missing: $(LIB_DIR). Run make build from the repository root first."; exit 1; }
	@$(PYTHON_RUN) --volume '$(LIB_DIR)':/native:ro \
		--env PYTHON_PACKAGE_VERSION='$(PYTHON_PACKAGE_VERSION)' \
		--env NCODEC_WHEEL_PLATFORM='$(WHEEL_PLATFORM)' \
		$(PYTHON_IMAGE) $(MAKE) .do-build

.do-build: .do-prepare .do-licenses .do-package

.do-prepare:
	@set -eu; \
	rm -rf build/packages/dse-ncodec build/wheel build/python; \
	mkdir -p build/packages build/python; \
	cp -R packages/dse-ncodec build/packages/dse-ncodec; \
	if [ -n "$$PYTHON_PACKAGE_VERSION" ]; then \
		echo "$$PYTHON_PACKAGE_VERSION" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$$' || \
			{ echo "Expected a release version like 1.2.3: $$PYTHON_PACKAGE_VERSION" >&2; exit 1; }; \
		sed -i -E \
			-e "s/^version = \"[^\"]*\"$$/version = \"$$PYTHON_PACKAGE_VERSION\"/" \
			build/packages/dse-ncodec/pyproject.toml; \
	fi

.do-licenses: .do-prepare
	@set -eu; \
	for mapping in $(LICENSE_FILES); do \
		install -Dm644 "$(REPO_DIR)/$${mapping%%:*}" \
			"build/packages/dse-ncodec/third_party/$${mapping#*:}"; \
	done

.do-package: .do-licenses
	@set -eu; \
	NCODEC_BUNDLE_LIB_DIR=/native \
		uv build build/packages/dse-ncodec --no-sources --wheel --out-dir build/wheel; \
	for wheel in build/wheel/*.whl; do \
		case "$$wheel" in \
		*-linux_x86_64.whl) \
			out=$$(uvx -q --from auditwheel --with patchelf auditwheel repair \
				--plat manylinux_2_34_x86_64 --wheel-dir build/python "$$wheel" 2>&1) || \
				{ echo "$$out" >&2; exit 1; } ;; \
		*) cp "$$wheel" build/python/ ;; \
		esac; \
	done; \
	tar -czf build/dse-ncodec-python.tar.gz -C build python; \
	mkdir -p dist; \
	rm -rf dist/python; \
	cp -R build/python dist/python; \
	cp build/dse-ncodec-python.tar.gz dist/dse-ncodec-python.tar.gz

.do-sync:
	@python scripts/uv.py sync --quiet --all-packages --all-groups \
		--upgrade-package boschglobal-dse --upgrade-package boschglobal-dse-simulation --upgrade-package boschglobal-dse-fmpy \
		$(if $(strip $(UV_FIND_LINKS)),--refresh-package boschglobal-dse --refresh-package boschglobal-dse-simulation --refresh-package boschglobal-dse-fmpy)

test: test_pytest test_e2e

test_pytest: prepare-dependencies
	@$(PYTHON_RUN) $(DEPENDENCY_WHEELS) $(PYTHON_IMAGE) $(MAKE) .do-test-pytest TEST="$(TEST)"

.do-test-pytest: .do-sync
	@uv run --no-sync pytest -v $(TEST)

test_e2e: .do-test_testscript-e2e

.do-testscript-image:
	@docker build --quiet --build-arg PYTHON_IMAGE='$(PYTHON_IMAGE)' \
		--tag '$(TESTSCRIPT_PYTHON_IMAGE)' '$(CURDIR)/docker/testscript-python' >/dev/null

.do-test_testscript-e2e: prepare-dependencies .do-testscript-image
	@test -n '$(E2E_TESTS)' || { echo "No Python e2e fixtures selected"; exit 1; }
	@set -eu; \
	for t in $(patsubst $(REPO_DIR)/%,%,$(E2E_TESTS)); do \
		echo "Running E2E Test: $$t"; \
		workdir=$$(mktemp -d); \
		docker run -i --rm \
			--network=host \
			--user $$(id -u):$$(id -g) \
			--volume '$(REPO_DIR)':/repo:ro \
			--volume "$$workdir":/workdir \
			--volume '$(abspath $(UV_CACHE_DIR))':/uv-cache \
			$(DEPENDENCY_WHEELS) \
			--workdir /repo \
			--env HTTP_PROXY --env HTTPS_PROXY --env NO_PROXY \
			--env http_proxy --env https_proxy --env no_proxy \
			--env UV_INDEX_URL --env UV_EXTRA_INDEX_URL \
			$(TESTSCRIPT_PYTHON_IMAGE) $(TESTSCRIPT_E2E_LOG) $(TESTSCRIPT_E2E_SAVE) \
				-e HTTP_PROXY -e HTTPS_PROXY -e NO_PROXY \
				-e http_proxy -e https_proxy -e no_proxy \
				-e UV_INDEX_URL -e UV_EXTRA_INDEX_URL -e UV_OFFLINE=$(UV_OFFLINE) \
				-e UV_FIND_LINKS=$(if $(strip $(DSE_WHEEL_DIR)),/dse-wheels) \
				-e UV_CACHE_DIR=/uv-cache -e UV_LINK_MODE=copy \
				-e REPODIR=/repo -e WORKDIR=/workdir \
				"$$t"; \
		if [ -z '$(TESTSCRIPT_E2E_SAVE)' ]; then rm -rf "$$workdir"; fi; \
	done

lint: prepare-dependencies
	@$(PYTHON_RUN) $(DEPENDENCY_WHEELS) $(PYTHON_IMAGE) $(MAKE) .do-lint

.do-lint: .do-sync
	uv run --no-sync ruff check --fix .
	uv run --no-sync ruff format .
	uv run --no-sync mypy
	uv run --no-sync pyright

clean:
	rm -rf build dist .pytest_cache .ruff_cache .mypy_cache packages/dse-ncodec/tests/out

cleanall: clean
	@$(PYTHON_CLEAN_RUN) $(PYTHON_IMAGE) $(MAKE) .do-cleanall
	@if [ -d '$(UV_CACHE_DIR)' ]; then \
		$(PYTHON_RUN) $(PYTHON_IMAGE) uv cache clean boschglobal-dse-ncodec; \
	elif [ -e '$(UV_CACHE_DIR)' ]; then \
		echo "Cache path is not a directory: $(UV_CACHE_DIR)" >&2; exit 1; \
	fi
	@set -eu; \
	image_id=$$(docker image ls --quiet '$(TESTSCRIPT_PYTHON_IMAGE)'); \
	if [ -n "$$image_id" ]; then docker image rm '$(TESTSCRIPT_PYTHON_IMAGE)'; fi

.do-cleanall:
	rm -rf build packages/dse-ncodec/lib
	rm -f uv.lock
	find . -maxdepth 1 -type d \( -name .venv -o -name '.venv-*' \) \
		-exec rm -rf {} +
	find packages -type d \( -name __pycache__ -o -name .pytest_cache \
		-o -name .ruff_cache -o -name .mypy_cache \) -prune -exec rm -rf {} +
	find packages -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete
