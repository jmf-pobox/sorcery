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

browse_reference() {
    start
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
    key MAINMENU:dialog Escape
    xdotool key Return
    timeout 20 tail --pid="$pid" -f /dev/null
    wait "$pid"
    pid=
}
