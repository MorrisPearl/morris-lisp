#!/bin/bash
# A copy of the whole morris_lisp git repository (every branch and tag, with all their history) in Cloudflare R2, a backup besides GitHub.
#
# It makes a git bundle (one file that `git clone` can read as if it were a repository), checks it, and puts it in the bucket three times:
#
#   latest.bundle              always the newest copy
#   daily/YYYY-MM-DD.bundle    one for each day; R2 deletes these after KEEP_DAYS days (a lifecycle rule setup.sh adds)
#   monthly/YYYY-MM.bundle     replaced each day of the month, so it ends up the month's last copy; these are kept
#
# Only what is committed is in it: not uncommitted changes, and not files git doesn't track (data/, the notebooks it ignores).
# The Mac's job (git_backup.plist, which setup.sh installs) runs it each day; you can also run it by hand. README.md says how to restore.

set -euo pipefail

REPOSITORY="/Users/morris/morris_lisp"
BUCKET="morris-lisp-backup"
export PATH="/opt/homebrew/bin:/usr/bin:/bin"       # (where node and npx are; a job started by launchd has a short PATH)
export WRANGLER_SEND_METRICS=false

day=$(date +%Y-%m-%d)
month=$(date +%Y-%m)
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
bundle="$folder/morris_lisp.bundle"
cd "$folder"                                        # (wrangler keeps a cache where it runs, and launchd starts a job in /)

git -C "$REPOSITORY" bundle create "$bundle" --all 2>/dev/null
if ! checked=$(git -C "$REPOSITORY" bundle verify "$bundle" 2>&1); then
    echo "$(date '+%Y-%m-%d %H:%M:%S') the bundle is not right, so nothing was saved: $checked"
    exit 1
fi

put() {
    npx --yes wrangler r2 object put "$BUCKET/$1" --file "$bundle" --content-type application/octet-stream --remote >/dev/null
}
put latest.bundle
put "daily/$day.bundle"
put "monthly/$month.bundle"

echo "$(date '+%Y-%m-%d %H:%M:%S') saved $(git -C "$REPOSITORY" rev-list --all --count) commits, $(du -h "$bundle" | cut -f1 | tr -d ' '), main at $(git -C "$REPOSITORY" rev-parse --short main), to $BUCKET"
