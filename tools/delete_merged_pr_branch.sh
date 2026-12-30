#!/usr/bin/env bash
set -euo pipefail

: "${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}"
: "${BRANCH:?BRANCH is required}"

if [[ -z "$BRANCH" || "$BRANCH" == "main" ]]; then
  echo "Refusing to delete an empty branch name or main." >&2
  exit 2
fi

set +e
delete_output="$(gh api --method DELETE "repos/${GITHUB_REPOSITORY}/git/refs/heads/${BRANCH}" 2>&1)"
delete_status=$?
set -e

if [[ "$delete_status" -eq 0 ]]; then
  echo "Deleted merged head branch ${BRANCH}."
elif grep -Fq "Reference does not exist" <<<"$delete_output"; then
  echo "::notice::Merged head branch ${BRANCH} was already deleted by concurrent cleanup."
else
  printf '%s\n' "$delete_output" >&2
  exit "$delete_status"
fi
