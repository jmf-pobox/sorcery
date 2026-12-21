#!/usr/bin/env bash
# Only the Sonar name changes. Leave the old short-branch analysis available.
set -euo pipefail
[[ $TARGET == integration/alpha-3 ]] || exit 0
analysis=branch-integration-alpha-3
revision=$(git rev-parse HEAD)
case "$GITHUB_EVENT_NAME" in
  pull_request)
    # The scanner also resolves its comparison branch in the runner's Git checkout.
    [[ $PR_NUMBER =~ ^[0-9]+$ ]]
    git check-ref-format "refs/heads/$GITHUB_HEAD_REF"
    git merge-base --is-ancestor "$BASE" HEAD
    git update-ref "refs/remotes/origin/$analysis" "$BASE" ''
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
