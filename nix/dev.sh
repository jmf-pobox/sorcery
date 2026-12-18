set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
out=build/nix
read -ra flags <<< "$SORCERY_CMAKE_FLAGS"
flags+=(-DSORCERY_GUI_PROBES=ON)
if [[ $OSTYPE == darwin* ]]; then
    case ${1:-verify} in
        coverage|gameplay|visual|stress|verify-all)
            echo "$1 requires the Linux X11 test environment" >&2
            exit 2 ;;
    esac
fi

configure() {
    cmake -S . -B "$1" -G Ninja -DCMAKE_BUILD_TYPE=Debug -DSORCERY_BUILD_TESTS=ON \
        "${flags[@]}" "${@:2}"
}

build() {
    while IFS= read -r image; do
        if [[ ! -s $image ]] || head -c 80 "$image" | grep -aq 'git-lfs.github.com/spec'; then
            echo "Missing artwork: $image. Run git lfs pull." >&2
            exit 1
        fi
    done < <(git ls-files 'gfx/*.tga')
    configure "$out"
    cmake --build "$out" -j "${CMAKE_BUILD_PARALLEL_LEVEL:-6}"
}

test_game() {
    local registered name
    registered=$(ctest --test-dir "$out" -N)
    for name in enum_resource_compatibility preserve_saves_on_rebuild menu_keyboard_navigation saved_game_runtime_restoration \
        dice_notation character_rules inventory_rules expedition_state save_file_integrity state_reliability \
        campaign_progression room_encounters seed_reproducibility rewards chests; do
        if ! grep -q ": $name$" <<< "$registered"; then
            echo "Missing required test: $name" >&2
            exit 1
        fi
    done
    ctest --test-dir "$out" --output-on-failure --no-tests=error "$@"
}

coverage() {
    out=build/nix/coverage
    flags+=("-DCMAKE_CXX_FLAGS=--coverage -fprofile-update=atomic -g1")
    build
    find "$out" -name '*.gcda' -delete
    test_game
    smoke gameplay
    test -s "$out/CMakeFiles/sorcery.dir/src/sorcery.cpp.gcda"
    local reports=$out/reports
    mkdir -p "$reports"
    gcovr -j 4 --root . --filter '^(src|inc)/' --exclude-throw-branches --exclude-unreachable-branches \
        --fail-under-line 65 --fail-under-branch 53 --fail-under-function 74 \
        --merge-mode-functions merge-use-line-min --print-summary --json-summary "$reports/summary.json" \
        --lcov "$reports/coverage.info" --html-details "$reports/index.html" "$out"
}

sanitize() {
    out=build/nix/sanitize
    flags+=("-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all -g1")
    build
    # ASan intercepts dlopen, bypassing SDL2-compat's own runpath.
    if [[ $OSTYPE != darwin* ]]; then
        export LD_LIBRARY_PATH="$SORCERY_SDL3_LIB${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    fi
    test_game
}

stress() {
    local runs=${SORCERY_STRESS_RUNS:-10}
    [[ $runs =~ ^[1-9][0-9]*$ ]] || { echo 'Expected a positive SORCERY_STRESS_RUNS' >&2; exit 2; }
    build
    test_game --repeat "until-fail:$runs"
    for ((i=1; i<=runs; i++)); do
        echo "Game launch $i/$runs"
        smoke
    done
}

checks='-*,bugprone-use-after-move,performance-unnecessary-value-param,bugprone-dangling-handle'

lint() {
    configure "$out/index" -DSORCERY_PORTABLE_ENUMS=ON
    if (( $# == 0 )); then set -- src/display/ui/menunavigation.cpp src/types/meta.cpp; fi
    clang-tidy -p "$out/index" --checks="$checks" \
        --header-filter='/(inc|src)/' "$@"
}

quality() {
    local base=${1:-$(git merge-base origin/integration/alpha-3 HEAD)}
    git diff --check "$base"
    git-clang-format --diff "$base" -- src inc tests
    configure "$out/index" -DSORCERY_PORTABLE_ENUMS=ON
    git diff -U0 --no-color "$base" -- src inc tests |
        clang-tidy-diff -p1 -j 2 -path "$out/index" -checks="$checks" -warnings-as-errors='*' -quiet
    # Standalone cppcheck cannot parse Catch2's test-case macros. Clang checks the test changes above.
    local -a files
    mapfile -d '' files < <(git diff -z --name-only --diff-filter=ACMR "$base" -- 'src/*.cpp')
    if (( ${#files[@]} )); then
        cppcheck --enable=warning --std=c++23 --error-exitcode=1 --quiet "${files[@]}"
    fi
}

smoke() {
    if [[ $OSTYPE == darwin* ]]; then
        NSUnbufferedIO=YES SDL_AUDIODRIVER=dummy bash nix/smoke.sh "$out" startup
        return
    fi
    xvfb-run -a -s '-screen 0 2800x1000x24' env SDL_VIDEODRIVER=x11 SDL_AUDIODRIVER=dummy \
        __GLX_VENDOR_LIBRARY_NAME=mesa LIBGL_ALWAYS_SOFTWARE=1 bash nix/smoke.sh "$out" "${1:-smoke}"
}

replay() {
    local file=${1:-$out/last-failure.replay} version mode seed
    if [[ ! -f $file ]]; then echo "No recording at $file" >&2; return 2; fi
    read -r version mode seed < "$file"
    if [[ $version != sorcery-v1 || ! $mode =~ ^(smoke|gameplay)$ || ! $seed =~ ^[0-9]{1,10}$ ]]; then
        echo 'Invalid Sorcery replay header' >&2
        return 2
    fi
    build
    export SORCERY_REPLAY_FILE="$file" SORCERY_TEST_SEED="$seed"
    smoke "$mode"
}

case ${1:-verify} in
    build) build ;;
    test) build; test_game ;;
    unit|component|integration|chests|rewards) build; test_game -L "^$1$" ;;
    coverage) coverage ;;
    sanitize) sanitize ;;
    stress) stress ;;
    index) configure "$out/index" -DSORCERY_PORTABLE_ENUMS=ON ;;
    lint) shift; lint "$@" ;;
    quality) quality "${2:-}" ;;
    play) build; shift; exec "$out/dist/sorcery" "$@" ;;
    smoke|gameplay) build; smoke "$1" ;;
    replay) replay "${2:-}" ;;
    visual) build; smoke gameplay; bash tests/visual.sh "$out" ;;
    verify-all)
        sorcery-dev verify
        sorcery-dev coverage
        bash tests/visual.sh build/nix/coverage
        sorcery-dev sanitize
        sorcery-dev stress
        ;;
    verify)
        build
        test_game
        if [[ $OSTYPE == darwin* ]]; then
            otool -L "$out/dist/sorcery" > "$out/libraries.txt"
        else
            ldd "$out/dist/sorcery" > "$out/libraries.txt"
        fi
        if grep -E 'linuxbrew|/opt/homebrew/|/usr/local/|not found' "$out/libraries.txt"; then exit 1; fi
        lint
        smoke
        ;;
    *) echo 'Usage: sorcery-dev {build|unit|component|integration|rewards|chests|test|verify|verify-all|index|lint|quality|play|smoke|gameplay|replay|visual|coverage|sanitize|stress}' >&2; exit 2 ;;
esac
