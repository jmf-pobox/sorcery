# Sourced only by the private virtual-display runner in smoke.sh.
click() {
    xdotool mousemove --window "${window:?}" "$1" "$2" sleep 0.25 click --repeat "${3:-1}" --delay 160 1
    xdotool mousemove 0 0
}

check_roster() {
    python3 tests/check_roster.py "${work:?}/sav/characters" "$1"
}

stay_at_inn() {
    key STAY Return
    key NOLEVELUP Return
    capture rest
    key INN Escape
}

buy_and_sell() {
    key STORE Return
    key BUY Return
    check_roster before
    key BUY Return
    check_roster bought
    key STORE Escape
    click 510 220
    expect_screen SELL
    key SELL Return
    check_roster sold
    key STORE Escape
    key SHOP Escape
}

transfer_item() {
    click 360 470
    expect_screen INSPECT
    # Inspect stats, both books and the inventory before giving an item to party member two.
    for x in 310 441 510 220; do
        click "$x" 166
        expect_screen INSPECT
    done
    click 350 452
    expect_screen INSPECT:dialog
    key INSPECT:dialog Return
    click 480 282
    expect_screen INSPECT
    check_roster traded
    click 780 480
    expect_screen CASTLE
}

rotate_party() {
    click 510 198
    expect_screen TAVERN
    click 510 219
    expect_screen REMOVE
    key REMOVE Return
    check_roster removed
    key TAVERN Escape
    click 510 198
    expect_screen ADD
    key ADD Return
    check_roster rejoined
    key TAVERN Escape
    click 510 240
    expect_screen REORDER
    capture order
    key TAVERN Escape
    key CASTLE Escape
}

create_character() {
    key CREATE_NAME Return
    click 500 302
    xdotool type --delay 100 Thalia
    click 651 302
    expect_screen CREATE_RACE
    key CREATE_ALIGNMENT Return
    key CREATE_CLASS Return
    # Spend the human's bonus on strength, then vitality. Exhausted steppers disable themselves.
    click 490 250 12
    click 490 299 12
    click 490 317 12
    click 640 230
    expect_screen CREATE_CONFIRM
    capture candidate
    click 674 504
    expect_screen TRAINING
    check_roster created
    click 510 315
    expect_screen ROSTER
    key INSPECT Return
    key ROSTER Escape
    key TRAINING Escape
}

chest_journey() {
    key CHEST F8
    capture chest
    key CHEST:dialog Return
    key CHEST Escape
    click 370 112 # Inspect with the thief.
    expect_screen CHEST:dialog
    click 480 299
    expect_screen CHEST
    sleep 1
    click 510 112 # The quickstart fighter has no CALFO slots.
    expect_screen CHEST:dialog
    click 480 259
    expect_screen CHEST:dialog
    key CHEST Escape
    click 650 112 # Choose a disarmer, then cancel the trap selection.
    expect_screen CHEST:dialog
    click 480 299
    expect_screen CHEST:dialog
    capture trap-selection
    key CHEST Escape
    key ENGINE Escape
    key CHEST F8
    click 225 112
    expect_screen CHEST:dialog
    key ENGINE Return
}

explore_maze() {
    # At the starting staircase, walk two squares north and try the west wall.
    key ENGINE F1
    capture help
    key ENGINE F1
    key ENGINE Up
    key ENGINE Up
    key ENGINE Left
    key ENGINE Up
    capture blocked
    key ENGINE Right
    key ENGINE Down
    key ENGINE x
    # Only returning to the stairs should reopen their prompt.
    key ENGINE:dialog Up
    key ENGINE Escape
}

check_console() {
    local console
    xdotool key grave
    console=$(timeout 10 xdotool search --sync --onlyvisible --name '^Sorcery Developer Console$')
    xdotool windowfocus "$console" mousemove --window "$console" 68 36 sleep 0.3 click 1 mousemove 0 0
    sleep 0.5
    magick import -window "$console" "${out:?}/profiler.png"
    # The pause button and recording label change, independently of the measured times.
    for state in paused resumed; do
        xdotool mousemove --window "$console" 25 59 sleep 0.3 click 1 mousemove 0 0
        sleep 0.4
        magick import -window "$console" "$out/$state.png"
    done
    for state in profiler paused resumed; do
        magick "$out/$state.png" -crop 280x21+5+49 +repage -depth 8 gray:- > "$work/$state"
    done
    if cmp -s "$work/profiler" "$work/paused"; then echo 'Profiler did not pause' >&2; exit 1; fi
    cmp "$work/profiler" "$work/resumed"
    xdotool windowfocus "$window" key grave
    sleep 0.5
    if xdotool search --onlyvisible --name '^Sorcery Developer Console$'; then
        echo 'Developer console stayed open' >&2
        exit 1
    fi
    xdotool windowfocus "$window"
}

browse_reference() {
    start --debug --profile
    check_console
    click 510 481
    expect_screen OPTIONS
    key MAINMENU Escape
    click 510 502
    expect_screen COMPENDIUM
    key ATLAS Return
    key ATLAS Down Return
    capture atlas
    key COMPENDIUM Escape
    key BESTIARY Down Return
    key COMPENDIUM Escape
    click 510 308
    expect_screen MUSEUM
    key COMPENDIUM Escape
    click 510 329
    expect_screen SPELLBOOK
    key COMPENDIUM Escape
    key MAINMENU Escape
    click 510 524
    expect_screen LICENSE
    key MAINMENU Escape
    quit_from_menu
}
