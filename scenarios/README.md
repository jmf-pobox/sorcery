# Playable scenarios

Use `nix run .#scenario -- NAME` from the repository root. Append `resolve` to inspect the changes and save a standalone JSON copy, or `resume` to load the last F6 checkpoint for that scenario and build.

| Name | Starting situation |
|---|---|
| [injured-party](injured-party.json) | An injured leader, a poisoned companion and a dead priest on B7 |
| [held-priest](held-priest.json) | A paralyzed priest with an active light spell |
| [last-calfo](last-calfo.json) | A priest with fewer second-level spell points |
| [ring-drain](ring-drain.json) | Healing, drain and poison on the same step; use seed 1 |
| [return-to-town](return-to-town.json) | Three active spells near the B1 stairs |
| [temple-return](temple-return.json) | Two heroes needing treatment on return to the castle |
| [temple-patient](temple-patient.json) | A dead and an injured target for ordinary healing |
| [castle-return-lost](castle-return-lost.json) | B1 stairs with two temple patients and a permanently lost hero |
| [last-hero](last-hero.json) | A poisoned survivor beside the B10 teleporter; use seed 13 |
| [werdna-approach](werdna-approach.json) | A healing ring at the B9 chute |

For example, `SORCERY_TEST_SEED=13 nix run .#scenario -- last-hero` starts one step from the teleporter. Walk forward.

New variations can extend [the six-hero party](parties/experienced-six.json) or another variation. Resolve `extends` relative to the declaring JSON file. See [the supported fields](../README.md#start-a-scenario) and [the gameplay tests](../automation/gameplay/) for examples.
