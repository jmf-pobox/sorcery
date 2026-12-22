#!/usr/bin/env bash
# Measure the committed tree. Never mix results from separate worktrees or builds.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if (( $# > 1 )); then echo 'Usage: nix run .#changed-coverage -- [base-ref]' >&2; exit 2; fi
head=$(git rev-parse HEAD)
base=$(git rev-parse --verify --end-of-options "${1:-origin/integration/alpha-3}^{commit}")
check_tree() {
  if [[ $(git rev-parse HEAD) != "$head" || -n $(git status --porcelain --untracked-files=normal) ]]; then
    echo 'Changed-line coverage requires a clean checkout of the same commit throughout.' >&2
    exit 1
  fi
}
check_tree
out=build/nix/coverage
rm -f build/automation/changed.{json,md} "$out/reports/sonar.xml"
sorcery-dev automation
uv run --frozen --no-build --no-sync coverage lcov -o build/automation/coverage.info
sorcery-dev coverage
SORCERY_TEST_BUILD="$out" uv run --frozen --no-build --no-sync pytest -q -m live \
  automation/tests/test_restored_maze.py automation/tests/test_live_variations.py \
  automation/tests/test_player_actions.py \
  automation/tests/test_camp_healing.py \
  automation/tests/test_journey.py \
  automation/tests/test_castle_return.py \
  automation/tests/test_turn_effects.py \
  --junitxml=build/automation/restored-maze.xml
# Sonar's generic importer expects XML; retain the original LCOV for diff-cover.
gcovr -j 4 --root . --filter '^(src|inc)/' --exclude-throw-branches \
  --exclude-unreachable-branches --merge-mode-functions merge-use-line-min \
  --lcov "$out/reports/coverage.info" --sonarqube "$out/reports/sonar.xml" "$out"
[[ -s "$out/compile_commands.json" ]]
grep -q '<lineToCover ' "$out/reports/sonar.xml"
check_tree
uv run --frozen --no-build --no-sync bash nix/diff-coverage.sh "$base"
