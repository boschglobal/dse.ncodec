# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

if(WIN32)
    set(fmu_os win)
else()
    set(fmu_os linux)
endif()
math(EXPR fmu_bits "${CMAKE_SIZEOF_VOID_P} * 8")
set(fmu_platform "${fmu_os}${fmu_bits}")

# Link the NCodec shared library by file; its target would also link the codec
# objects into the FMU. The library is packaged next to the FMU binary.
add_library(fmu2network SHARED network.c)
target_compile_features(fmu2network PRIVATE c_std_99)
target_include_directories(fmu2network PRIVATE ${REPO_DIR})
target_link_libraries(fmu2network PRIVATE $<TARGET_LINKER_FILE:ab-codec-shared-lib>)
add_dependencies(fmu2network ab-codec-shared-lib)
set_target_properties(fmu2network PROPERTIES
    PREFIX ""
    BUILD_WITH_INSTALL_RPATH ON
    INSTALL_RPATH "$ORIGIN"
)

set(fmu_stage "${CMAKE_CURRENT_BINARY_DIR}/stage")
set(fmu_archive "${CMAKE_CURRENT_BINARY_DIR}/network.fmu")
file(MAKE_DIRECTORY "${fmu_stage}")
add_custom_command(
    OUTPUT "${fmu_archive}"
    COMMAND ${CMAKE_COMMAND} -E make_directory "${fmu_stage}/binaries/${fmu_platform}"
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "$<TARGET_FILE:fmu2network>" "$<TARGET_FILE:ab-codec-shared-lib>"
        "${fmu_stage}/binaries/${fmu_platform}/"
    COMMAND ${CMAKE_COMMAND} -E copy_if_different "${CMAKE_CURRENT_SOURCE_DIR}/modelDescription.xml" "${fmu_stage}/modelDescription.xml"
    COMMAND ${CMAKE_COMMAND} -E tar cf "${fmu_archive}" --format=zip
        modelDescription.xml
        "binaries/${fmu_platform}/$<TARGET_FILE_NAME:fmu2network>"
        "binaries/${fmu_platform}/$<TARGET_FILE_NAME:ab-codec-shared-lib>"
    WORKING_DIRECTORY "${fmu_stage}"
    DEPENDS fmu2network ab-codec-shared-lib "${CMAKE_CURRENT_SOURCE_DIR}/modelDescription.xml"
    VERBATIM
)
add_custom_target(network-fmu ALL DEPENDS "${fmu_archive}")
install(FILES "${fmu_archive}" DESTINATION examples/fmu/network/fmi2)
