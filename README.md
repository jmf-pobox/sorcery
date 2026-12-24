# Sorcery

**Start Anywhere** · [Play a scenario](#start-a-scenario) · [Browse scenarios](scenarios/) · [Read a gameplay test](automation/gameplay/test_player_actions.py) · [Find the framework and DSL](automation/README.md)

Sorcery is an open-source remake/remaster of the classic CRPG **Wizardry: Proving Grounds of the Mad Overlord** by Dave Moore. Sorcery source code is released under the [`GNU GPLv2`](doc/LICENSE.md).

The project is under active development and is built using **C++26, Dear ImGui, SDL2 and OpenGL**. Sorcery is or will be available on **Debian/Ubuntu Linux** and **64-bit Windows**; it also has experimental **MacOS** support.

**Alpha #3 is available now from the Releases section for Win64**. Versions for Debian/Ubuntu Linux, and hopefully MacOS are coming soon, but in the meantime, **Linux is supported fully by using Wine** (or by compiling from Source as Linux is the native development platform).

Please note that all graphics/artwork/music has been created by humans (and credited appropriately), and no part of this project is [`vibe-coded`](doc/AI.md) (this project has been on-going since early 2023!).

## Screenshots

<table>
  <tr>
    <td><img src="promo/screen1.png" width="150"></td>
    <td><img src="promo/screen2.png" width="150"></td>
    <td><img src="promo/screen3.png" width="150"></td>
    <td><img src="promo/screen4.png" width="150"></td>
    <td><img src="promo/screen5.png" width="150"></td>
  </tr>
    <tr>
    <td><img src="promo/screen26.png" width="150"></td>
    <td><img src="promo/screen27.png" width="150"></td>
    <td><img src="promo/screen28.png" width="150"></td>
    <td><img src="promo/screen29.png" width="150"></td>
    <td><img src="promo/screen30.png" width="150"></td>
  </tr>
  <tr>
    <td><img src="promo/screen6.png" width="150"></td>
    <td><img src="promo/screen7.png" width="150"></td>
    <td><img src="promo/screen8.png" width="150"></td>
    <td><img src="promo/screen9.png" width="150"></td>
    <td><img src="promo/screen10.png" width="150"></td>
  </tr>
  <tr>
    <td><img src="promo/screen11.png" width="150"></td>
    <td><img src="promo/screen12.png" width="150"></td>
    <td><img src="promo/screen13.png" width="150"></td>
    <td><img src="promo/screen14.png" width="150"></td>
    <td><img src="promo/screen15.png" width="150"></td>
  </tr>
  <tr>
    <td><img src="promo/screen16.png" width="150"></td>
    <td><img src="promo/screen17.png" width="150"></td>
    <td><img src="promo/screen18.png" width="150"></td>
    <td><img src="promo/screen19.png" width="150"></td>
    <td><img src="promo/screen20.png" width="150"></td>
  </tr>
  <tr>
    <td><img src="promo/screen21.png" width="150"></td>
    <td><img src="promo/screen22.png" width="150"></td>
    <td><img src="promo/screen23.png" width="150"></td>
    <td><img src="promo/screen24.png" width="150"></td>
    <td><img src="promo/screen25.png" width="150"></td>
  </tr>
  <tr>
    <td><img src="promo/screen31.png" width="150"></td>
    <td><img src="promo/screen32.png" width="150"></td>
    <td><img src="promo/screen33.png" width="150"></td>
    <td></td>
    <td></td>
  </tr>
</table>

Brief gameplay videos (from an older version) are also available on [YouTube](https://www.youtube.com/channel/UCEkmGGFyxu5vH6xAHej3Dag).

## Current Status

### Alpha #3 — Released 22nd December 2026

Alpha #3 changes include:

- Basic Combat Framework (combat itself will be implemented in next release)
- Seeded Encounters
- Chests/Traps and Treasure Distribution
- Saved Game Version Checking
- Proper Gamepad Support
- Added Debug/Profile Console
- Console Profile/Debug Window
- Added --help and --version cli shortcuts
- Lots of bug fixes and correcting errors and omissions (thanks to J Freeman!)
- Improved Town Navigation
- Many bug fixes and improvements from J Freeman and others! (Thank you!)

Check the full changelog in [`doc/CHANGES.md`](doc/CHANGES.md)

### Alpha #2 — Released 20th October 2026

Alpha #2 changes include:

- Reduced required graphics memory to approximately **400 MB**.
- Corrected fullscreen rendering.
- Added a **music volume control**.
- Added **context-sensitive help** using **F1**.
- Expanded the **Cheat Menu** available through **F2**.
- Implemented out-of-combat spellcasting for:
  - **Divine spells**
    - DIOS, DIAL, DIALMA, LATUMOFIS, MADI
    - MILWA, LOMILWA, LATUMAPIC
    - MAPORFIC, KANDI
    - DI, KADORTO
  - **Arcane spells**
    - DUMAPIC, MALOR
- The buff bar now displays the status of **MILWA/LOMILWA, LATUMAPIC and MAPORFIC**.
- Darkness squares now extinguish any active light spell.

Thanks to Greg Evans for the following enhancements:
  
- Enhanced Menu Navigation.
- Additional Save/Restore State Bug Fixes.
- Compliation Support for MacOS added.
- cTest Support.

### Alpha #1 — Released 19 September 2026

Alpha #1 is the first public release of Sorcery and contains the majority of the core game framework and non-combat systems.

Implemented functionality includes:

- **Core game systems**
  - New Game, Save and Load
  - Quicksave and Quickload
  - Keyboard, mouse and gamepad controls
  - Linux/Windows support
- **Characters and party management**
  - Character creation
  - Character editing, deleting and legating
  - Party and expedition management
  - Levelling up and changing class
  - Healing and resurrection
- **Town and services**
  - Town and Castle menus
  - Gilgamesh's Tavern
  - Adventurer's Inn
  - Temple
  - Boltac's Equipment Shop
- **Dungeon exploration**
  - Maze generation and navigation
  - Dungeon features and events
  - Automapping
  - Traps and chests
  - Party wipe handling
  - Victory and end-game handling
- **Items and presentation**
  - Inventory and item manipulation
  - Special item powers and handling
  - Compendium
  - Music

### Future Alphas onwards — Planned

The broader development cycle is focused on implementing **Magic and Combat**, together with **Creatures, Combat and NPCs**. I will release this functionality as soon as feasible. Content for future Alphas include:

- Combat
- Encounter tables (included in Alpha 3)
- Fixed combats
- Treasure tables (included in Alpha 3)
- Sound effects
- Strict (Legacy) Mode

## Development Roadmap

With most of the original Wizardry I game framework now implemented, the main remaining areas of work are **spellcasting, combat, creatures and NPCs**. Obviously the roadmap will continue to evolve as the Alpha releases progress.

## Wishlist

Longer-term ideas include:

- Achievements and quests
- Optimisation of Graphics Memory Requirements to sub 256 Mb memory
- Radial-menu control mode
- Additional quality-of-life features
- Content from later Wizardry games — II, III, V, and possibly IV
- Procedurally generated infinite content
- Monster Pits for practising against encounters without risk or reward
- Migration from SDL2 to SDL3
- Optional textured/rendered OpenGL 3D dungeon view
- Wizardry VI implemented using the classic wireframe engine

## Related Projects

If you are interested in the original Wizardry games and related preservation/reimplementation work, see:

- [Snarfu's Wizardry work](https://github.com/snafaru), including bug fixes and recompilation work for the original Apple II Wizardry.
- [Sshoecraft's Wizardry recreation](https://github.com/sshoecraft/wizardry), a terminal-based recreation of the original Apple II trilogy.

## System Requirements

Sorcery requires:

- **OpenGL 3.3**
- **2 GB system memory**
- Approximately **400 MB graphics memory** for Alpha #2
- A 64-bit Windows or Debian/Ubuntu Linux environment

## Compilation

Sorcery uses a **single source tree** for Linux, Windows and macOS.

The primary development platform is Ubuntu/Debian Linux. Windows builds are supported using **MSYS2 UCRT64**, GCC, CMake and Ninja. Other Windows toolchains are not currently tested or officially supported, although contributions documenting additional working configurations are welcome. For further information on experimental macOS support - see [native macOS development build](doc/MACOS.md) (using Apple Clang and a C++23 enum fallback)

The project targets **C++26** and uses C++ reflection, so **GCC 16.1 or later is required**. The current development toolchain uses **GCC 16.2**. Platform-specific differences are handled by CMake and the source code; no separate source trees are required. See [`doc/COMPILE.md`](doc/COMPILE.md) for full build instructions on Windows and Linux.

## Testing this fork

Run these commands from the Git checkout with Git LFS artwork installed. Nix supplies Python 3.13 or newer, uv and native tools. The first run installs the packages pinned in `uv.lock`.

- `nix run .#automation` checks the lockfile, Ruff formatting and lint, public docstrings, strict mypy and pytest. Both line coverage and the combined line and branch score must reach 90%.
- `nix run .#properties` uses Hypothesis to generate inventory and party edits, pool and divide gold, and repeat saves and reloads. Each example drives the native test executable with disposable saves. To repeat a run after building, use `nix develop -c uv run --frozen pytest -m properties --hypothesis-seed=817294`. Keep the smallest failing example as a regression test.
- `nix run .#architecture` runs the five OO Ratchet regression checks and writes their reports plus `goal.json` under `build/automation/`. Both CI workflows run this check, directly or through `quality`.
- `nix run .#goal` lists every gap against the six zero-gap targets. The goal report enforces layer boundaries and advises on the other targets. The five regression checks remain independent. Both commands compare against the merge base with `origin/integration/alpha-4` by default. Fetch full history and pass `-- <base-ref>` to select another comparison.
- `nix run .#test` builds and runs all 19 native CTest groups. Use `unit`, `component`, `integration`, `menu`, `saves`, `chests` or `rewards` for a subset. Keep game rules and native tests in C++.
- `nix run .#verify` adds library checks, clang-tidy and an isolated smoke test. On macOS the smoke test stops at the main menu. `nix run .#quality` checks changed C++ lines and Python architecture.
- On Linux, `nix run .#visual` plays through town, restart, the maze, chests and reference screens on private Xvfb. It checks 13 regions against `automation/gameplay/visual/`. Inspect differences under `build/nix/visual/` before changing any reference.
- `nix run .#verify-all` runs Python checks, verification, native coverage with gameplay, image comparisons, sanitizers and stress. Native minimums are 65% lines, 53% branches and 74% functions. Reports go in `build/nix/coverage/reports/`.
- `nix run .#changed-coverage -- origin/integration/alpha-4` runs the Python and native coverage suites on a clean Linux checkout. It compares the committed changes with the merge base. Read `build/automation/changed.md` for missed lines and `changed.json` for counts and commit IDs. Only executable lines reported by GCC or coverage.py count. A diff without measured lines has no percentage.

### Start a scenario

`nix run .#scenario -- injured-party` starts six heroes on B7. Gareth has 3 HP, Mira is poisoned and Clara is dead. Press F6 in the maze to save. Run `nix run .#scenario -- injured-party resume` with the same build and scenario to continue. Each resolved scenario has its own checkpoint, separate from `level-seven` and ordinary saves.

Use `last-calfo` for a priest with one fewer level-two spell point, `werdna-approach` for a Ring of Healing at the B9 chute, or `return-to-town` for three active spell effects near the B1 stairs. `nix run .#scenario -- last-calfo resolve` prints only the changed values and the path to a complete JSON snapshot without opening a window. Pass that path in place of a name to replay it even if the original changes.

JSON variations use `extends` relative to the file that declares it. See `scenarios/` for examples. You can also create a standalone snapshot with Python in the Nix development shell:

```python
from pathlib import Path
from sorcery_test.dsl import Effects, Placement, load_scenario

party = load_scenario(Path("scenarios/parties/experienced-six.json"))
trial = party.derive(
    "wounded-party",
    characters={"Gareth": {"hp": 3}, "Clara": {"divine": {2: 0}}},
    placement=Placement(depth=-9, x=8, y=1, facing="NORTH"),
    effects=Effects(light_turns=17, maporfic=True),
)
print(trial.changes)
Path("build/trial.json").write_text(trial.resolve())
```

Use `inventory` to replace a pack or `add_items` to append items. Spell levels run from 1 to 7. `HELD` and `OK` require positive HP, `DEAD` requires zero HP, and at least one hero must be active. The game validates class, equipment, spell limits and map terrain at launch.

### Write a gameplay test

On Linux, run `nix run .#build`, then `nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_player_actions.py`. The tests launch a disposable copy on private Xvfb. Run `nix run .#scenario -- injured-party` to play the same starting situation yourself.

```python
from sorcery_test.dsl import start

with start("injured-party") as game:
    game.expect_position(10, 7)
    game.turn_right()
    game.expect_facing("SOUTH")
    game.walk_forward()
    game.expect_moved(False)  # A wall blocks this step.
    game.turn_left()
    game.walk_forward()
    game.expect_position(11, 7)
    game.inspect_member(1)
    game.expect_member("Gareth", hp=3)
    game.expect_inventory("PLATE_MAIL", "LONG_SWORD_PLUS_1", "LARGE_SHIELD", "POTION_OF_DIOS")
    game.close_inspection()
```

`start` also accepts a scenario object or a JSON path. Actions send ordinary keys and party-panel clicks. Assertions read the game's reports after each action. For raw navigation, use `game.press_key("m")` and `game.expect_screen("AUTOMAP")`. The first failure records the action, field, expected and observed values, revision, seed and interactive launch command in `game.evidence / "failure.json"`. The same directory retains the resolved scenario, log, inputs and available screenshots.

### Generate and shrink playable scenarios

On Linux, build with `nix run .#build`, then run:

```sh
nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_generated_starts.py
```

The tests generate six heroes with varying HP, gold and held status. They start on known walkable squares on B1, B7 or B9 and turn in both directions. To repeat a case from the repository root, pass the same seed to the generator and the game:

```python
from sorcery_test.dsl import start
from sorcery_test.generators import Case

case = Case.generate(32)
with start(case.scenario(), seed=case.seed) as game:
    game.expect_position(case.square.x, case.square.y)
```

The inspection demonstration deliberately expects Gareth's original 58 HP. With seed 2468 he has 36. `minimize(case, check)` resets the starting position and removes groups of changes, then individual changes. It stops when no further deletion reproduces the same failed expectation. The six required heroes remain. Invalid inputs and launch errors stop the test.

Find `shrink.json` under `build/nix/actions/`. It lists the runs that reproduced the mismatch and the remaining changes. The same directory contains `resolved.json`, a screenshot and `failure.json`. Run the `launch` command in `failure.json` to play the reduced example.

### Replay a journey from a checkpoint

On Linux, run `nix run .#build`, then `nix develop -c uv run --frozen python`:

```python
from sorcery_test.adapters.journey import record, replay, play

route = ("turn_around", "walk_forward", "turn_left", "walk_forward")
folder = record("injured-party", route, approach=("walk_forward",))
print(folder)
print(replay(folder, route))
play(folder)  # Interactive: take control at the saved turn.
```

The approach walks to (11, 7) on B7. The driver presses F6 there and records the next four turns. Use `turn_left`, `turn_right`, `turn_around`, `walk_forward` and `walk_backward` on a route that stays in exploration. The approach and route must each end at a turn where F6 is available.

`replay(folder)` uses the stored route. Pass a tuple as the second argument to require an exact action sequence before launch. A fresh process must match the captured state before the first move. Each turn compares movement and encounter rolls. A final F6 compares the resulting game state.

If a recorded move starts combat, the driver stops before the next input. `result.json` identifies the triggering action, encounter rolls, `COMBAT` screen and any unplayed actions. `combat.png` shows the encounter. Replay restores the original exploration checkpoint and checks the same transition in a new process. It never presses F6 in combat.

### Save your progress during an interactive replay

Press **F6** on a settled maze turn. Wait for **Checkpoint Saved!** before exiting. The launcher prints the resume command when it starts. Replace `FOLDER` below with the recording directory:

```sh
# Continue from your last F6 save
nix develop -c uv run --frozen python -m sorcery_test.adapters.journey FOLDER resume

# Play the original recorded turn again
nix develop -c uv run --frozen python -m sorcery_test.adapters.journey FOLDER
```

In Python, use `play(folder, resume=True)` or `play(folder)` respectively. Both commands save to the same personal slot, `FOLDER/progress/exploration.bin`. Each successful F6 replaces that slot. Starting again without saving leaves it untouched. Automated replay uses a disposable copy and never updates your slot.

Keep the entire recording directory, including `progress`, and the matching executable. Cleaning `build/` can delete recordings and rebuilding can invalidate them. Only open trusted local recordings. Their checksums detect accidental edits.

After a mismatch, open the evidence directory printed with the exception. `failure.json` gives the first difference and the command to play from the checkpoint. `actions.jsonl` lists the inputs sent before the driver stopped.

### Before submitting changes upstream

Develop from `origin/integration/alpha-4`. Open the fork PR against `branch-integration-alpha-4`, the Git branch matching Sonar’s long-lived Alpha 4 history. Both branches must point to the same commit before review. After merging, fast-forward `integration/alpha-4` to the reviewed merge commit and verify its Sonar scan before reviewing the next change. Keep `master` on Alpha 2. For Alpha 3 maintenance use the corresponding `integration/alpha-3` and `branch-integration-alpha-3` pair.

The Linux job publishes changed-line coverage in its summary and uploads both coverage reports. GitHub Actions authenticates to the US SonarQube Cloud project with a short-lived identity. Keep secretless analysis enabled and automatic analysis disabled on this project.

From the reviewed branch, run `bash nix/preflight.sh FORK_PR_NUMBER` with GitHub CLI, jq and curl installed. The check requires a passing Linux run, coverage step and Sonar quality gate for the current commit. Review the linked findings before preparing the upstream PR. A changed commit needs a new check. This command does not publish anything or change the upstream repository.

### Running and replaying tests

See the [Start Anywhere directory guide](automation/README.md). Run `nix develop -c uv run --frozen pytest -m live` after a build to exercise the real game. The original low-level input sequence is in [gameplay.replay](automation/gameplay/gameplay.replay).

Set `SORCERY_TEST_SEED` to a decimal unsigned 32-bit integer (default `12345`), `SORCERY_STRESS_RUNS` to a positive count (default `10`), or `CMAKE_BUILD_PARALLEL_LEVEL` to limit build jobs. Each interactive run copies configuration and starts with empty saves. Only `play` opens your normal game.

On failure, inspect `failure.json`, `smoke.log`, the recording and any `failure.png` in the indicated build directory. Run `nix run .#replay -- path/to/file.replay` to check a full recording or retry a failed prefix. Without a path, replay uses `build/nix/last-failure.replay`. Only checked-in scenario code sends input.

## License

Sorcery source code is released under the **GNU GPLv2**. See [`doc/LICENSE.md`](doc/LICENSE.md) for full details. Graphics and music are used under their respective licenses, as listed below.

## Contact and Help

Comments, criticism, PRs, and contributions are most welcome.

You can usually find me as **Typhon** on the **C++ Help** and **DungeonCrawlers.org** Discord servers, or contact me by email at:

`davemoore22 AT protonmail.com`

## Credits

### Programming Thanks

Thanks to:

- Greg Evans for code-tidy-up PRs and macOS support!
- J Freeman for the control flow and many bug fix PRs!

### Graphics Thanks

Creative Commons graphics are used from:

- [Toriotto](https://www.pixiv.net/en/users/5887541)
- [game-icons.net](https://game-icons.net/)
- [Xelu](https://thoseawesomeguys.com/prompts/)

### Music Thanks

Music is used under the Soundimage International Public License and is by:

- [Eric Matyas](https://www.soundimage.org)
