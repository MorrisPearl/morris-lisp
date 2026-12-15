#!/bin/bash
# Sets up the backup of the git repository in Cloudflare R2 (backup.sh): makes the bucket, tells R2 to delete the daily copies after
# KEEP_DAYS days, and installs the Mac's job that runs backup.sh each day. R2 must be turned on in the Cloudflare dashboard first.
# Running it again changes nothing that is already set up (it reinstalls the job).

set -euo pipefail

BUCKET="morris-lisp-backup"
KEEP_DAYS=90                                         # how long a daily copy is kept (a monthly one is kept until deleted)
RULE="delete-old-daily-copies"
JOB="local.morris-lisp.git-backup"
HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="/opt/homebrew/bin:/usr/bin:/bin"
export WRANGLER_SEND_METRICS=false

if npx --yes wrangler r2 bucket info "$BUCKET" >/dev/null 2>&1; then
    echo "The bucket $BUCKET is there."
else
    npx --yes wrangler r2 bucket create "$BUCKET"
fi

if npx --yes wrangler r2 bucket lifecycle list "$BUCKET" 2>/dev/null | grep -q "$RULE"; then
    echo "The rule $RULE is there."
else
    npx --yes wrangler r2 bucket lifecycle add "$BUCKET" "$RULE" daily/ --expire-days "$KEEP_DAYS" --force
fi

chmod +x "$HERE/backup.sh"
launchctl bootout "gui/$(id -u)/$JOB" 2>/dev/null || true
cp "$HERE/git_backup.plist" "$HOME/Library/LaunchAgents/$JOB.plist"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/$JOB.plist"
echo "The job $JOB is installed: it runs backup.sh each day at 9:30, and when you log in. Its log is ~/Library/Logs/git_backup.log."
