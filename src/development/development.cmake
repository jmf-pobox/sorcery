# All users of UI must see the same class layout, including the native tests.
add_compile_definitions(SORCERY_DEVELOPMENT)
target_sources(sorcery_display PRIVATE src/development/notice.cpp)
target_sources(sorcery_core PRIVATE src/development/expedition.cpp src/development/checkpoint.cpp
    src/development/scenarioparty.cpp src/development/scenarioloadout.cpp)
target_sources(sorcery_engine PRIVATE src/development/handoff.cpp)
if(SORCERY_GUI_PROBES)
    set_property(SOURCE src/core/application.cpp src/core/random.cpp src/display/animation.cpp src/display/ui/ui.cpp
        src/development/notice.cpp
        src/modules/tavern/inspect.cpp
        src/types/monster/encountergenerator.cpp src/engine/engine.cpp src/development/handoff.cpp src/development/checkpoint.cpp
        APPEND PROPERTY COMPILE_DEFINITIONS SORCERY_GUI_PROBES)
endif()

# Check HEAD at build time, including when a worktree switches branches without reconfiguring.
set(revision_header "${CMAKE_BINARY_DIR}/generated/expedition_revision.hpp")
# Clang's compilation database is configured without building the targets.
execute_process(COMMAND "${CMAKE_COMMAND}" "-DROOT=${CMAKE_SOURCE_DIR}" "-DOUTPUT=${revision_header}"
    "-DSOURCE_REVISION=${SORCERY_SOURCE_REVISION}" -P "${CMAKE_CURRENT_LIST_DIR}/revision.cmake"
    COMMAND_ERROR_IS_FATAL ANY)
add_custom_target(sorcery_revision
    COMMAND "${CMAKE_COMMAND}" "-DROOT=${CMAKE_SOURCE_DIR}" "-DOUTPUT=${revision_header}"
        "-DSOURCE_REVISION=${SORCERY_SOURCE_REVISION}" -P "${CMAKE_CURRENT_LIST_DIR}/revision.cmake"
    BYPRODUCTS "${revision_header}" VERBATIM)
add_dependencies(sorcery_engine sorcery_revision)
target_include_directories(sorcery_engine PRIVATE "${CMAKE_BINARY_DIR}/generated")
