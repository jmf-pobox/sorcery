# Keep the definitions local to the source files that call development code.
target_sources(sorcery_core PRIVATE src/development/expedition.cpp src/development/checkpoint.cpp
    src/development/scenarioparty.cpp src/development/scenarioloadout.cpp)
target_sources(sorcery_engine PRIVATE src/development/handoff.cpp)
set_property(SOURCE src/sorcery.cpp src/core/application.cpp src/core/module.cpp src/engine/engine.cpp
    APPEND PROPERTY COMPILE_DEFINITIONS SORCERY_DEVELOPMENT)
set_property(SOURCE src/core/random.cpp src/display/animation.cpp src/display/ui/ui.cpp
    src/types/monster/encountergenerator.cpp src/engine/engine.cpp
    APPEND PROPERTY COMPILE_DEFINITIONS SORCERY_GUI_PROBES)

set(handoff_revision "unversioned")
if(EXISTS "${CMAKE_SOURCE_DIR}/.git")
    execute_process(COMMAND git rev-parse --verify HEAD WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        OUTPUT_VARIABLE revision OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE revision_status)
    if(revision_status EQUAL 0)
        set(handoff_revision "${revision}")
    endif()
endif()
set_property(SOURCE src/development/handoff.cpp APPEND PROPERTY COMPILE_DEFINITIONS
    SORCERY_HANDOFF_REVISION="${handoff_revision}")
