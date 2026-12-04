# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

FetchContent_Declare(dse_modelc
    URL                 $ENV{DSE_MODELC_URL}
    HTTP_USERNAME       $ENV{DSE_MODELC_URL_USER}
    HTTP_PASSWORD       $ENV{DSE_MODELC_URL_TOKEN}
    SOURCE_DIR          "$ENV{EXTERNAL_BUILD_DIR}/dse.modelc"
)
FetchContent_MakeAvailable(dse_modelc)

set(SIM_PATH "examples/modelc/sim")

add_library(ncodec-example-csv_rm SHARED sim/csv_input.c
    ${DSE_CLIB_SOURCE_DIR}/clib/csv/csv.c
)
add_library(ncodec-example-linear_rm SHARED sim/linear_model.c)
add_library(ncodec-example-observer_rm SHARED sim/observer_model.c)
set_target_properties(ncodec-example-csv_rm PROPERTIES OUTPUT_NAME "csv")
set_target_properties(ncodec-example-linear_rm PROPERTIES OUTPUT_NAME "linear")
set_target_properties(ncodec-example-observer_rm PROPERTIES OUTPUT_NAME "observer")

foreach(model ncodec-example-csv_rm ncodec-example-linear_rm ncodec-example-observer_rm)
    target_include_directories(${model} PRIVATE
        ${dse_modelc_SOURCE_DIR}
        ${DSE_CLIB_INCLUDE_DIR}
        ${REPO_DIR}
    )
endforeach()
target_link_libraries(ncodec-example-observer_rm PRIVATE ab-codec)

install(TARGETS ncodec-example-csv_rm
    LIBRARY DESTINATION ${SIM_PATH}/model/input/lib
    RUNTIME DESTINATION ${SIM_PATH}/model/input/lib
)
install(TARGETS ncodec-example-linear_rm
    LIBRARY DESTINATION ${SIM_PATH}/model/linear/lib
    RUNTIME DESTINATION ${SIM_PATH}/model/linear/lib
)
install(TARGETS ncodec-example-observer_rm
    LIBRARY DESTINATION ${SIM_PATH}/model/observer/lib
    RUNTIME DESTINATION ${SIM_PATH}/model/observer/lib
)
install(DIRECTORY sim/data sim/model DESTINATION ${SIM_PATH})
