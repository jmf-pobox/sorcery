#!/usr/bin/env bash
# A PR must target the same branch name that Sonar uses for Alpha 3 history.
set -euo pipefail
analysis=branch-integration-alpha-3
[[ $TARGET == integration/alpha-3 || $TARGET == "$analysis" ]] || exit 0
revision=$(git rev-parse HEAD)
case "$GITHUB_EVENT_NAME" in
  pull_request)
    if [[ $TARGET != "$analysis" ]]; then
      echo "Use $analysis as the Alpha 3 PR target so Sonar compares the right history." >&2
      exit 1
    fi
    for ref in integration/alpha-3 "$analysis"; do
      if [[ $(git rev-parse "refs/remotes/origin/$ref") != "$BASE" ]]; then
        echo "Alpha 3 review and integration branches must both point to $BASE." >&2
        exit 1
      fi
    done
    [[ $PR_NUMBER =~ ^[0-9]+$ ]]
    git check-ref-format "refs/heads/$GITHUB_HEAD_REF"
    git merge-base --is-ancestor "$BASE" HEAD
    printf '%s ' "-Dsonar.pullrequest.key=$PR_NUMBER" \
      "-Dsonar.pullrequest.branch=$GITHUB_HEAD_REF" "-Dsonar.pullrequest.base=$analysis"
    ;;
  push|workflow_dispatch)
    # Previous-version comparisons need a release version, not a build number.
    printf '%s ' "-Dsonar.branch.name=$analysis" '-Dsonar.projectVersion=0.3.0'
    ;;
  *) exit 1 ;;
esac
printf '%s\n' "-Dsonar.scm.revision=$revision"
