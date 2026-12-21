#!/usr/bin/env bash
# Verify branch isolation, idempotency, exact status-only diff and stale release rejection.
set -euo pipefail
SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/site/publish_railway_release.sh"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
git init -q --bare "$T/origin"
git init -q -b main "$T/work"
cd "$T/work"
git config user.name test
git config user.email test@example.invalid
mkdir -p data/v2
printf 'data/v2/status.json\n' > .gitignore
printf '{"data_version":"aaaaaaaaaaaaaaaa"}\n' > data/v2/meta.json
git add . && git commit -qm first
git remote add origin "$T/origin"
git push -q origin main
export RELEASE_SOURCE_SHA="$(git rev-parse HEAD)"
printf '{"checked":"first"}\n' > data/v2/status.json
bash "$SCRIPT"
first="$(git ls-remote origin refs/heads/railway-release | cut -f1)"
git reset -q HEAD -- data/v2/status.json
bash "$SCRIPT"
test "$first" = "$(git ls-remote origin refs/heads/railway-release | cut -f1)"
git reset -q HEAD -- data/v2/status.json
printf '{"checked":"second"}\n' > data/v2/status.json
bash "$SCRIPT"
second="$(git ls-remote origin refs/heads/railway-release | cut -f1)"
test "$first" != "$second"
git fetch -q origin refs/heads/railway-release
test "$(git diff --name-only "$first" "$second")" = "data/v2/status.json"
git reset -q HEAD -- data/v2/status.json
git checkout -qb other
printf "new code\n" > code.txt
git add code.txt && git commit -qm second
git push -q origin HEAD:main
git checkout -q "$RELEASE_SOURCE_SHA"
printf '{"checked":"third"}\n' > data/v2/status.json
if bash "$SCRIPT"; then echo "stale source incorrectly released"; exit 1; fi
test "$second" = "$(git ls-remote origin refs/heads/railway-release | cut -f1)"
echo "RELEASE_TEST_OK"
