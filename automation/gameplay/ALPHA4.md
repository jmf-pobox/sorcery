# Sorcery Alpha 4: what can we reproduce?

[Upstream source](https://github.com/davemoore22/sorcery/tree/baa6dee3d9a63caf72d40161d8613e994f705760) · [Alpha 3 inventory](https://github.com/jmf-pobox/sorcery/blob/70c531d332e586e53b75fc5a7b16a3232bf612ca/automation/gameplay/ALPHA3.md) · [First live test](../TUTORIAL.md)

The [tested fork build](https://github.com/jmf-pobox/sorcery/commit/d9cbef4bbd1fe5a0aad3ad5abe58dbb11f454e6a) includes the upstream changes to monster artwork, elapsed light, healing dice and hit point limits. The native save restoration test checks the three rule changes. On the private display we checked the Bubbly Slime and Orc entries in the Bestiary and the friendly encounter on B8. The other illustrations still need individual review.

Each row describes one representative check in this fork. A linked test identifies a way to collect evidence. A passing inventory check verifies the references only. Native checks exercise rules without driving the player interface. Manual and future rows describe what still needs verification.

| Area | Start | Input | Observation | Evidence | Remaining gap |
|---|---|---|---|---|---|
| Startup | Prepared party | Launch `--start-engine` | Floor, position and facing in readiness report | [test_dungeon_start](test_startup_routes.py) | Intermittent readiness timing |
| CLI | Shell | `--help`, `--version` | Usage and release string | Manual | Verify installed builds |
| Keyboard | [Injured party](../../scenarios/injured-party.json) | Turn right and walk | Blocked step and unchanged square | [test_step_and_wall](test_player_actions.py) | Other input bindings |
| Mouse | [Injured party](../../scenarios/injured-party.json) | Click party slots | Member identity and inventory | [test_inspect_all_six](test_player_actions.py) | Other resolutions |
| Gamepad | Main menu | Navigate and cancel | Selected menu entry | Manual | Physical controller required |
| Saves | [Injured party](../../scenarios/injured-party.json) | F6 during interactive play | Persistent progress separate from original | [test_interactive_progress](test_journey.py) | Cross-build migration |
| Restart | [Injured party](../../scenarios/injured-party.json) | Replay four moves in a fresh process | Same rolls, movement and final state | [test_checkpoint_journey](test_journey.py) | Long campaigns |
| Party | B7 expedition | Start twice | Compare initial state | [test_level_seven](test_level_seven.py) | Other party sizes and progression |
| Town | [Temple return](../../scenarios/temple-return.json) | Return to castle | Patient leaves active party | [test_temple_patients_leave_party](test_castle_return.py) | Named service visits |
| Items | Disposable inventory | Generate pack operations | Independent inventory model | [test_pack](test_properties.py) | Equipment and transfers in live play |
| Regeneration | [Six ring combinations](../../scenarios/ring-stacking.json) | Seed 1, step forward | From 10 HP each, inspect for 12, 4, 9, 8, 6 and 7 HP in party order | [test_carried_rings_stack](test_turn_effects.py) | The fork uses one shared roll per turn |
| Spells | Incapacitated caster | Attempt field spell | Remaining spell points | [test_field_spell](test_turn_effects.py) | General target selection |
| Maze | B8 approach | Restore and step forward | Occupied room and matching monster groups | [test_restored_maze](test_restored_maze.py) | Additional fixed events |
| Combat | [Room](../../scenarios/room-b8.json) or [wandering](../../scenarios/wandering-b1.json) | Up on B8 or Left after three turns on B1 | Same room groups or last encounter roll after replay | [test_named_encounter](test_journey.py) | Surprise and wandering groups |
| Combat exits | [B8 doorway](../../scenarios/room-b8.json) | Up, then L with seed 2 or R with seed 12345 | Party unchanged at (8, 3) on turn 1. Only leaving in peace clears the room. Both cases repeat in fresh processes. | [test_combat_choice](test_journey.py) | Escape odds and other combat commands |
| Combat transition | Generated party, seed 32 | Queue a left turn and a forward step after three approach turns | Roll 7 opens combat. The step stays unsent, including on replay. | [test_combat_stops_exploration](test_journey.py) | Queued actions after other screen changes |
| Rounds | Combat action menu | Select commands | Placeholder round message | Placeholder | Damage and combat resolution |
| Chests | Native chest fixtures | Apply trap and spell rules | Effects on party resources | Native: chests | Complete player path through award |
| Victory | Final encounter | Complete campaign | End state and surviving party | Manual | Full campaign unverified |
| Compendium | Main menu | Open Atlas, Bestiary, Museum and Spellbook | Screen trace and Atlas capture | [test_gameplay](test_live.py) | Verify individual entries |
| Diagnostics | Console | Pause and resume profiler | Compare two stable crops per state | [test_gameplay](test_live.py) | Other layouts and resolutions |

## Run a check

On Linux, run `nix run .#build` once from the repository root. For a linked live check, use the file and function from its evidence cell:

```sh
nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_player_actions.py::test_step_and_wall
nix run .#properties
nix run .#chests
```

The pack model runs under `properties`. Live tests use Xvfb, a private virtual display. For human play use `nix run .#scenario -- injured-party`. The [raw replay](gameplay.replay) covers the console and Compendium.

### Reproduce the ring calculation

Run `SORCERY_TEST_SEED=1 nix run .#scenario -- ring-stacking`. Press Up once, then inspect Gareth and Pip. Gareth carries two healing rings (+1 each). Pip carries the same two rings and a Ring of Death (−3). All three effects count even when the rings are unequipped. The fork follows [Wizardry.Code correction WC010](https://github.com/snafaru/Wizardry.Code/blob/10184e9c10c14d603c677faad48f8a1ab8077085/Wiz1B.DSK/UTILITIE2.TEXT.txt#L131-L148) for item stacking. Sorcery retains its own timing for regeneration and poison.

The [mixed inventory test](test_turn_effects.py) also checks the Amulet of Werdna (+5), Garb of Lords (+1) and Ring of Healing (+1). Together they restore 7 HP on a regeneration tick, up to the hero’s maximum.

## Review a new upstream revision

From a checkout with `upstream` pointing to `https://github.com/davemoore22/sorcery.git`, fetch all branch tips. Check whether a different branch has become active. The offline test needs no network access once the refs are available.

```sh
git fetch --no-tags upstream '+refs/heads/*:refs/remotes/upstream/*'
git for-each-ref --sort=-committerdate --format='%(committerdate:iso8601-strict) %(objectname) %(refname:short)' refs/remotes/upstream
candidate=$(git rev-parse --verify 'upstream/Alpha_4^{commit}')
SORCERY_INVENTORY_REVISION="$candidate" nix develop -c uv run --frozen pytest -q automation/tests/test_inventory.py
```

On a mismatch, compare source and release notes, run affected cases on the integrated build and update each changed row. Update the source link and `REVIEWED` in [the inventory check](../tests/test_inventory.py) together. Keep prior releases identifiable in Git.

For example, the [combat entry test](test_journey.py) starts from a known seed, triggers one turn and verifies that no queued exploration input reaches combat. When escape odds arrive, add seeded success and failure cases. Check the next screen and party state independently, replay each from the previous turn, then link the new tests. Guaranteed escape in the initial Alpha 4 build cannot establish those odds.
