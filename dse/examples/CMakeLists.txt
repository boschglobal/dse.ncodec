# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

FetchContent_GetProperties(dse_clib)
set(DSE_CLIB_SOURCE_DIR "${dse_clib_SOURCE_DIR}/dse")
set(DSE_CLIB_INCLUDE_DIR "${dse_clib_SOURCE_DIR}")

add_subdirectory(fmu/counter)
add_subdirectory(fmu/linear)
add_subdirectory(fmu/network)
add_subdirectory(modelc)
