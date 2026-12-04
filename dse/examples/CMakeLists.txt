# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

FetchContent_Declare(dse_fmi
    URL                 $ENV{DSE_FMI_URL}
    HTTP_USERNAME       $ENV{DSE_FMI_URL_USER}
    HTTP_PASSWORD       $ENV{DSE_FMI_URL_TOKEN}
    SOURCE_DIR          "$ENV{EXTERNAL_BUILD_DIR}/dse.fmi"
)
FetchContent_MakeAvailable(dse_fmi)
FetchContent_GetProperties(dse_clib)
set(DSE_FMI_INCLUDE_DIR "${dse_fmi_SOURCE_DIR}")
set(DSE_FMI_FMU_DIR "${dse_fmi_SOURCE_DIR}/dse/fmu")
set(DSE_CLIB_SOURCE_DIR "${dse_clib_SOURCE_DIR}/dse")
set(DSE_CLIB_INCLUDE_DIR "${dse_clib_SOURCE_DIR}")

include("${dse_fmi_SOURCE_DIR}/extra/external/xml2.cmake")

set(FMU_COMMON_SOURCES
    ${DSE_FMI_FMU_DIR}/ncodec.c
    ${DSE_FMI_FMU_DIR}/signal.c
    ${DSE_CLIB_SOURCE_DIR}/clib/util/strings.c
    ${DSE_CLIB_SOURCE_DIR}/clib/util/binary.c
    ${DSE_CLIB_SOURCE_DIR}/clib/util/ascii85.c
    ${DSE_CLIB_SOURCE_DIR}/clib/collections/hashmap.c
)
foreach(version IN ITEMS 2 3)
    add_library(ncodec-example-fmi${version}-common OBJECT
        ${DSE_FMI_FMU_DIR}/fmi${version}fmu.c
        ${DSE_FMI_FMU_DIR}/fmi${version}variable.c
        ${FMU_COMMON_SOURCES}
    )
    target_include_directories(ncodec-example-fmi${version}-common
        PUBLIC ${DSE_FMI_INCLUDE_DIR} ${DSE_CLIB_INCLUDE_DIR}
        PRIVATE ${DSE_CLIB_SOURCE_DIR}/clib/fmi/fmi${version}/headers
    )
    target_link_libraries(ncodec-example-fmi${version}-common
        PUBLIC ab-codec dse_external_xml2
        PRIVATE $<$<BOOL:${WIN32}>:bcrypt> ${CMAKE_DL_LIBS} m
    )
endforeach()

set(OS_KEYS
    "Windows-4"
    "Windows-8"
    "Linux-4"
    "Linux-8"
)
set(FMI2_BIN_PATHS
    "binaries/win32"
    "binaries/win64"
    "binaries/linux32"
    "binaries/linux64"
)
set(FMI3_BIN_PATHS
    "binaries/x86-windows"
    "binaries/x86_64-windows"
    "binaries/x86-linux"
    "binaries/x86_64-linux"
)
list(FIND OS_KEYS "${CMAKE_SYSTEM_NAME}-${CMAKE_SIZEOF_VOID_P}" OS_IDX)

function(package_example_fmu target version name binary_path)
    set(stage "${CMAKE_CURRENT_BINARY_DIR}/fmi${version}-stage")
    set(archive "${CMAKE_CURRENT_BINARY_DIR}/${target}.fmu")
    set(model "${CMAKE_CURRENT_SOURCE_DIR}/fmi${version}/modelDescription.xml")
    file(MAKE_DIRECTORY "${stage}")
    add_custom_command(
        OUTPUT "${archive}"
        COMMAND ${CMAKE_COMMAND} -E make_directory "${stage}/${binary_path}" "${stage}/resources"
        COMMAND ${CMAKE_COMMAND} -E copy_if_different "$<TARGET_FILE:${target}>" "${stage}/${binary_path}/"
        COMMAND ${CMAKE_COMMAND} -E copy_if_different "${model}" "${stage}/modelDescription.xml"
        COMMAND ${CMAKE_COMMAND} -E touch "${stage}/resources/.keepme"
        COMMAND ${CMAKE_COMMAND} -E tar cf "${archive}" --format=zip
            modelDescription.xml resources "${binary_path}/$<TARGET_FILE_NAME:${target}>"
        WORKING_DIRECTORY "${stage}"
        DEPENDS ${target} "${model}"
        VERBATIM
    )
    add_custom_target(${target}-package ALL DEPENDS "${archive}")
    install(FILES "${archive}"
        DESTINATION "examples/fmu/${name}/fmi${version}"
        RENAME "${name}.fmu"
    )
    install(FILES "${model}"
        DESTINATION "examples/fmu/${name}/fmi${version}"
    )
endfunction()

add_subdirectory(fmu/counter)
add_subdirectory(fmu/linear)
add_subdirectory(fmu/network)
add_subdirectory(modelc)
