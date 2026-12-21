#!/usr/bin/env bash
# Run inside the frozen uv environment after both test suites have reported.
set -euo pipefail
out=build/automation
native=build/nix/coverage/reports/coverage.info
rm -f "$out/changed.json" "$out/changed.md"
[[ -s "$native" ]]
[[ -s "$out/coverage.info" ]]
ref=$(git rev-parse --verify --end-of-options "${1:-origin/integration/alpha-3}^{commit}")
head=$(git rev-parse HEAD)
base=$(git merge-base "$ref" "$head")
diff-cover "$native" "$out/coverage.info" --compare-branch "$base" \
  --ignore-staged --ignore-unstaged --total-percent-float \
  --format "markdown:$out/changed.md,json:$out/diff-cover.json"
# diff-cover uses 100% when the denominator is zero. Keep this distinct from a hit.
jq --arg base "$base" --arg head "$head" '
  . + {base: $base, head: $head} |
  if .total_num_lines == 0 then .total_percent_covered = null else . end
' "$out/diff-cover.json" > "$out/changed.json"
rm "$out/diff-cover.json"
printf '\nMeasured commit %s against merge base %s.\n' "$head" "$base" >> "$out/changed.md"
