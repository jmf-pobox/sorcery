# Start Anywhere: your first gameplay test

You’ll start on dungeon level seven, check that a wall stops the party, then change one hero’s health and inspect the result. The same scenario works for a person playing Sorcery and an agent running a test.

## 1. Run a real test

Follow the [Ubuntu setup guide](README.md#build-on-ubuntu) to install Nix and download the game and artwork. Run these commands from the repository root. If you already built the game, skip the first command. If you have a checkpoint you want to keep, preserve its matching build before rebuilding.

```sh
nix run .#build
nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_player_actions.py::test_step_and_wall
```

Expect `1 passed`. Pytest launches Sorcery on a private virtual display (Xvfb), sends real keyboard and mouse input, then removes the temporary game directory. `-m live` selects tests that need the game. Without it, the default suite skips them.

**For people:** To try the same route, run `nix run .#scenario -- injured-party`. Press Right, Up, Left, Up. The first step hits a wall. The second reaches (11, 7). Click Gareth in the party panel. He has 3 HP.

**For agents:** Use `start()` or the live pytest commands. Keep automated input on private Xvfb. Never send keys to the player’s display or run `nix run .#play` for a test.

## 2. Read the test

[injured-party.json](../scenarios/injured-party.json) inherits [six heroes](../scenarios/parties/experienced-six.json) and changes three of them. JSON describes the starting state. The Python DSL (domain-specific language) describes player actions and the observations you expect. Here’s the wall check from [the full test](gameplay/test_player_actions.py):

```python
from sorcery_test.dsl import start

with start("injured-party", seed=12345) as game:
    game.expect_position(10, 7)
    game.expect_facing("EAST")
    game.turn_right()
    game.expect_facing("SOUTH")
    game.walk_forward()
    game.expect_moved(False)
    game.expect_position(10, 7)
```

Check both the movement result and the actual position. A game could report a blocked step and still move the party.

## 3. Write a variation

Save this example as `automation/gameplay/test_wounded_leader.py`. The `live` marker keeps it out of the default suite. The platform check keeps it off systems without Linux Xvfb support.

```python
import sys

import pytest

from sorcery_test.dsl import load_scenario, start


@pytest.mark.live
@pytest.mark.skipif(sys.platform != "linux", reason="Requires private Xvfb")
def test_wounded_leader() -> None:
    base = load_scenario("injured-party")
    trial = base.derive("one-hp", characters={"Gareth": {"hp": 1}})
    with start(trial, seed=12345) as game:
        game.inspect_member(1)
        game.expect_member("Gareth", hp=1)
        game.close_inspection()
```

```sh
nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_wounded_leader.py
```

Expect `1 passed`. `derive()` leaves the source party untouched. Party slots start at 1.

## 4. Diagnose a failure

In your example, change **only** the expectation to `game.expect_member("Gareth", hp=3)` and rerun the same command. Look for `hp expected 3, observed 1`. The exception gives the evidence directory under `build/nix/actions/`.

| File | What to check |
|---|---|
| `failure.json` | First mismatch, action, seed, revision and interactive launch command |
| `resolved.json` | Complete starting situation, including Gareth’s actual starting HP |
| `actions.jsonl` | Inputs sent before the failure |
| `failure.png` and `game.log` | What was on screen and what the game reported |

The `launch` command reopens the starting situation. To reproduce this failure by hand, inspect Gareth. Restore `hp=1` in the expectation and confirm the test passes. If you were just practicing, remove your example file.

**When reporting a defect**, include the command, revision, seed, first unexpected action, expected and observed values, and evidence path. A rejected scenario is an input error. A valid launch with a wrong result needs investigation.

## Where to go next

- **Test a game rule:** see [gameplay examples](gameplay/) and [playable scenarios](../scenarios/).
- **Test the framework:** put tests in [automation/tests](tests/) and run `nix run .#automation`.
- **Reduce or replay a failure:** [generate a smaller example](../README.md#generate-and-shrink-playable-scenarios) or [record from an F6 checkpoint](../README.md#replay-a-journey-from-a-checkpoint).
- **Find the implementation:** use the [directory guide](README.md#where-to-work).
