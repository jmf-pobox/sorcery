# Run on sorcery-dev's private Xvfb display. Only the artwork and media are shared.
set -euo pipefail
out=$1
work=$(mktemp -d)
cleanup() {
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
"$work/sorcery" > "$out/smoke.log" 2>&1 &
pid=$!
window=$(timeout 20 xdotool search --onlyvisible --sync --name '^Sorcery$')
xdotool windowfocus "$window"

# FFmpeg keeps the active screen's music file open even with SDL dummy audio.
capture() {
    local deadline=$((SECONDS + 20))
    until readlink /proc/"$pid"/fd/* | grep -q "/$1.mp3$"; do
        if ! kill -0 "$pid" || (( SECONDS >= deadline )); then
            echo "Did not reach $1; see $out/smoke.log" >&2
            exit 1
        fi
        sleep 0.2
    done
    sleep 2 # Let the fade and resource loading finish before capturing.
    magick import -window "$window" "$out/$1.png"
    test "$(magick identify -format '%k' "$out/$1.png")" -gt 100
}
capture mainmenu
xdotool key Return
sleep 1
xdotool key Return
capture town
test -s "$work/sav/characters/1.json"
echo "New game reached the castle. Screenshots: $out/{mainmenu,town}.png"
