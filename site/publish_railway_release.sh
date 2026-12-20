#!/usr/bin/env bash
# Publish an exact, previously verified source tree and its fresh status.
# Never write main or force-push. Run only after successful sync and validation.
set -euo pipefail
: "${RELEASE_SOURCE_SHA:?Missing validated source commit}"
test "$(git rev-parse HEAD)" = "$RELEASE_SOURCE_SHA"
test -f data/v2/status.json
test -z "$(git status --porcelain --untracked-files=no)"
git add -f -- data/v2/status.json
tree="$(git write-tree)"
git config user.name "epc-sync-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
parent="$RELEASE_SOURCE_SHA"
existing="$(git ls-remote origin refs/heads/railway-release)"
if [[ -n "$existing" ]]; then
    git fetch --no-tags --depth=1 origin refs/heads/railway-release
    parent="$(git rev-parse FETCH_HEAD)"
    if [[ "$(git rev-parse "$parent^{tree}")" == "$tree" ]]; then
        echo "No release changes."
        exit 0
    fi
fi
# If main moved while CI was running, let its next successful run publish.
main="$(git ls-remote origin refs/heads/main | cut -f1)"
test "$main" = "$RELEASE_SOURCE_SHA"
commit="$(printf 'Verified SEPA static release from %s\n' "$RELEASE_SOURCE_SHA" | git commit-tree "$tree" -p "$parent")"
git push origin "$commit:refs/heads/railway-release"
