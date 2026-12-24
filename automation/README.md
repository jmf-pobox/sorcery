# Start Anywhere

**Start Sorcery one move before a bug.** Play the move yourself, then run the same situation as a regression test. Both routes use the real game and a disposable party.

[Ubuntu setup](#build-on-ubuntu) · [First gameplay test](TUTORIAL.md) · [Scenarios](../scenarios/) · [Combat](#start-one-input-before-combat) · [Coverage and limits](#what-this-checks) · [Directory guide](#where-to-work)

## One step, two healing rings

Gareth starts on dungeon level seven with 10 HP. He carries two unequipped Rings of Healing, each worth one HP. On a healing turn, the game used to count only one ring. Gareth reached **11 HP**. After the [inventory correction](https://github.com/jmf-pobox/sorcery/pull/96), he reaches **12 HP**.

Here’s the check for Gareth. The [full regression](gameplay/test_turn_effects.py) inspects all six heroes after the same step. The [scenario](../scenarios/ring-stacking.json) puts the rings in their packs. The seed makes the first step a healing turn.

```python
from sorcery_test.dsl import start

with start("ring-stacking", seed=1) as game:
    game.walk_forward()
    game.expect_position(11, 7)
    game.inspect_member(1)
    game.expect_member("Gareth", hp=12)
    game.close_inspection()
```

## Build on Ubuntu

Use a Linux x86-64 checkout of this fork’s `integration/alpha-4` branch. The stock game lacks the scenario launcher. Install Git and Nix with `nix-command` and `flakes` enabled. The Nix environment supplies Git LFS, GCC, Python, uv and Xvfb. Allow network access for the first build. For interactive play, use a graphical session with OpenGL.

```sh
git clone --branch integration/alpha-4 https://github.com/jmf-pobox/sorcery.git sorcery-start
cd sorcery-start
nice -n 10 nix develop -c git lfs install --local
nice -n 10 nix develop -c git lfs pull
nice -n 10 nix develop -c git lfs fsck
nice -n 10 nix develop -c git lfs ls-files
nice -n 10 nix run .#build
```

Check the artwork before building. Each `.tga` entry should show `*`. A `-` means the checkout still contains a pointer. If you see one, rerun the local LFS installation and pull commands. The integrity check alone can pass with pointers in the working tree.

Run the remaining commands from that checkout’s root. If you already have a recording you want to keep, preserve its matching `build/nix/dist` before rebuilding.

### Play it yourself

```sh
SORCERY_TEST_SEED=1 nice -n 10 nix run .#scenario -- ring-stacking
```

Press **Up once**, then click Gareth in the first party slot. His HP should read **12**. Press Escape and inspect Pip in the third slot. His two healing rings and one Ring of Death leave him at **9 HP**. Exit with Ctrl-C in the terminal. Run the command again to start over.

### Run it privately

```sh
nice -n 10 nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_turn_effects.py::test_carried_rings_stack
```

Expect `1 passed`. The test sends input to its own virtual display. The six expected HP values in party order are **12, 4, 9, 8, 6, 7**. A failed expectation identifies the action, expected and observed values, and a folder under `build/nix/actions/` with the screenshot and resolved starting state.

## What this checks

This example verifies carried items on one eligible turn. Sorcery shares that turn’s roll across the party. The [Alpha 3 inventory](gameplay/ALPHA3.md) lists representative checks and gaps at the starting point for Alpha 4. Combat entry is reproducible; the initial Alpha 4 build still has placeholder rounds. Controller input and a complete victory playthrough need separate verification.

JSON describes a fresh start. F6 saves a settled exploration turn for the matching game executable. Rebuilds can invalidate binary checkpoints. Keep recordings with their matching build; use the JSON to create a new recording after a change. Ordinary campaign saves stay outside the test session.

## Try another situation

Start with [an injured party](../scenarios/injured-party.json). It changes three heroes in the [base roster](../scenarios/parties/experienced-six.json). [The player test](gameplay/test_player_actions.py) walks into a wall, finds an open path and checks Gareth’s pack in the running game.

Run `nice -n 10 nix run .#scenario -- injured-party` to play it yourself. After building, run `nice -n 10 nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_player_actions.py` to automate it. The [tutorial](TUTORIAL.md) shows how to change one hero and diagnose a deliberate failure.

## Start one input before combat

After building, run:

```sh
nice -n 10 nix develop -c uv run --frozen pytest -q -s -m live automation/gameplay/test_journey.py::test_named_encounter
```

Copy the launch command printed for either encounter. It opens the recorded turn for you using the same executable. Each run creates a new folder. Keep that folder and the matching build. F6 progress stays separate from the original turn.

| Scenario | Seed | Restored turn | Press |
|---|---:|---|---|
| [Room](../scenarios/room-b8.json) | 12345 | B8 (8, 2), north, turn 0 | Up |
| [Wandering](../scenarios/wandering-b1.json) | 32 | B1 (0, 1), south, turn 3 | Left |

The wandering approach turns right, left and around before saving. Launching the JSON alone skips that preparation. The test records the trigger, replays it in another process and checks the interactive command on private Xvfb. It compares the restored party and position before sending the key.

Check `checkpoint.json` for the revision and starting state, `result.json` for the action and rolls, and `combat.png` for the panel. `game.log` reports the room and each group’s monster type and HP. The wandering case uses a turn in place and a roll of 7. Alpha 3 reports neither wandering groups nor surprise through these probes.

## Where to work

| If you want to… | Start here |
|---|---|
| Define a playable starting state | [JSON scenarios](../scenarios/) and [base parties](../scenarios/parties/) |
| Write a test of Sorcery | [Gameplay tests](gameplay/) and [visual references](gameplay/visual/) |
| Add a player action or expectation | [Python DSL](src/sorcery_test/dsl/actions.py) |
| Change how JSON inheritance works | [Scenario loader](src/sorcery_test/dsl/scenarios.py) and [typed state](src/sorcery_test/domain/variation.py) |
| Generate or reduce a failing example | [Sorcery generators](src/sorcery_test/generators/) and [a live example](gameplay/test_generated_starts.py) |
| Record, replay or resume a saved turn | [Journey commands](src/sorcery_test/adapters/journey.py) and [recording validation](src/sorcery_test/adapters/recording.py) |
| Change how Sorcery receives input and reports state | [Controls](src/sorcery_test/adapters/controls.py) and [observations](src/sorcery_test/adapters/observations.py) |
| Work on game-independent test tools | [Internal gamekit package](src/sorcery_test/gamekit/) and [its tests](tests/gamekit/) |
| Test the Python runner and its adapters | [Framework tests](tests/) |
| Change native state construction, F6 or observations | [C++ development support](../src/development/) and [headers](../inc/development/) |
| Verify a game rule directly in C++ | [Native tests](../tests/) |

## Python package boundary

Install and run one distribution, `sorcery-test`. Use `from sorcery_test.dsl import start, load_scenario` for gameplay. The [public imports](src/sorcery_test/dsl/__init__.py) also expose `Game`, `Scenario`, `Placement` and `Effects`.

`sorcery_test.gamekit` is an internal package. Its display, process, command, comparison and reduction modules use only the standard library and each other. [An import test](tests/gamekit/test_boundaries.py) enforces that rule. The process reader expects lines beginning with `FRAME`. The display helper needs Xvfb on the host.

Sorcery supplies the roster rules, map coordinates, stable report fields, failure identity and the set of candidate scenario changes. Its adapters select the executable, prepare disposable saves, set SDL options and send game input. Native development support owns the binary checkpoint format.

The [application layer](src/sorcery_test/application/) coordinates commands, waits and the original scripted journey. The [domain layer](src/sorcery_test/domain/) defines validation and data models. [Adapters](src/sorcery_test/adapters/) connect these operations to the game and build tools. [Nix](../flake.nix), [Python configuration](../pyproject.toml) and [CI](../.github/workflows/) live at the repository root.

## Verification

| Command | Scope |
|---|---|
| `nix run .#automation` | Python checks and tests without a graphical game |
| `nix run .#test` | Native CTest groups |
| `nix run .#properties` | Generated cases against the native test executable |
| `nix develop -c uv run --frozen pytest -m live automation/gameplay` | Private graphical sessions after a build |
| `nix run .#visual` | Full scripted gameplay and image comparisons |
| `nix run .#architecture` | Import, design and code-quality checks |

Keep local evidence under `build/nix/`. Named scenario checkpoints live in `scenarios/` beneath that build directory. Recordings and their interactive F6 saves live in `journeys/`. Keep the matching executable when preserving a checkpoint.
