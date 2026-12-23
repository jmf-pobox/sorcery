# Sorcery Alpha 3: what can we reproduce?

[Upstream source](https://github.com/davemoore22/sorcery/tree/2b2b92c20f57c1a3083c23d6444e819a82998a43) · [Release notes](https://github.com/davemoore22/sorcery/releases/tag/Alpha.3) · [First live test](../TUTORIAL.md)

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
| Combat | Generated party, seed 32 | Turn left after three turns | Combat screen and queued movement withheld | [test_combat_stops_exploration](test_journey.py) | Encounter choices |
| Rounds | Combat action menu | Select commands | Placeholder round message | Placeholder | Damage and combat resolution |
| Chests | Native chest fixtures | Apply trap and spell rules | Effects on party resources | Native: chests | Complete player path through award |
| Victory | Final encounter | Complete campaign | End state and surviving party | Manual | Full campaign unverified |
| Compendium | Main menu | Open Atlas, Bestiary, Museum and Spellbook | Screen trace and Atlas capture | [test_gameplay](test_live.py) | Verify individual entries |
| Diagnostics | Console | Pause and resume profiler | Compare panel images | [test_gameplay](test_live.py) | Intermittent click and redraw failures |

## Run a check

Use Linux from the repository root. Build once with `nice -n 10 nix run .#build`. For a linked live check, use the file and function from its evidence cell:

```sh
nice -n 10 nix develop -c uv run --frozen pytest -q -m live automation/gameplay/test_player_actions.py::test_step_and_wall
nice -n 10 nix run .#properties
nice -n 10 nix run .#chests
```

The pack model runs under `properties`. Live tests use private Xvfb. For human play use `nice -n 10 nix run .#scenario -- injured-party`. The [raw replay](gameplay.replay) covers the console and Compendium.

### Reproduce the ring calculation

Run `SORCERY_TEST_SEED=1 nice -n 10 nix run .#scenario -- ring-stacking`. Press Up once, then inspect Gareth and Pip. Gareth carries two healing rings (+1 each). Pip carries the same two rings and a Ring of Death (−3). All three effects count even when the rings are unequipped. The fork follows [Wizardry.Code correction WC010](https://github.com/snafaru/Wizardry.Code/blob/10184e9c10c14d603c677faad48f8a1ab8077085/Wiz1B.DSK/UTILITIE2.TEXT.txt#L131-L148) for item stacking. Sorcery retains its own timing for regeneration and poison.

The [mixed inventory test](test_turn_effects.py) also checks the Amulet of Werdna (+5), Garb of Lords (+1) and Ring of Healing (+1). Together they restore 7 HP on a regeneration tick, up to the hero’s maximum.

## Review a new upstream revision

After fetching the upstream branch, check the candidate against the reviewed revision. The ordinary offline check needs no remote.

```sh
SORCERY_INVENTORY_REVISION=$(git rev-parse upstream/Alpha_3) nice -n 10 nix develop -c uv run --frozen pytest -q automation/tests/test_inventory.py
```

On a mismatch, compare source and release notes, run affected cases on the integrated build and update each changed row. Update the source link and `REVIEWED` in [the inventory check](../tests/test_inventory.py) together. Keep prior releases identifiable in Git.

For example, the combat entry test starts from a known seed, triggers one turn and verifies that no queued exploration input reaches combat. When escape odds arrive, add seeded success and failure cases. Check the next screen and party state independently, replay each from the previous turn, then link the new tests. Guaranteed escape in Alpha 3 cannot establish those odds.
