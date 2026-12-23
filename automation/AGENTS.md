# Working on Start Anywhere

Read the [testing tutorial](TUTORIAL.md) for a runnable example and the [directory guide](README.md) for module boundaries. Run commands from the repository root with `nice -n 10`.

Use `sorcery_test.dsl` for scenario loading, actions and expectations. Put tests of Sorcery in `automation/gameplay/` and tests of the Python framework in `automation/tests/`. Keep shared tools in `sorcery_test.gamekit` independent of game code.

Use private Xvfb and disposable saves for all automated input. Preserve the player’s files, executable and checkpoints. Keep temporary examples and evidence out of commits. Report the first divergent action and the exact reproduction command.
