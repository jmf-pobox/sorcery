#!/usr/bin/env bash
# A PR must target the branch name that Sonar uses for its release history.
set -euo pipefail
case "$TARGET" in
  integration/alpha-3|branch-integration-alpha-3) alpha=3 ;;
  integration/alpha-4|branch-integration-alpha-4) alpha=4 ;;
  *) exit 0 ;;
esac
analysis=branch-integration-alpha-$alpha
revision=$(git rev-parse HEAD)
case "$GITHUB_EVENT_NAME" in
  pull_request)
    if [[ $TARGET != "$analysis" ]]; then
      echo "Use $analysis as the Alpha $alpha PR target so Sonar compares the right history." >&2
      exit 1
    fi
    if [[ $revision != "$PR_HEAD" ]]; then
      echo 'Checked-out commit differs from the pull request head.' >&2
      exit 1
    fi
    for ref in "integration/alpha-$alpha" "$analysis"; do
      if [[ $(git rev-parse "refs/remotes/origin/$ref") != "$BASE" ]]; then
        echo "Alpha $alpha review and integration branches must both point to $BASE." >&2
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
    printf '%s ' "-Dsonar.branch.name=$analysis" "-Dsonar.projectVersion=0.$alpha.0"
    ;;
  *) exit 1 ;;
esac
printf '%s\n' "-Dsonar.scm.revision=$revision"
