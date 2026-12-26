# Start Anywhere

**Start Sorcery one move before a bug.** Play the move yourself, then turn it into a regression test that catches the bug if it returns. Both use the real game with a temporary party, separate from your campaign.

[Ubuntu setup](#build-on-ubuntu) · [First gameplay test](TUTORIAL.md) · [Scenarios](../scenarios/) · [Combat](#start-one-input-before-combat) · [Coverage and limits](#what-this-checks) · [Directory guide](#where-to-work)

## Why test through the game?

A unit test can check that selling a sword removes it from a hero’s pack and pays the right amount of gold. Our [town test](gameplay/test_town.py) went a step further. After Gareth sold his last item, the test reloaded the game and opened his character sheet. The sale was correct. Sorcery’s debug build crashed trying to draw the empty pack.

In a deep game, the hardest part of reproducing a bug is often getting back to the turn that exposed it. You need the right party, on the right square, with the same equipment, injuries and spell points. A different random roll can change what happens next.

Start Anywhere lets you describe those conditions once and use them for both manual play and automated tests. A scenario sets up the party and location. A seed makes the random rolls repeatable. To isolate the crash, we [started Gareth with an empty pack](gameplay/test_player_actions.py#L44-L54) and opened his character sheet. We kept that short test alongside the full town visit so we can check both the defect and the path a player took to reach it.

The Python tests use a small **domain-specific language (DSL)** built from player actions and expected outcomes. In the example below, a developer can read `game.walk_forward()` and `game.expect_member("Gareth", hp=12)` and judge whether the rule is right. A coding agent can vary one condition, rerun the test and report the first unexpected result. The framework handles the keystrokes, clicks and waits for each screen.

## One step, two healing rings

Gareth starts on dungeon level seven with 10 hit points (HP). He carries two unequipped Rings of Healing, each worth one HP. On a healing turn, the game used to count only one ring. Gareth reached **11 HP**. After the [inventory correction](https://github.com/jmf-pobox/sorcery/pull/96), he reaches **12 HP**.

A [scenario](../scenarios/ring-stacking.json) describes where the party starts and what each hero carries. A **seed** sets the starting point for the game’s random rolls. With `seed=1`, the first step is a healing turn. Here’s the check for Gareth. The [full test](gameplay/test_turn_effects.py) inspects all six heroes.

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

Use 64-bit Ubuntu on an Intel or AMD computer. You’ll need internet access for the first build and a desktop with OpenGL to play.

Install [Git](https://git-scm.com/install/linux) and [Nix](https://nixos.org/download/). Nix provides the compiler, Python and test tools in the versions this project uses. Follow the [Nix setup instructions for flakes](https://wiki.nixos.org/wiki/Flakes) to enable `nix-command` and `flakes`.

### Download the game and artwork

The scenario launcher is part of this fork’s `integration/alpha-4` branch. These commands download it into a new folder called `sorcery-start`:

```sh
git clone --branch integration/alpha-4 https://github.com/jmf-pobox/sorcery.git sorcery-start
cd sorcery-start
```

Sorcery stores its large image files separately using [Git Large File Storage (Git LFS)](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage). A fresh clone can contain small text files in place of the artwork. Run these commands inside `sorcery-start` to enable LFS for this copy and download the images:

```sh
nix develop -c git lfs install --local
nix develop -c git lfs pull
```

You’ll see [`nix develop -c`](https://nix.dev/manual/nix/stable/command-ref/new-cli/nix3-develop.html) throughout this guide. It runs the command that follows with the project’s tools.

<details>
<summary>How can I tell whether the artwork downloaded?</summary>

```sh
nix develop -c git lfs ls-files
```

Look at the symbol just before each image name. For example:

```text
2f2a6a68a1 * gfx/backgrounds.tga
```

The `*` means the background image is ready. If you see `-` instead, the game still needs the image. Repeat the two LFS commands above, then check the list again.

- If the connection timed out, reconnect and rerun `nix develop -c git lfs pull`.
- If GitHub says the repository has exceeded its LFS quota, tell the repository owner. Retrying won’t help until downloads are available again.

Wait until every image has a `*` before building.

`nix develop -c git lfs fsck` checks the downloaded data for corruption. It can pass even when the game folder still contains placeholders.

</details>

### Build the game

Run this and the remaining commands from `sorcery-start`. If you have an earlier recording to keep, save a copy of its matching `build/nix/dist` folder before rebuilding.

```sh
nix run .#build
```

### Play it yourself

```sh
SORCERY_TEST_SEED=1 nix run .#scenario -- ring-stacking
```

Press **Up once**, then click Gareth in the first party slot. His HP should read **12**. Press Escape and inspect Pip in the third slot. His two healing rings and one Ring of Death leave him at **9 HP**. Exit with Ctrl-C in the terminal. Run the command again to start over.

### Run the automated test

[uv](https://docs.astral.sh/uv/) runs [pytest](https://docs.pytest.org/en/stable/), the Python test runner. The `-m live` option selects tests that launch Sorcery. They use Xvfb, a virtual display that keeps test keystrokes and mouse clicks off your desktop.

```sh
nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_turn_effects.py::test_carried_rings_stack
```

Expect `1 passed`. The six expected HP values in party order are **12, 4, 9, 8, 6, 7**. If a check fails, the error names the action, the expected and actual values, and a folder under `build/nix/actions/` containing the screenshot and starting state.

## What this checks

This example verifies carried items on one eligible turn. Sorcery shares that turn’s roll across the party. The [Alpha 4 inventory](gameplay/ALPHA4.md) lists representative checks and gaps. The combat tests replay a peaceful departure and an escape. Combat rounds still use placeholders. Gamepad input and a complete victory playthrough need separate verification.

The scenario is a JSON text file you can edit to change the starting conditions. To save a **checkpoint**, press F6 in the maze when the party is ready for its next move. A checkpoint captures that exact turn and requires the same game executable. After rebuilding, use the scenario file to make a fresh recording. Ordinary campaign saves stay outside the test session.

## Try another situation

Start with [an injured party](../scenarios/injured-party.json). It changes three heroes in the [base roster](../scenarios/parties/experienced-six.json). [The player test](gameplay/test_player_actions.py) walks into a wall, finds an open path and checks Gareth’s pack in the running game.

Run `nix run .#scenario -- injured-party` to play it yourself. After building, run `nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_player_actions.py` to automate it. The [tutorial](TUTORIAL.md) shows how to change one hero and diagnose a deliberate failure.

## Start one input before combat

For a friendly group, run `SORCERY_TEST_SEED=2 nix run .#scenario -- room-b8`. Press Up, then L when the game offers to leave in peace. The room clears. With seed 12345, press Up and choose R to run. The room stays occupied. Escape always succeeds in this build.

On Linux, `nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_journey.py::test_combat_choice` repeats both choices from the preceding turn and checks the party and room afterward.

After building, run:

```sh
nix develop -c uv run --frozen pytest -q -s -m live automation/gameplay/test_journey.py::test_named_encounter
```

Copy the launch command printed for either encounter. It opens the recorded turn for you using the same executable. Each run creates a new folder. Keep that folder and the matching build. F6 progress stays separate from the original turn.

| Scenario | Seed | Restored turn | Press |
|---|---:|---|---|
| [Room](../scenarios/room-b8.json) | 12345 | B8 (8, 2), north, turn 0 | Up |
| [Wandering](../scenarios/wandering-b1.json) | 32 | B1 (0, 1), south, turn 3 | Left |

The wandering approach turns right, left and around before saving. Launching the JSON alone skips that preparation. The test records the trigger, replays it in another process and checks the interactive command on private Xvfb. It compares the restored party and position before sending the key.

Check `checkpoint.json` for the game version and starting state, `result.json` for the action and rolls, and `combat.png` for the panel. `game.log` reports the room and each group’s monster type and HP. The wandering case uses a turn in place and a roll of 7. The game doesn’t report the wandering group’s composition or which side was surprised.

## Where to work

| If you want to… | Start here |
|---|---|
| Define a playable starting state | [JSON scenarios](../scenarios/) and [base parties](../scenarios/parties/) |
| Write a test of Sorcery | [Gameplay tests](gameplay/) and [visual references](gameplay/visual/) |
| Add a player action or expectation | [Python commands for gameplay tests](src/sorcery_test/dsl/actions.py) |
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
