# Dungeon starting squares

Run `nix run .#level-seven` from the repository root to play on level seven with the six heroes in `scenarios/parties/experienced-six.json`. Press `M` for the map and `Escape` to return. The game runs in a temporary directory. Quitting discards ordinary saves made during play. Launch again to start fresh.

Press **F6** while exploring with no menu, message or transition in progress. “Checkpoint Saved!” confirms the save. Run `nix run .#level-seven -- resume` to continue in a new disposable game. “Checkpoint Restored!” appears when you return to the maze. Both notices disappear after two seconds or on your next move. You can press F6 again while the notice is visible.

F6 replaces the single local checkpoint at `build/nix/level-seven/exploration.bin`. Resuming leaves it available for another replay. If saving fails, check the terminal for details. F9 and F10 still operate on the disposable game's ordinary quicksave.

Use only checkpoints you made locally with the same executable and seed (default `12345`). Rebuilding can invalidate them. The file contains a native binary archive. The checksum detects accidental corruption; it cannot establish who wrote a file. Never load someone else's file. Combat, animations and menus are outside the supported capture points.

Version 1 accepts only `version` and `party` at the top of the roster JSON. The launcher sets `quick_start_depth`, `quick_start_x`, `quick_start_y` and `quick_start_dir` in the disposable configuration. The game validates these values against the loaded map. A placement field in the roster is an error, even if it agrees with the configuration.

For a repeatable Linux check, run `nix develop -c uv run --frozen pytest -m live automation/gameplay/test_level_seven.py`. It uses private displays and writes screenshots and logs to `build/nix/level-seven/`. Each `HANDOFF` line records the state after the opening fade. `elapsed_ms` starts at game entry and excludes compilation.

Each `comparison-*` directory contains the input roster, both observed states, frame logs, screenshots and `deliberate-mismatch.json`. The test compares both launches before changing one expected hit point in memory. Only elapsed time is excluded from the repeat comparison. To see the intentional failure, run `SORCERY_DEMO_MISMATCH=1 nix develop -c uv run --frozen pytest -m live -q automation/gameplay/test_level_seven.py::test_level_seven`. This changes no player or scenario files.

The native `room_encounters` test checks both routes against the loaded map. Use zero-based `(x, y)` coordinates from the bottom left. East increases `x`; north increases `y`. The 20-by-20 maze wraps at the edges. Player-facing level 7 is engine depth `-7`. Facing values are north `0`, east `1`, south `2`, west `3`.

| Level | Depth | Start | Facing | Forward | Wall check from the start |
|---|---:|---|---|---|---|
| 7 | -7 | (10, 7) | East | (11, 7) | Turn right to face south; forward must leave the party at (10, 7). |
| 1 | -1 | (2, 1) | East | (3, 1) | Turn left to face north; forward must leave the party at (2, 1). |
| 7 | -7 | (5, 1) | North | (5, 2) | Turn right to face east; forward must leave the party at (5, 1). |
| 1 | -1 | (1, 1) | North | (1, 2) | Turn left to face west; forward must leave the party at (1, 1). |

Each route has an open return edge and no room, scripted event, terrain hazard or forced movement at either endpoint. Random encounters are separate from map geometry. Run `nix run .#integration` to check the maps. Use a disposable game session for actual input; the engine's quickstart path creates a fresh game.

After `nix run .#build`, run `nix develop -c uv run --frozen pytest -m live automation/gameplay/test_movement.py` on Linux. Each floor starts in all four directions. The test checks the compass, crosses the open edge forward and backward, turns around, returns, then walks into the wall. The blocked step consumes a turn and leaves the coordinates unchanged.

Look in `build/nix/movement/` locally or `build/nix/coverage/movement/` in the Linux CI artifacts for each run's `game.log` and compass images. CI includes the test summary in `build/automation/movement.xml`. `HANDOFF` records the start. Each `MOVEMENT` line records the accepted action, turn, depth, coordinates, facing and whether the step succeeded. It observes the state after immediate tile and encounter processing. The test uses plain squares and a fixed seed to exercise uninterrupted movement. The image filename starts with the matching turn number. These reports require a development build with `SORCERY_TEST_SESSION=1` and `SORCERY_HANDOFF=1`.
