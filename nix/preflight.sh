#!/usr/bin/env bash
# Read-only: require the fork's CI evidence before offering a patch upstream.
set -euo pipefail
if [[ $# != 1 || ! $1 =~ ^[1-9][0-9]*$ ]]; then
  echo 'Usage: bash nix/preflight.sh FORK_PR_NUMBER' >&2
  exit 2
fi
repo=jmf-pobox/sorcery
head=$(git rev-parse HEAD)
if [[ -n $(git status --porcelain) ]]; then
  echo 'Commit or set aside local edits before verifying the tested revision.' >&2
  exit 1
fi
pr=$(gh pr view "$1" --repo "$repo" --json headRefOid,baseRefName,baseRefOid,isCrossRepository)
target=$(jq -er .baseRefName <<< "$pr")
case "$target" in
  branch-integration-alpha-3|branch-integration-alpha-4) alpha=${target##*-} ;;
  *) echo 'Expected an Alpha 3 or Alpha 4 review branch.' >&2; exit 1 ;;
esac
integration=$(gh api "repos/$repo/branches/integration%2Falpha-$alpha" --jq .commit.sha)
if [[ $(gh api "repos/$repo/branches/$target" --jq .commit.sha) != "$integration" ]]; then
  echo "Alpha $alpha review and integration branches differ." >&2
  exit 1
fi
if ! jq -e --arg head "$head" --arg target "$target" --arg integration "$integration" '
  .headRefOid == $head and .baseRefName == $target and .baseRefOid == $integration and (.isCrossRepository | not)' <<< "$pr" >/dev/null; then
  echo "Fork PR #$1 must target $target at $integration and match local HEAD ($head)." >&2
  exit 1
fi
title="PR $1 at $(jq -er .baseRefOid <<< "$pr")"
run=$(gh run list --repo "$repo" --workflow linux.yml --event pull_request \
  --commit "$head" --json databaseId,displayTitle |
  jq -r --arg title "$title" 'map(select(.displayTitle == $title))[0].databaseId // empty')
if [[ -z $run ]] || ! gh run view "$run" --repo "$repo" --json headSha,displayTitle,conclusion,jobs |
    jq -e --arg head "$head" --arg title "$title" -f "$(dirname "$0")/verify-preflight.jq" >/dev/null; then
  echo "No passing Linux run with changed-line coverage and a Sonar CI gate for $head." >&2
  exit 1
fi
curl -fsS --max-time 30 'https://sonarqube.us/api/project_pull_requests/list?project=jmf-pobox_sorcery' |
  jq -e --arg head "$head" --arg pr "$1" --arg target "$target" '
    .pullRequests[] | select(.key == $pr and .commit.sha == $head and .target == $target and .status.qualityGateStatus == "OK") |
    {commit: .commit.sha, status: .status}' || {
      echo "Sonar has no passing analysis for fork PR #$1 at $head." >&2
      exit 1
  }
echo "Review findings before submission: https://sonarqube.us/dashboard?id=jmf-pobox_sorcery&pullRequest=$1"
