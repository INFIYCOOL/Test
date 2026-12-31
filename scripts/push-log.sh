#!/usr/bin/env bash
# Put build logs on their own branch (last part of each only). usage: push-log.sh <branch> <file>...
set -euo pipefail
branch=$1
shift
dir=$(mktemp -d)
for f in "$@"; do
  [ -f "$f" ] && tail -c 300000 "$f" > "$dir/$(basename "$f")"
done
cd "$dir"
git init -q
git checkout -qb "$branch"
echo "run $GITHUB_RUN_NUMBER, commit $GITHUB_SHA, status $JOB_STATUS" > status.txt
git add -A
git -c user.name=ci -c user.email=ci@users.noreply.github.com commit -qm "log: run $GITHUB_RUN_NUMBER"
git push -qf "https://x-access-token:$GH_TOKEN@github.com/$GITHUB_REPOSITORY" "$branch"
