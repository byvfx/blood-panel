#!/usr/bin/env bash
# Builds the docs site and replaces the gh-pages branch on GitHub with it. The branch always has one commit.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -z "$(git status --porcelain)" ] || { echo "Commit your changes first." >&2; exit 1; }
remote=$(git remote get-url origin)
from=$(git rev-parse --short HEAD)
"${PYTHON:-python}" tools/site/build_site.py
site=$(mktemp -d)
trap 'rm -rf "$site"' EXIT
cp -r _site/. "$site"
cd "$site"
git init -q -b gh-pages
git add -A
git commit -q -m "Docs site built from $from"
git push -f "$remote" gh-pages
