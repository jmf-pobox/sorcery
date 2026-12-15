#!/usr/bin/env bash
# Compare bright text and borders only. Ignore animated backgrounds, names and the cursor.
set -euo pipefail
out=${1:?Path to gameplay screenshots required}
mkdir -p "$out/visual"
failed=0

compare_region() {
    local screen=$1 geometry=$2 size=${3:-1028x600}
    local expected="tests/visual/$screen.png" actual="$out/visual/$screen.png"
    if [[ $(magick identify -format '%wx%h' "$out/$screen.png") != "$size" ]]; then
        echo "Unexpected $screen dimensions (expected $size)" >&2
        failed=1
        return
    fi
    magick "$out/$screen.png" -crop "$geometry" +repage -colorspace Gray -threshold 45% -strip "$actual"
    if [[ ! -f $expected ]]; then
        echo "Missing reference $expected" >&2
        failed=1
        return
    fi
    if ! magick compare -metric AE "$expected" "$actual" "$out/visual/$screen-diff.png" 2> "$out/visual/$screen.txt"; then
        echo "$screen: $(cat "$out/visual/$screen.txt") pixels differ; see $out/visual/$screen-diff.png" >&2
        failed=1
    fi
}

compare_region mainmenu 650x132+189+425
compare_region wide 780x158+250+506 1280x720
compare_region confirm 720x85+154+256
compare_region town 350x110+339+187
compare_region tavern 350x110+339+187
compare_region INN 320x29+354+185
compare_region SHOP 320x29+354+185
compare_region TEMPLE 520x110+254+148
compare_region EDGEOFTOWN 350x110+339+187
compare_region training 350x110+339+236
compare_region maze 150x36+439+25
compare_region automap 300x445+61+57
compare_region camp 380x152+324+222
exit "$failed"
