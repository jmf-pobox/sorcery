# Compare complete encounter sequences within a toolchain. Distributions can differ between standard libraries.
function(sample seed name)
    execute_process(COMMAND "${CMAKE_COMMAND}" -E env SDL_AUDIODRIVER=dummy SORCERY_TEST_SESSION=1
        "SORCERY_TEST_SEED=${seed}" "${GAME_TEST}" "${ROOT}" encounters
        OUTPUT_VARIABLE output COMMAND_ERROR_IS_FATAL ANY)
    string(REGEX MATCHALL "(RNG|GROUP) [0-9 -]+" trace "${output}")
    list(LENGTH trace count)
    if(count LESS 11)
        message(FATAL_ERROR "Missing random stream or encounter data")
    endif()
    set(${name} "${trace}" PARENT_SCOPE)
endfunction()

sample(817294 first)
sample(817294 replay)
sample(817295 different)
if(NOT first STREQUAL replay OR first STREQUAL different)
    message(FATAL_ERROR "Identical seeds must reproduce the same sequence and changed seeds must alter it")
endif()
