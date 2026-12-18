# Native startup on macOS; interactive checks run on Linux's private Xvfb display.
set -euo pipefail
out=$1
work=$(mktemp -d)
cleanup() {
    local status=$?
    if [[ $status != 0 && -n ${record:-} && -f $record ]]; then
        if [[ -z ${SORCERY_REPLAY_FILE:-} ]]; then cp "$record" "$out/last-failure.replay"; fi
        echo "Replay with: nix run .#replay -- $record" >&2
    fi
    if [[ -n ${pid:-} ]]; then
        kill -KILL "$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
cp -r "$out/dist/sorcery" cfg dat "$work/"
mkdir -p "$work/sav/characters" "$work/sav/states"
ln -s "$PWD/$out/dist/"{doc,gfx,sfx,vfx} "$work/"
log=$out/smoke.log
mode=${2:-smoke}
: > "$log"

capture() {
    magick import -window "$window" "$out/$1.png"
    test "$(magick identify -format '%k' "$out/$1.png")" -gt 100
}

expect_screen() {
    if [[ $mode != startup ]]; then step expect "$1"; fi
    local deadline=$((SECONDS + 20))
    until [[ $(awk '/^FRAME / {screen=$2} END {print screen}' "$log") == "$1" ]]; do
        if ! kill -0 "$pid" || (( SECONDS >= deadline )); then
            echo "Did not reach $1; see $log" >&2
            if [[ $mode == startup ]]; then
                echo 'Run the macOS startup check from an unlocked graphical session.' >&2
            fi
            tail -15 "$log" >&2
            if [[ $mode != startup ]]; then capture failure || true; fi
            exit 1
        fi
        sleep 0.1
    done
    # Module::_fade consumes input for 500 ms after the first presented frame.
    if [[ $1 == MAINMENU || $1 == CASTLE ]]; then sleep 1.6; else sleep 0.8; fi
    if [[ $(awk '/^FRAME / {screen=$2} END {print screen}' "$log") != "$1" ]]; then
        echo "Left $1 before input; see $log" >&2
        capture failure || true
        exit 1
    fi
}

start() {
    if [[ $mode != startup ]]; then step launch "$@"; fi
    echo 'FRAME START' >> "$log"
    SORCERY_TEST_SESSION=1 "$work/sorcery" "$@" >> "$log" 2>&1 &
    pid=$!
    if [[ $mode == startup ]]; then return; fi
    window=$(timeout 20 xdotool search --onlyvisible --sync --name '^Sorcery$')
    xdotool windowfocus "$window"
    xdotool mousemove 0 0
    if [[ ${1:-} == --start-engine ]]; then expect_screen ENGINE:dialog; else expect_screen MAINMENU; fi
}

key() {
    local next=$1
    shift
    xdotool key --delay 160 "$@"
    expect_screen "$next"
}

quit_from_menu() {
    key MAINMENU:dialog Escape
    xdotool key Return
    timeout 20 tail --pid="$pid" -f /dev/null
    wait "$pid"
    pid=
}

leave_game() {
    key "$1:dialog" Escape
    key MAINMENU Return
    quit_from_menu
}

if [[ $mode == startup ]]; then
    start
    expect_screen MAINMENU
    kill -0 "$pid"
    echo 'Sorcery presented MAINMENU'
    exit 0
fi

# shellcheck source=nix/journeys.sh
source nix/journeys.sh
export SORCERY_TEST_SEED=${SORCERY_TEST_SEED:-12345}
if [[ ! $SORCERY_TEST_SEED =~ ^[0-9]{1,10}$ ]] || (( 10#$SORCERY_TEST_SEED > 4294967295 )); then
    echo 'Expected a decimal uint32 SORCERY_TEST_SEED' >&2
    exit 2
fi
# Record inputs and screen assertions. On replay run only the checked-in scenario,
# checking its recorded prefix before sending events. Never execute commands from a recording.
if [[ -n ${SORCERY_REPLAY_FILE:-} ]]; then
    cp -- "$SORCERY_REPLAY_FILE" "$work/expected"
    exec 3< "$work/expected"
fi
record=$(mktemp "$out/$mode-XXXXXXXX.replay")
step() {
    local line expected
    printf -v line '%s ' "$@"
    line=${line% }
    if [[ -n ${SORCERY_REPLAY_FILE:-} ]] && IFS= read -r expected <&3 && [[ $line != "$expected" ]]; then
        echo "Replay diverged at: $line" >&2
        exit 1
    fi
    printf '%s\n' "$line" >> "$record"
}
step sorcery-v1 "$mode" "$SORCERY_TEST_SEED"
echo "Recording $mode with seed $SORCERY_TEST_SEED: $record"
xdotool() {
    local arg
    local -a args=()
    for arg in "$@"; do
        if [[ $arg == "${window:-}" ]]; then arg=GAME; elif [[ $arg == "${console:-}" ]]; then arg=CONSOLE; fi
        args+=("$arg")
    done
    step input "${args[@]}"
    command xdotool "$@"
}
start
capture mainmenu
if [[ $mode == gameplay ]]; then
    # Capture the complete resized window, including its right edge.
    xdotool windowsize --sync "$window" 1280 720
    sleep 1
    capture wide
    xdotool windowsize --sync "$window" 1028 600
    sleep 1
fi
key MAINMENU:dialog Return
capture confirm
key CASTLE Return
capture town
test -s "$work/sav/characters/1.json"
if [[ $mode == gameplay ]]; then
    key TAVERN Return
    capture tavern
    key CASTLE Escape
    # Exercise mouse selection followed by keyboard navigation on the stock 1028x600 layout.
    for entry in INN:219 SHOP:240 TEMPLE:261 EDGEOFTOWN:282; do
        xdotool mousemove --window "$window" 510 "${entry#*:}" sleep 0.3 click 1
        xdotool mousemove 0 0
        expect_screen "${entry%:*}"
        capture "${entry%:*}"
        case $entry in
            INN:*) stay_at_inn ;;
            SHOP:*) buy_and_sell ;;
        esac
        if [[ $entry != EDGEOFTOWN:* ]]; then key CASTLE Escape; fi
        if [[ $entry == SHOP:* ]]; then
            transfer_item
            rotate_party
        fi
    done
    key TRAINING Return
    capture training
    create_character
    key EDGEOFTOWN Escape
    key CASTLE Escape
    click 510 282 # Edge of Town
    expect_screen EDGEOFTOWN
    key EDGEOFTOWN F1
    key EDGEOFTOWN Escape # Dismiss help without leaving town.
    click 510 282 # Leave Game
    expect_screen EDGEOFTOWN:dialog
    key EDGEOFTOWN Escape # Cancel the confirmation.
    click 510 282
    expect_screen EDGEOFTOWN:dialog
    click 435 318 # Yes
    expect_screen MAINMENU
    quit_from_menu
    test -s "$work/sav/game.json"
    start
    key CASTLE Down Return
    capture continued
    check_roster continued
fi
# Normal SDL shutdown flushes GCC's counters and detects teardown failures.
leave_game CASTLE
if [[ $mode == gameplay ]]; then
    # Only change the copy in this disposable session. Trap effects are tested separately.
    python3 - "$work/dat/rewards.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
next(row for row in data['reward'] if row['id'] == 15)['trap mask'] = 0
path.write_text(json.dumps(data))
PY
    start --start-engine
    key ENGINE Escape
    capture maze
    xdotool key F9
    sleep 1
    test -s "$work/sav/states/save_state.b64"
    # Compare the actual compass arrow, excluding the animated wallpaper and log.
    compass() {
        magick import -window "$window" png:- | magick png:- -crop 68x68+920+38 +repage -colorspace gray -threshold 35% -depth 8 gray:-
    }
    compass > "$work/north"
    xdotool key Right
    sleep 1
    compass > "$work/east"
    if cmp -s "$work/north" "$work/east"; then echo 'Turn did not change compass' >&2; exit 1; fi
    xdotool key F10
    sleep 1
    compass > "$work/restored"
    cmp "$work/north" "$work/restored"
    key AUTOMAP m
    capture automap
    key ENGINE Escape
    explore_maze
    chest_journey
    # Wait for queued treasure messages before opening camp.
    sleep 9
    key ENGINE:dialog Escape
    capture camp
    key CASTLE Down Down Down Return
    leave_game CASTLE
    browse_reference
fi
if [[ -n ${SORCERY_REPLAY_FILE:-} ]] && IFS= read -r extra <&3; then
    echo "Unhandled replay step: $extra" >&2
    exit 1
fi
echo "Passed $mode. Screenshots and screen trace: $out"
