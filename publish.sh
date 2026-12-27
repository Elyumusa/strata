#!/bin/sh
# Run from the extracted release with GitHub CLI authenticated.
set -eu
cd "$(dirname "$0")"
gh auth status --hostname github.com
test "$(gh api user --jq .login)" = Elyumusa || { echo "Expected GitHub account Elyumusa"; exit 1; }
if [ ! -d .git ]; then
  git init -b main
  git add --pathspec-from-file=release-files.txt
  git commit -m "Release Strata 0.2"
fi
git diff --quiet HEAD || { echo "Review local changes first"; exit 1; }
gh repo create Elyumusa/strata --public --source=. --remote=origin --push --homepage https://strata-copperbelt.edgytoffee17.chatgpt.site --description "Copperbelt assay validation and geospatial review"
gh repo view Elyumusa/strata --json url,visibility
