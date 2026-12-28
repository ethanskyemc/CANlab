#!/bin/bash
# CANlab release helper 1.0 | Commit the reviewed index and publish versioned downloads.
set -euo pipefail
[[ $# -ge 3 && $1 =~ ^(cayenne-)?v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Usage: tools/release.sh TAG NOTES_FILE ARCHIVE..."; exit 2; }
tag=$1
notes=$2
shift 2
for file in "$notes" "$@"; do test -s "$file"; done
test "$(git branch --show-current)" = main
test "$(git remote get-url origin)" = https://github.com/ethanskyemc/CANlab.git
git diff --quiet || { echo "Review unstaged changes first"; exit 1; }
if git diff --cached --quiet; then echo "Stage release changes first"; exit 1; fi
git diff --cached --check
if git rev-parse --verify --quiet "refs/tags/$tag"; then echo "Tag exists"; exit 1; fi
git fetch origin main --tags
git merge-base --is-ancestor origin/main HEAD
if git rev-parse --verify --quiet "refs/tags/$tag"; then exit 1; fi
"${PY:-python3}" -m unittest
"${PY:-python3}" test_hunt.py
git commit -m "Release $tag" -m "$(cat "$notes")"
git tag -a "$tag" -F "$notes"
git push --atomic origin main "refs/tags/$tag"
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$(git rev-parse HEAD)"
python3 tools/publish.py "$tag" "$notes" "$@"
