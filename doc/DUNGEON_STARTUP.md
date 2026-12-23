# Dungeon startup through the first playable frame

The Linux startup tests at `b46d9285120823633d814e3090090b6ad0f20699` used empty disposable saves, a private X display and seed 12345. Each run had the same debug placement settings: depth -7, (10, 7), east. Only `--go-to` applied them.

| Arguments | After the splash | First dungeon input |
|---|---|---|
| None | Main menu; no characters created | No expedition |
| `--quickstart` | Castle; twelve characters saved | No expedition |
| `--start-engine` | Six active heroes at depth -1, (0, 0), north | Dismiss the stairs dialog, then `M` opens the map. |
| `--start-engine --go-to` | Six active heroes at depth -7, (10, 7), east | `M` opens the map immediately. |

## Where startup writes state

1. `Application::_build_startup_plan` selects the route. `--start-engine` selects a fresh game. `_start_new_game` clears the save store. `_add_quickstart_party` creates twelve heroes, selects six and saves. Use an isolated installation for all automated launches.
2. `Application::_run_maze` calls `Game::enter_maze`. This loads level one. `State::restart_expedition` resets position, facing, light and encounter placement. Earlier placement would be lost.
3. `Engine::start` initializes the controller and selects the first party member for inspection. The party must already exist here.
4. `Engine::_start_expedition` marks the initial square explored. With `--go-to`, `_go_to_location` loads the chosen map, sets position, depth and facing, marks the destination explored and seeds rooms. Without the override, the engine processes the starting tile, including its stairs dialog.
5. The fade can consume input after the first visible frame. `EXPEDITION_READY` records the live state after the fade and before the event loop. Opening the automap verifies keyboard control.

Run `nix run .#build` followed by `nix develop -c uv run --frozen pytest -m live automation/gameplay/test_startup_routes.py`. These four routes exercise the built-in roster. Prepared expeditions have separate tests.
