# Copyright 2025 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

###############
## Docker Images.
GCC_BUILDER_IMAGE ?= ghcr.io/boschglobal/dse-gcc-builder:latest
DSE_CLANG_FORMAT_IMAGE ?= ghcr.io/boschglobal/dse-clang-format:main
FLATC_BUILDER_IMAGE ?= ghcr.io/boschglobal/automotive-bus-schema-flatc-builder:main


###############
## External Projects.
ABS_REPO ?= https://github.com/boschglobal/automotive-bus-schema
ABS_VERSION ?= 1.1.0
export ABS_URL ?= $(ABS_REPO)/releases/download/v$(ABS_VERSION)/automotive-bus-schema.tar.gz

DSE_CLIB_REPO ?= https://github.com/boschglobal/dse.clib
DSE_CLIB_VERSION ?= 1.1.9
export DSE_CLIB_URL ?= $(DSE_CLIB_REPO)/archive/refs/tags/v$(DSE_CLIB_VERSION).zip

DSE_MODELC_REPO ?= https://github.com/boschglobal/dse.modelc
DSE_MODELC_VERSION ?= 2.5.2
export DSE_MODELC_URL ?= $(DSE_MODELC_REPO)/archive/refs/tags/v$(DSE_MODELC_VERSION).zip


###############
## Build parameters.
export NAMESPACE = dse
export MODULE = ncodec
export REPO_DIR = $(shell pwd -P)
export EXTERNAL_BUILD_DIR ?= /tmp/$(NAMESPACE).$(MODULE)
export DSE_EXTERNAL_DOWNLOAD_DIR ?= /tmp/dse_cache
export PACKAGE_ARCH ?= linux-amd64
export PACKAGE_ARCH_LIST ?= $(PACKAGE_ARCH)
export CMAKE_TOOLCHAIN_FILE ?= $(shell pwd -P)/extra/cmake/$(PACKAGE_ARCH).cmake
export SRC_DIR = $(NAMESPACE)/$(MODULE)
SUBDIRS = $(NAMESPACE)
DIAG_SERVICE_ARGS_DIR = dse/diagnet/service


###############
## Test Parameters.
export HOST_DOCKER_WORKSPACE ?= $(shell pwd -P)
TESTSCRIPT_IMAGE       ?= ghcr.io/boschglobal/dse-testscript:latest
TESTSCRIPT_E2E_FILES = $(shell find tests/e2e -type f -name "*.txtar" | sort)
ifdef TEST
TESTSCRIPT_E2E_FILES := $(TEST)
endif
ifdef SAVE
TESTSCRIPT_E2E_SAVE := -work
endif
ifdef LOG
TESTSCRIPT_E2E_LOG := -v
endif


###############
## Package parameters.
export PACKAGE_VERSION ?= 0.0.1
DIST_DIR := $(shell pwd -P)/$(NAMESPACE)/$(MODULE)/build/_dist
OSS_DIR = $(NAMESPACE)/__oss__
PACKAGE_DOC_NAME = DSE Network Codec Library
PACKAGE_NAME = dse.ncodec
PACKAGE_NAME_LC = dse.ncodec
PACKAGE_PATH = $(NAMESPACE)/dist


ifneq ($(CI), true)
DOCKER_BUILDER_CMD := \
	mkdir -p $(EXTERNAL_BUILD_DIR) $(DSE_EXTERNAL_DOWNLOAD_DIR); \
	docker run -it --rm \
		--user $$(id -u):$$(id -g) \
		--env CMAKE_TOOLCHAIN_FILE=/tmp/repo/extra/cmake/$(PACKAGE_ARCH).cmake \
		--env EXTERNAL_BUILD_DIR=$(EXTERNAL_BUILD_DIR) \
		--env DSE_EXTERNAL_DOWNLOAD_DIR=$(DSE_EXTERNAL_DOWNLOAD_DIR) \
		--env PACKAGE_ARCH=$(PACKAGE_ARCH) \
		--env PACKAGE_VERSION=$(PACKAGE_VERSION) \
		--env MAKE_NPROC=$(MAKE_NPROC) \
		--volume $$(pwd):/tmp/repo \
		--volume $(EXTERNAL_BUILD_DIR):$(EXTERNAL_BUILD_DIR) \
		--volume $(DSE_EXTERNAL_DOWNLOAD_DIR):$(DSE_EXTERNAL_DOWNLOAD_DIR) \
		--workdir /tmp/repo \
		$(GCC_BUILDER_IMAGE)
endif

# Clang Format: files/directories to format, and paths to exclude.
# Add to (+=) or remove from (FORMAT_EXCLUDE) these lists as required.
FORMAT_PATHS := \
	dse/examples \
	dse/ncodec/codec.c \
	dse/ncodec/codec.h \
	dse/ncodec/codec/ab \
	dse/ncodec/codec/diag \
	dse/diagnet \
	dse/ncodec/interface \
	dse/ncodec/stream \
	dse/ncodec/examples/ab-codec \
	dse/pdunet \
	tests/cmocka
# Exclusions are `find -path` globs (e.g. generated code).
FORMAT_EXCLUDE := \
	*/build/* \
	*/flatbuffers/*
FORMAT_FILES = $(shell find $(FORMAT_PATHS) -type f \( -iname '*.c' -o -iname '*.h' \) \
	$(foreach p,$(FORMAT_EXCLUDE),-not -path '$(p)') | sort)

DSE_CLANG_FORMAT_CMD := docker run -it --rm \
	--user $$(id -u):$$(id -g) \
	--volume $$(pwd):/tmp/code \
	--entrypoint /bin/bash \
	${DSE_CLANG_FORMAT_IMAGE}


default: build

.PHONY: help
help:
	@echo "Available targets:"
	@echo "  build         Build all project subdirectories and copy example outputs to out/examples."
	@echo "  examples      Build examples (used by tests)."
	@echo "  test          Run tests in all project subdirectories."
	@echo "  arch          Build each supported architecture."
	@echo "  generate      Build documentation and other generated content."
	@echo "  clean         Clean build artifacts in all subdirectories and remove out/."
	@echo "  cleanall      Run clean, then also clean all subdirectories and remove build/."
	@echo "  super-linter  Run super-linter against the repository."
	@echo "Local development commands:"
	@echo "  make build examples"
	@echo "  make test_cmocka"
	@echo "  make test TEST=tests/e2e/ab-codec.example.pdu.txtar"

.PHONY: build
build:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-build
do-build:
	@for d in $(SUBDIRS); do ($(MAKE) -C $$d build ); done

.PHONY: examples
examples:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-examples
do-examples:
	@for d in $(SUBDIRS); do ($(MAKE) -C $$d examples ); done

.PHONY: package
package: build
	@${DOCKER_BUILDER_CMD} $(MAKE) do-package
do-package:
	@for d in $(SUBDIRS); do ($(MAKE) -C $$d package ); done

.PHONY: test
test: test_cmocka test_e2e

.PHONY: update
update:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-update
	$(MAKE) format
do-update:
	rm -rf $(SRC_DIR)/schema
	mkdir -p $(SRC_DIR)/schema/abs
	cp -rv $(EXTERNAL_BUILD_DIR)/automotive-bus-schema/flatbuffers/c/automotive_bus_schema/* $(SRC_DIR)/schema/abs
	# Avoid flatcc's collision between DID fields and file-identifier macros.
	sed -i -E '/^__flatbuffers_define_scalar_field/s/(DidSelector|DidIdentity), identifier,/\1, did_identifier,/g' $(SRC_DIR)/schema/abs/diagnostic/xil_reader.h
	sed -i -E '/^__flatbuffers_build_scalar_field/s/(DidSelector|DidIdentity)_identifier,/\1_did_identifier,/g; s/(DidSelector|DidIdentity)_identifier_(add|pick)\(/\1_did_identifier_\2(/g' $(SRC_DIR)/schema/abs/diagnostic/xil_builder.h
	cp $(EXTERNAL_BUILD_DIR)/dse.clib/dse/platform.h $(NAMESPACE)/platform.h
	cp $(EXTERNAL_BUILD_DIR)/dse.clib/dse/clib/util/ascii85.c $(NAMESPACE)/ncodec/stream/ascii85.c
	# Rename to the NCodec API, and include its declarations so they are exported.
	sed -i -e 's/dse_ascii85_/ncodec_ascii85_/g' \
		-e '/^#include <string.h>/a #include <dse/ncodec/stream/stream.h>' \
		$(NAMESPACE)/ncodec/stream/ascii85.c

.PHONY: format
format:
	@${DSE_CLANG_FORMAT_CMD} -c 'cp /usr/local/etc/clang-format .clang-format; \
		clang-format --Wno-error=unknown -i --verbose $(FORMAT_FILES); \
		rm -f .clang-format'

.PHONY: generate
generate:
	$(MAKE) -C doc generate
	docker run --rm \
		--user $$(id -u):$$(id -g) \
		--volume $$(pwd):/tmp/repo \
		--workdir /tmp/repo \
		$(FLATC_BUILDER_IMAGE) \
		flatcc -a -o $(DIAG_SERVICE_ARGS_DIR)/flatbuffers $(DIAG_SERVICE_ARGS_DIR)/args.fbs

.PHONY: clean
clean:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-clean

.PHONY: cleanall
cleanall:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-cleanall
	docker ps --filter status=dead --filter status=exited -aq | xargs -r docker rm -v
	docker images -qf dangling=true | xargs -r docker rmi
	docker volume ls -qf dangling=true | xargs -r docker volume rm

.PHONY: oss
oss:
	@${DOCKER_BUILDER_CMD} $(MAKE) do-oss
	cd $(OSS_DIR)/fmi2; rm -r $$(ls -A | grep -v headers)
	cd $(OSS_DIR)/fmi3; rm -r $$(ls -A | grep -v headers)
do-oss:
	$(MAKE) -C extra/external oss

.PHONY: test_e2e
test_e2e:
	@set -eu; \
	for t in $(TESTSCRIPT_E2E_FILES); do \
		echo "Running E2E Test: $$t"; \
		export ENTRYWORKDIR=$$(mktemp -d) ;\
		docker run -i --rm \
			--network=host \
			-e ENTRYHOSTDIR=$${HOST_DOCKER_WORKSPACE} \
			-e ENTRYWORKDIR=$${ENTRYWORKDIR} \
			-v /var/run/docker.sock:/var/run/docker.sock \
			-v $${HOST_DOCKER_WORKSPACE}:/repo \
			-v $${ENTRYWORKDIR}:/workdir \
			$(TESTSCRIPT_IMAGE) $(TESTSCRIPT_E2E_LOG) $(TESTSCRIPT_E2E_SAVE) \
				-e ENTRYHOSTDIR=$${HOST_DOCKER_WORKSPACE} \
				-e ENTRYWORKDIR=$${ENTRYWORKDIR} \
				-e REPODIR=/repo \
				-e WORKDIR=/workdir \
				-e PACKAGE_VERSION=$(PACKAGE_VERSION) \
				$$t ;\
	done;

test_cmocka:
ifeq ($(PACKAGE_ARCH), linux-amd64)
	@${DOCKER_BUILDER_CMD} $(MAKE) do-test_cmocka-build
	@${DOCKER_BUILDER_CMD} $(MAKE) do-test_cmocka-run
endif
do-test_cmocka-build:
	$(MAKE) -C tests/cmocka build

do-test_cmocka-run:
	$(MAKE) -C tests/cmocka run

do-clean:
	@for d in $(SUBDIRS); do ($(MAKE) -C $$d clean ); done
	$(MAKE) -C tests/cmocka clean
	$(MAKE) -C extra/python clean
	rm -rf $(OSS_DIR)
	rm -rvf *.zip
	rm -rvf *.log

do-cleanall: do-clean
	@for d in $(SUBDIRS); do ($(MAKE) -C $$d cleanall ); done
	$(MAKE) -C extra/python cleanall

super-linter:
	docker run --rm --volume $$(pwd):/tmp/lint \
		--env RUN_LOCAL=true \
		--env DEFAULT_BRANCH=main \
		--env IGNORE_GITIGNORED_FILES=true \
		--env FILTER_REGEX_EXCLUDE="(doc/content/.*|dse/ncodec/schema/.*|dse/diagnet/service/flatbuffers/.*)" \
		--env VALIDATE_CPP=true \
		--env VALIDATE_DOCKERFILE=true \
		--env VALIDATE_MARKDOWN=true \
		--env VALIDATE_YAML=true \
		ghcr.io/super-linter/super-linter:slim-v8

.PHONY: arch
arch:
	PACKAGE_ARCH=linux-x86 $(MAKE) cleanall build examples package
	PACKAGE_ARCH=linux-i386 $(MAKE) cleanall build examples package
	PACKAGE_ARCH=windows-x64 $(MAKE) cleanall build examples package
	PACKAGE_ARCH=windows-x86 $(MAKE) cleanall build examples package
	$(MAKE) cleanall build
