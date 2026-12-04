# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

cmake_minimum_required(VERSION 3.21)

set(MODULE "Counter")
set(MODULE_LC "counter")
project(${MODULE}
    VERSION "$ENV{PACKAGE_VERSION}"
    DESCRIPTION "Dynamic Simulation Environment - FMU Counter Example"
    HOMEPAGE_URL "$ENV{PROJECT_URL}"
)
set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -O3 -ggdb -DLIBXML_STATIC")
set(FMU_FILES
    counter.c
)


# Targets - FMI2 FMU
# ==================
list(GET FMI2_BIN_PATHS "${OS_IDX}" FMI2_BINARY_PATH)
add_library(ncodec-example-fmu2${MODULE_LC} SHARED
    ${FMU_FILES}
)
target_include_directories(ncodec-example-fmu2${MODULE_LC}
    PRIVATE
        ${REPO_DIR}
        ${DSE_CLIB_INCLUDE_DIR}
)
target_link_libraries(ncodec-example-fmu2${MODULE_LC}
    PRIVATE
        ncodec-example-fmi2-common
        ab-codec
        dse_external_xml2
        $<$<BOOL:${WIN32}>:bcrypt>
        $<$<BOOL:${WIN32}>:dse_external_dl>
        m
)
set_target_properties(ncodec-example-fmu2${MODULE_LC}
    PROPERTIES
        PREFIX ""
        OUTPUT_NAME "fmu2${MODULE_LC}"
)
package_example_fmu(ncodec-example-fmu2${MODULE_LC} 2 ${MODULE_LC} "${FMI2_BINARY_PATH}")


# Targets - FMI3 FMU
# ==================
list(GET FMI3_BIN_PATHS "${OS_IDX}" FMI3_BINARY_PATH)
add_library(ncodec-example-fmu3${MODULE_LC} SHARED
    ${FMU_FILES}
)
target_include_directories(ncodec-example-fmu3${MODULE_LC}
    PRIVATE
        ${REPO_DIR}
        ${DSE_CLIB_INCLUDE_DIR}
)
target_link_libraries(ncodec-example-fmu3${MODULE_LC}
    PRIVATE
        ncodec-example-fmi3-common
        ab-codec
        dse_external_xml2
        $<$<BOOL:${WIN32}>:bcrypt>
        $<$<BOOL:${WIN32}>:dse_external_dl>
        m
)
set_target_properties(ncodec-example-fmu3${MODULE_LC}
    PROPERTIES
        PREFIX ""
        OUTPUT_NAME "fmu3${MODULE_LC}"
)
package_example_fmu(ncodec-example-fmu3${MODULE_LC} 3 ${MODULE_LC} "${FMI3_BINARY_PATH}")
