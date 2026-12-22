add_test(NAME game_build_mode COMMAND ${CMAKE_COMMAND}
    "-DGAME=$<TARGET_FILE:sorcery>" "-DDEVELOPMENT=${SORCERY_DEVELOPMENT}" "-DPROBES=${SORCERY_GUI_PROBES}"
    -P "${CMAKE_CURRENT_SOURCE_DIR}/check_build_modes.cmake")

add_executable(sorcery_dice_tests dice.cpp ../src/types/dice.cpp)
target_include_directories(sorcery_dice_tests PRIVATE ../inc)
add_test(NAME independent_dice_rolls COMMAND sorcery_dice_tests)
set_tests_properties(independent_dice_rolls PROPERTIES LABELS "unit;rules")

add_executable(sorcery_enum_tests enum_roundtrip.cpp ../src/types/meta.cpp)
target_include_directories(sorcery_enum_tests PRIVATE ../inc)
if(SORCERY_PORTABLE_ENUMS)
    target_compile_definitions(sorcery_enum_tests PRIVATE SORCERY_PORTABLE_ENUMS)
    target_link_libraries(sorcery_enum_tests PRIVATE magic_enum::magic_enum)
else()
    target_compile_options(sorcery_enum_tests PRIVATE -freflection)
endif()
add_test(NAME enum_resource_compatibility COMMAND sorcery_enum_tests)
add_test(NAME preserve_saves_on_rebuild
    COMMAND ${CMAKE_COMMAND}
        "-DTEST_ROOT=${CMAKE_CURRENT_BINARY_DIR}/save-initialization"
        "-DPROJECT_SOURCE=${CMAKE_SOURCE_DIR}"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/initialize_saves.cmake")

add_executable(sorcery_menu_tests menu_navigation.cpp ../src/display/ui/menunavigation.cpp)
target_include_directories(sorcery_menu_tests PRIVATE ../inc)
target_link_libraries(sorcery_menu_tests PRIVATE dear_imgui)
add_test(NAME menu_keyboard_navigation COMMAND sorcery_menu_tests)

add_executable(sorcery_combat_input_tests combat_input.cpp)
target_link_libraries(sorcery_combat_input_tests PRIVATE sorcery_engine sorcery_types)
add_test(NAME combat_keyboard_shortcuts COMMAND sorcery_combat_input_tests)
set_tests_properties(combat_keyboard_shortcuts PROPERTIES LABELS "component;input")

# Exercise real game/resource objects with isolated saves and no graphics window.
add_executable(sorcery_save_tests save_restore.cpp campaign.cpp encounters.cpp rewards.cpp chests.cpp properties.cpp
    prepared_party.cpp persistence_matrix.cpp)
if(NOT SORCERY_DEVELOPMENT)
    target_sources(sorcery_save_tests PRIVATE ../src/development/scenarioparty.cpp
        ../src/development/scenarioloadout.cpp)
endif()
target_include_directories(sorcery_save_tests PRIVATE ../inc)
get_target_property(sorcery_runtime_libraries sorcery LINK_LIBRARIES)
target_link_libraries(sorcery_save_tests PRIVATE ${sorcery_runtime_libraries})
# FileStore resolves the runtime assets next to the executable, as in the game.
add_dependencies(sorcery_save_tests sorcery)
# Keep disposable saves inside the developer-owned build tree. Each run creates
# an exclusive UUID child directory and only removes the directory it created.
add_test(NAME saved_game_runtime_restoration
    COMMAND sorcery_save_tests "${CMAKE_CURRENT_BINARY_DIR}")
set_tests_properties(saved_game_runtime_restoration PROPERTIES ENVIRONMENT "SDL_AUDIODRIVER=dummy")
configure_file(../scenarios/parties/experienced-six.json experienced-six.json COPYONLY)
add_test(NAME prepared_party COMMAND sorcery_save_tests "${CMAKE_CURRENT_BINARY_DIR}" prepared-party)
set_tests_properties(prepared_party PROPERTIES LABELS "integration;persistence"
    ENVIRONMENT "SDL_AUDIODRIVER=dummy;SORCERY_TEST_SESSION=1;SORCERY_TEST_SEED=12345")
add_test(NAME campaign_progression COMMAND sorcery_save_tests "${CMAKE_CURRENT_BINARY_DIR}" campaign)
add_test(NAME room_encounters COMMAND sorcery_save_tests "${CMAKE_CURRENT_BINARY_DIR}" encounters)
if(SORCERY_GUI_PROBES)
    add_test(NAME seed_reproducibility COMMAND ${CMAKE_COMMAND}
        "-DGAME_TEST=$<TARGET_FILE:sorcery_save_tests>" "-DROOT=${CMAKE_CURRENT_BINARY_DIR}"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/seeds.cmake")
    set_tests_properties(seed_reproducibility PROPERTIES LABELS "integration;random" TIMEOUT 45)
endif()
foreach(suite IN ITEMS rewards chests)
    add_test(NAME ${suite} COMMAND sorcery_save_tests "${CMAKE_CURRENT_BINARY_DIR}" ${suite})
    set_tests_properties(${suite} PROPERTIES LABELS "integration;${suite}" TIMEOUT 30
        ENVIRONMENT "SDL_AUDIODRIVER=dummy;SORCERY_TEST_SESSION=1")
endforeach()
set_tests_properties(campaign_progression room_encounters PROPERTIES LABELS "integration;campaign"
    ENVIRONMENT "SDL_AUDIODRIVER=dummy;SORCERY_TEST_SESSION=1")

set_tests_properties(enum_resource_compatibility PROPERTIES LABELS "unit;compatibility")
set_tests_properties(menu_keyboard_navigation PROPERTIES LABELS "component;input")
set_tests_properties(preserve_saves_on_rebuild saved_game_runtime_restoration
    PROPERTIES LABELS "integration;persistence")

option(SORCERY_RULE_TESTS "Build the Catch2 gameplay and persistence suites" OFF)
if(SORCERY_RULE_TESTS)
    find_package(Catch2 3 CONFIG REQUIRED)
    add_executable(sorcery_rules rules.cpp persistence.cpp)
    target_include_directories(sorcery_rules PRIVATE ../inc)
    # The game starts in core, but these tests enter through types. Rescan cyclic archives on Linux.
    target_link_libraries(sorcery_rules PRIVATE Catch2::Catch2WithMain
        $<$<PLATFORM_ID:Linux>:-Wl,--start-group> ${sorcery_runtime_libraries} $<$<PLATFORM_ID:Linux>:-Wl,--end-group>)
    add_test(NAME dice_notation COMMAND sorcery_rules "[dice]")
    add_test(NAME character_rules COMMAND sorcery_rules "[character]")
    add_test(NAME inventory_rules COMMAND sorcery_rules "[inventory]")
    add_test(NAME expedition_state COMMAND sorcery_rules "[expedition]")
    set_tests_properties(dice_notation character_rules inventory_rules PROPERTIES LABELS "unit;rules")
    set_tests_properties(expedition_state PROPERTIES LABELS "component;rules")
    add_test(NAME save_file_integrity COMMAND sorcery_rules "[persistence]")
    set_tests_properties(save_file_integrity PROPERTIES LABELS "integration;persistence")
    add_test(NAME state_reliability COMMAND sorcery_rules "[reliability]")
    set_tests_properties(state_reliability PROPERTIES LABELS "reliability" TIMEOUT 30)
endif()
