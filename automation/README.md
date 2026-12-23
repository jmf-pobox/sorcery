# Start Anywhere

[Alpha 3 feature inventory: playable checks and gaps](gameplay/ALPHA3.md)

**[Tutorial: write and diagnose a gameplay test](TUTORIAL.md)** · [Scenario library](../scenarios/) · [Directory guide](#where-to-work)

Start with [an injured party](../scenarios/injured-party.json). It changes three heroes in the [base roster](../scenarios/parties/experienced-six.json). [The player test](gameplay/test_player_actions.py) walks into a wall, finds an open path and checks Gareth’s pack in the running game.

Run commands from the repository root. `nix run .#scenario -- injured-party` lets you play this situation yourself. On Linux, run `nix run .#build` followed by `nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_player_actions.py` to automate it.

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
