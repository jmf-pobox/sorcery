"""Reproduce an exploration journey in a fresh game."""

import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

import pytest
from typer import echo

from sorcery_test.adapters.combat import LEAVE_IN_PEACE, RUN, CombatChoice
from sorcery_test.adapters.controls import Controls
from sorcery_test.adapters.display import private_display
from sorcery_test.adapters.equipment import Equipment
from sorcery_test.adapters.journey import _Journey, record, replay
from sorcery_test.adapters.observations import Observations
from sorcery_test.adapters.process import GameProcess
from sorcery_test.adapters.recording import digest
from sorcery_test.adapters.saves import character, inventory
from sorcery_test.adapters.tools import run as run_tool
from sorcery_test.adapters.visual import region
from sorcery_test.domain.session import JourneyError
from sorcery_test.dsl import Effects, load_scenario
from sorcery_test.generators import Case


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize("name", ["room-b8", "wandering-b1"])
def test_named_encounter(name: str, tmp_path: Path) -> None:
    """Compare the same trigger across recording, replay and human launch."""
    room = name == "room-b8"
    seed = 12345 if room else 32
    trigger = "walk_forward" if room else "turn_left"
    approach = () if room else ("turn_right", "turn_left", "turn_around")
    folder = record(name, (trigger,), approach=approach, seed=seed)
    saved = (folder / "exploration.bin").read_bytes()
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    assert state["seed"] == seed
    assert state["turn"] == len(approach)
    expected = (-8, 8, 2, "NORTH") if room else (-1, 0, 1, "SOUTH")
    position = (state["depth"], state["x"], state["y"], state["facing"])
    assert position == expected
    assert len(state["party"]) == 6
    repeated = replay(folder)
    pids = set()
    for run in (folder, repeated):
        result = json.loads((run / "result.json").read_bytes())
        pids.add(result["pid"])
        assert result["final"] == {"screen": "COMBAT", "unplayed": []}
        (step,) = result["steps"]
        assert step["action"] == trigger
        assert step["screen"] == "COMBAT"
        if not room:
            assert step["rolls"] == [7]
        assert (run / "combat.png").stat().st_size > 0
    assert len(pids) == 2
    key = "Up" if room else "Left"
    with _player(folder, tmp_path / "interactive") as (_, controls, _):
        initial = json.loads((tmp_path / "interactive/initial.json").read_bytes())
        assert initial.pop("elapsed_ms") > 0
        assert initial == state
        controls.key(trigger, key)
        controls.screen("COMBAT")
    encounter = _encounter(folder, room=room)
    assert encounter == _encounter(repeated, room=room)
    assert encounter == _encounter(tmp_path / "interactive", room=room)
    if room:
        assert encounter["room"] in state["occupied"]
        assert encounter["groups"]
    else:
        assert encounter["trigger_roll"] == 7
    assert (folder / "exploration.bin").read_bytes() == saved
    echo(
        f"Room {encounter['room']}"
        if room
        else f"Wandering roll {encounter['trigger_roll']}"
    )
    for field in ("groups", "surprise"):
        echo(f"{field}: {encounter.get(field, 'unavailable')}")
    echo(f"{name}: seed {seed}, build {state['revision']}, press {key}")
    echo(
        "nix develop -c uv run --frozen python -m "
        f"sorcery_test.adapters.journey {shlex.quote(str(folder))}"
    )


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize(("seed", "choice"), [(2, LEAVE_IN_PEACE), (12345, RUN)])
def test_combat_choice(seed: int, choice: CombatChoice, tmp_path: Path) -> None:
    """Replay both B8 exits. Alpha 4 always allows escape; rounds are placeholders.

    A peaceful departure clears the occupied room. Running leaves it occupied.
    These checks make no assumptions about future escape odds or combat damage.
    """
    folder = record("room-b8", ("walk_forward",), seed=seed)
    original = digest(folder / "exploration.bin")
    before = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    room = _encounter(folder, room=True)["room"]
    assert room in before["occupied"]
    occupied = before["occupied"].copy()
    if choice is LEAVE_IN_PEACE:
        occupied.remove(room)
    results = []
    pids = set()
    for attempt in ("first", "repeat"):
        evidence = tmp_path / attempt
        with _player(folder, evidence) as (game, controls, _):
            pids.add(game.pid)
            controls.screen("ENGINE")
            controls.key("walk_forward", "Up")
            controls.screen("COMBAT")
            assert _encounter(evidence, room=True) == _encounter(folder, room=True)
            choice.play(game, controls)
            controls.screen("ENGINE")
            offset = controls.key("check_party", "F6")
            after = controls.reports.read(game, "CAPTURE", offset)
            assert (after["depth"], after["x"], after["y"], after["turn"]) == (
                -8,
                8,
                3,
                1,
            )
            assert after["party"] == before["party"]
            assert after["occupied"] == occupied
            results.append(after)
    assert len(pids) == 2
    assert results[0] == results[1]
    assert digest(folder / "exploration.bin") == original


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_combat_exit_clears_fear_and_sleep(tmp_path: Path) -> None:
    scenario = load_scenario("room-b8").derive(
        "recover-after-combat",
        characters={"Gareth": {"status": "AFRAID"}, "Mira": {"status": "ASLEEP"}},
    )
    resolved = tmp_path / "scenario.json"
    resolved.write_text(scenario.resolve())
    folder = record(resolved, ("walk_forward",), seed=12345)
    before = json.loads((folder / "checkpoint.json").read_bytes())["state"]["party"]
    assert [hero["status"] for hero in before[:2]] == ["AFRAID", "ASLEEP"]
    with _player(folder, tmp_path / "escape") as (game, controls, _):
        controls.key("enter_room", "Up")
        controls.screen("COMBAT")
        RUN.play(game, controls)
        after = _Journey._capture(controls, game)["party"]
    for hero in before[:2]:
        hero["status"] = "OK"
    assert after == before


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize("blocked", [False, True])
def test_pack_actions(tmp_path: Path, blocked: bool) -> None:
    """Check duplicate helms, a full pack, a curse and a class-changing dagger."""
    helm = {"type": "HELM", "equipped": False, "known": True}
    cursed = dict(helm, type="HELM_OF_CURSES", equipped=True)
    dagger = dict(helm, type="DAGGER_OF_THIEVES")
    scenario = load_scenario("injured-party").derive(
        "camp-gear",
        characters={
            "Gareth": {"add_items": [helm, cursed if blocked else helm]},
            "Mira": {"add_items": [helm] * 5 if blocked else []},
            "Pip": {"add_items": [dagger]},
        },
    )
    source = tmp_path / "gear.json"
    source.write_text(scenario.resolve())
    folder = record(source, ("turn_right",), seed=42)
    original = digest(folder / "exploration.bin")
    party = json.loads((folder / "checkpoint.json").read_bytes())["state"]["party"]
    results = []
    for attempt in ("first", "repeat"):
        evidence = tmp_path / attempt
        with _player(folder, evidence) as (game, controls, root):
            (evidence / "visual").mkdir()
            gear = Equipment(controls, tuple(hero["name"] for hero in party))
            if blocked:
                gear.remove("Gareth", "HELM_OF_CURSES")
                region(evidence, "remove-result", "299x17+294+355")
                gear.trade("Gareth", "HELM", "Mira", expect_full=True)
                region(evidence, "trade-result", "430x17+293+272")
            else:
                gear.equip("Gareth", "HELM", occurrence=2)
                saved = character(root, 1).findall("value21/value0/*")
                assert [item.findtext("value3") for item in saved[-2:]] == [
                    "false",
                    "true",
                ]
                gear.remove("Gareth", "HELM", occurrence=2)
                region(evidence, "remove-menu", "130x17+294+355")
                assert (
                    character(root, 1).findtext("value21/value0/value5/value3")
                    == "false"
                )
                gear.trade("Gareth", "HELM", "Mira")
                gear.invoke("Pip", "DAGGER_OF_THIEVES")
                region(evidence, "invoke-result", "85x18+470+268")
            offset = controls.key("check_gear", "F6")
            final = controls.reports.read(game, "CAPTURE", offset)["party"]
            packs = [inventory(character(root, n)) for n in (1, 2, 3)]
            for number, hero in enumerate(final, 1):
                saved = character(root, number).findall("value21/value0/*")
                for entry, item in zip(saved, hero["inventory"], strict=True):
                    for field, flag in ((2, "known"), (3, "equipped"), (4, "cursed")):
                        assert (
                            entry.findtext(f"value{field}") == str(item[flag]).lower()
                        )
            if blocked:
                assert final == party
                assert packs == [
                    [13, 17, 8, 15, 14, 78],
                    [11, 1] + [14] * 6,
                    [10, 18, 7, 83],
                ]
            else:
                assert packs == [[13, 17, 8, 15, 14], [11, 1, 14, 14], [10, 18, 7, 0]]
                assert final[0]["inventory"] == party[0]["inventory"][:-1]
                assert final[1]["inventory"] == party[1]["inventory"] + [
                    party[0]["inventory"][-1]
                ]
                assert final[2]["class"] == "NINJA"
                assert final[2]["inventory"] == party[2]["inventory"][:-1] + [
                    {
                        "type": "BROKEN_ITEM",
                        "known": True,
                        "equipped": False,
                        "cursed": False,
                        "usable": False,
                    }
                ]
                assert final[3:] == party[3:]
            results.append(final)
    assert results[0] == results[1]
    assert digest(folder / "exploration.bin") == original


def _chest_actor(controls: Controls, action: str, button: int, slot: int) -> None:
    controls.screen("CHEST")
    controls.click(action, button, 112)
    controls.screen("CHEST:dialog")
    controls.click(f"{action}: party slot {slot}", 480, 260 + 21 * (slot - 1))


def _chest_image(
    game: GameProcess, controls: Controls, label: str, crop: str, evidence: str
) -> None:
    directory = controls.reports.directory
    deadline = game.now() + 8
    while True:
        controls.capture(label)
        try:
            region(directory, label, crop)
        except JourneyError:
            if game.now() >= deadline:
                raise
            game.pause(0.05)
        else:
            (directory / f"{label}.png").rename(directory / f"{evidence}.png")
            return


def _chest_result(
    game: GameProcess, controls: Controls, label: str, evidence: str
) -> None:
    _chest_image(game, controls, label, "286x17+370+290", evidence)
    # The one-second result message blocks further chest input while visible.
    game.pause(1.1)


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
@pytest.mark.parametrize("trigger_trap", [False, True])
def test_seeded_room_chest(tmp_path: Path, trigger_trap: bool) -> None:
    """Reach the B8 chest through combat and check its award on two fresh launches."""
    folder = record("room-b8", ("walk_forward",), seed=2)
    original = digest(folder / "exploration.bin")
    before = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    room = _encounter(folder, room=True)["room"]
    occupied = before["occupied"].copy()
    occupied.remove(room)
    party = deepcopy(before["party"])
    assert party[2]["name"] == "Pip"
    assert party[3]["name"] == "Clara" and party[3]["divine"][1] == 1
    party[3]["divine"][1] = 0
    for hero in party:
        hero["gold"] += 78
    # The trap roll also changes the next draw used to distribute the staff.
    recipient = party[0 if trigger_trap else 5]
    assert len(recipient["inventory"]) < 8
    results = []
    for attempt in ("first", "repeat"):
        evidence = tmp_path / attempt
        with _player(folder, evidence) as (game, controls, _):
            (evidence / "visual").mkdir()
            controls.key("enter_room", "Up")
            controls.screen("COMBAT")
            _chest_image(
                game, controls, "combat-friendly", "535x18+202+377", "friendly"
            )
            controls.key("fight_friendly_group", "f")
            # Combat rounds are placeholders. Use the real choice menu for each hero.
            for hero in party:
                controls.screen("COMBAT")
                _chest_image(
                    game,
                    controls,
                    "chest-parry-menu",
                    "535x18+202+377",
                    f"parry-{hero['id']}",
                )
                controls.key(f"{hero['name']} parries", "p")
            _chest_actor(controls, "Pip inspects", 370, 3)
            _chest_result(game, controls, "chest-splinters", "inspection")
            _chest_actor(controls, "Clara casts CALFO", 510, 4)
            _chest_result(game, controls, "chest-splinters", "calfo")
            attempts = (
                ((216, "chest-triggered"),)
                if trigger_trap
                else ((300, "chest-disarm-failed"), (300, "chest-disarmed"))
            )
            for row, result in attempts:
                _chest_actor(controls, "Pip disarms", 650, 3)
                game.pause(0.35)
                controls.screen("CHEST:dialog")
                controls.click(
                    "Poison Needle" if trigger_trap else "Splinters", 480, row
                )
                _chest_result(game, controls, result, result)
            state = _Journey._capture(controls, game)
            assert state["occupied"] == occupied
            actual = deepcopy(state["party"])
            staff = actual[0 if trigger_trap else 5]["inventory"].pop()
            assert staff["type"] == "STAFF_PLUS_2" and not staff["known"]
            assert actual == party
            results.append(state)
            departure = controls.move("leave_cleared_room", "Up", "forward")
            assert (departure["x"], departure["y"]) == (8, 4)
            controls.screen("ENGINE")
            controls.key("revisit_cleared_room", "Down")
            if trigger_trap:
                # The extra trap rolls lead to a wandering fight on this return step.
                controls.screen("COMBAT")
                RUN.play(game, controls)
            reentry = _Journey._capture(controls, game)
            assert (reentry["x"], reentry["y"]) == (8, 3)
            assert reentry["turn"] == state["turn"] + 2
            assert reentry["occupied"] == occupied
            assert reentry["party"] == state["party"]
    assert results[0] == results[1]
    assert digest(folder / "exploration.bin") == original


def _encounter(run: Path, *, room: bool) -> dict[str, object]:
    lines = (run / "game.log").read_text(errors="replace").splitlines()
    assert "FRAME COMBAT" in lines
    before = lines[: lines.index("FRAME COMBAT")]
    events = [
        line.split(" ", 1)
        for line in before
        if line.startswith(("ROOM_ENCOUNTER ", "WANDERING_ENCOUNTER "))
    ]
    report: dict[str, object] = {}
    if room or events:
        ((origin, payload),) = events
        assert origin == ("ROOM_ENCOUNTER" if room else "WANDERING_ENCOUNTER")
        report = json.loads(payload)
    if not room:
        rolls = [s for s in before if s.startswith("ENCOUNTER_ROLL ")]
        assert rolls
        report["trigger_roll"] = int(rolls[-1].split()[1])
    return report


def test_wandering_trigger(tmp_path: Path) -> None:
    """Ignore approach rolls and any later encounter after combat starts."""
    (tmp_path / "game.log").write_text(
        "ENCOUNTER_ROLL 7\nENCOUNTER_ROLL 21\nFRAME COMBAT\nENCOUNTER_ROLL 7\n"
    )
    assert _encounter(tmp_path, room=False) == {"trigger_roll": 21}


@contextmanager
def _player(
    folder: Path, evidence: Path, *args: str, interrupt: bool = False
) -> Iterator[tuple[GameProcess, Controls, Path]]:
    evidence.mkdir()
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    reports = Observations(evidence, "manual", state["seed"])
    shutil.copyfile(folder / "resolved.json", evidence / "resolved.json")
    reports.reproduction = (
        "nix develop -c uv run --frozen python -m sorcery_test.adapters.journey "
        + shlex.join([str(folder), *args])
    )
    with private_display(evidence) as env, reports.log.open("wb") as log:
        child = subprocess.Popen(
            [sys.executable, "-m", "sorcery_test.adapters.journey", str(folder), *args],
            env=os.environ | env | {"SORCERY_HANDOFF": "1"},
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            wrapper = GameProcess(child, reports.log)
            reports.read(wrapper, "HANDOFF")
            window = (
                run_tool(
                    ["xdotool", "search", "--onlyvisible", "--name", "^Sorcery$"],
                    env=env,
                    capture=True,
                    timeout=5,
                )
                .decode()
                .strip()
            )
            assert window.isdigit()
            pid = int(
                run_tool(
                    ["xdotool", "getwindowpid", window],
                    env=env,
                    capture=True,
                    timeout=5,
                )
            )
            assert os.getpgid(pid) == child.pid
            root = Path(f"/proc/{pid}/cwd").resolve()
            run_tool(["xdotool", "windowfocus", window], env=env, timeout=5)
            yield wrapper, Controls(wrapper, env, window, reports), root
            if interrupt:
                # A terminal delivers Ctrl-C to the entire foreground group.
                os.killpg(child.pid, signal.SIGINT)
                assert child.wait(timeout=10) == 130
                assert not Path(f"/proc/{pid}").exists()
                assert not root.exists()
                assert b"Traceback" not in reports.log.read_bytes()
            else:
                os.kill(pid, signal.SIGTERM)
                assert child.wait(timeout=25) == 0
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=10)


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_interactive_progress(tmp_path: Path) -> None:
    folder = record("injured-party", ("turn_right",))
    original = (folder / "exploration.bin").read_bytes()
    saved = folder / "progress/exploration.bin"
    assert not saved.exists()
    with _player(folder, tmp_path / "play") as (game, controls, root):
        controls.move("walk_forward", "Up", "forward")
        offset = controls.key("checkpoint", "F6")
        captured = controls.reports.read(game, "CAPTURE", offset)
        assert captured["x"] == 11
        assert captured["turn"] == 1
        assert saved.is_file(), "F6 confirmed but no persistent checkpoint exists"
        good = saved.read_bytes()
        assert good != original
        controls.move("turn_right", "Right", "right")
        # Make the next atomic save fail without touching the good checkpoint.
        staging = saved.parent / f"pending-{root.name}"
        staging.mkdir()
        offset = controls.key("checkpoint", "F6")
        deadline = game.now() + 8
        while b"CHECKPOINT_REJECTED" not in controls.reports.log.read_bytes()[offset:]:
            if game.now() >= deadline:
                pytest.fail("No rejection after forcing a checkpoint write failure")
            game.pause(0.05)
        controls.capture("write-failed")
        assert saved.read_bytes() == good
        staging.rmdir()
    assert not root.exists()
    with _player(folder, tmp_path / "resume", "resume", interrupt=True) as (
        game,
        controls,
        _,
    ):
        resumed = json.loads((controls.reports.directory / "initial.json").read_bytes())
        resumed.pop("elapsed_ms")
        assert resumed == captured
    with _player(folder, tmp_path / "original") as (_, controls, _):
        fresh = json.loads((controls.reports.directory / "initial.json").read_bytes())
        fresh.pop("elapsed_ms")
        assert fresh == json.loads((folder / "checkpoint.json").read_bytes())["state"]
    replay(folder)
    assert (folder / "exploration.bin").read_bytes() == original
    assert saved.read_bytes() == good


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_combat_stops_exploration(tmp_path: Path) -> None:
    scenario = (
        Case.generate(32)
        .scenario()
        .derive("combat-32", effects=Effects(maporfic=True, latumapic=True))
    )
    source = tmp_path / "combat.json"
    source.write_text(scenario.resolve())
    route = ("turn_left", "walk_forward")
    folder = record(
        source, route, approach=("turn_right", "turn_left", "turn_around"), seed=32
    )
    saved = (folder / "exploration.bin").read_bytes()
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    assert state["turn"] == 3
    assert state["facing"] == "SOUTH"
    with pytest.raises(ValueError, match="actions"):
        replay(folder, ("turn_left", "turn_right"))
    repeated = replay(folder, route)
    assert (folder / "exploration.bin").read_bytes() == saved
    pids = set()
    for run in (folder, repeated):
        result = json.loads((run / "result.json").read_bytes())
        pids.add(result["pid"])
        assert result["steps"] == [
            {"action": "turn_left", "screen": "COMBAT", "rolls": [7]}
        ]
        assert result["final"] == {"screen": "COMBAT", "unplayed": ["walk_forward"]}
        # The encounter panel's white border is dimmed during fade-in.
        assert _brightness(run / "combat.png") == 255
        assert not (run / "failure.json").exists()
        sent = [
            json.loads(line)["action"]
            for line in (run / "actions.jsonl").read_text().splitlines()
        ]
        assert sent == (
            ["turn_right", "turn_left", "turn_around", "checkpoint"]
            if run == folder
            else []
        ) + ["turn_left"]
    assert len(pids) == 2
    _interactive(folder, tmp_path)


def _brightness(image: Path) -> int:
    return int(
        run_tool(
            [
                "magick",
                image,
                "-crop",
                "740x12+144+16",
                "+repage",
                "-format",
                "%[fx:round(255*maxima)]",
                "info:",
            ],
            capture=True,
            timeout=5,
        )
    )


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Private Xvfb required")
def test_checkpoint_journey(tmp_path: Path) -> None:
    actions = ("turn_around", "walk_forward", "turn_left", "walk_forward")
    folder = record("injured-party", actions, approach=("walk_forward",))
    original = (folder / "exploration.bin").read_bytes()
    with pytest.raises(ValueError, match="action"):
        replay(folder, (*actions[:-1], "turn_right"))
    result = replay(folder, actions)
    assert (folder / "exploration.bin").read_bytes() == original
    before, after = [
        json.loads((d / "result.json").read_text()) for d in (folder, result)
    ]
    assert before["pid"] != after["pid"]
    assert before["steps"] == after["steps"]
    assert len(after["steps"]) == 4
    assert after["steps"][0]["movement"]["turn"] == 2
    assert after["steps"][-1]["movement"]["turn"] == 5
    assert all(s["rolls"] for s in after["steps"])
    assert before["final"] == after["final"]
    copy = shutil.copytree(folder, folder.with_name(folder.name + "-divergence"))
    (copy / "exploration.bin").write_bytes(original[:-1])
    with pytest.raises(ValueError, match="checkpoint"):
        replay(copy)
    (copy / "exploration.bin").write_bytes(original)
    before["steps"][1]["rolls"] = [-1]
    result_file = copy / "result.json"
    result_file.write_text(json.dumps(before))
    result_file.with_suffix(".sha256").write_text(json.dumps(digest(result_file)))
    existing = set(folder.parent.iterdir())
    with pytest.raises(AssertionError, match="turn 2"):
        replay(copy)
    (failed,) = set(folder.parent.iterdir()) - existing
    failure = json.loads((failed / "failure.json").read_bytes())
    assert failure["index"] == 2 and failure["action"] == "walk_forward"
    assert len((failed / "actions.jsonl").read_text().splitlines()) == 2
    assert (failed / "failure.png").is_file()
    assert str(copy) in failure["launch"]
    _interactive(copy, tmp_path)
    assert (copy / "exploration.bin").read_bytes() == original


def _interactive(folder: Path, tmp_path: Path) -> None:
    state = json.loads((folder / "checkpoint.json").read_bytes())["state"]
    with _player(folder, tmp_path / "interactive") as (_, controls, _):
        observed = json.loads(
            (controls.reports.directory / "initial.json").read_bytes()
        )
        assert observed.pop("elapsed_ms") > 0
        assert observed == state
