# A backup of the git repository in Cloudflare R2

GitHub has the repository, and so does the Mac. This keeps a third copy in Cloudflare's file storage, R2, in the bucket
`morris-lisp-backup`: every branch and tag with all their history, as a **git bundle**, one file that `git clone` reads as if it were a
repository (about 6 MB).

| In the bucket | What |
|---|---|
| `latest.bundle` | The newest copy |
| `daily/YYYY-MM-DD.bundle` | A copy for each day it ran; R2 deletes them after 90 days |
| `monthly/YYYY-MM.bundle` | The month's last copy; kept until deleted |

Only what is committed is in it: not changes you haven't committed, and not files git doesn't track (`data/`, credentials, the notebooks it
ignores).

## The files

- `backup.sh` makes the bundle, checks it (`git bundle verify`), and puts it in the bucket. Run it by hand any time: `bash backup.sh`.
- `git_backup.plist` is the Mac's job that runs `backup.sh` when you log in and each day at 9:30 (or when the Mac wakes, if it was
  asleep then). Its log, a line each time, is `~/Library/Logs/git_backup.log`.
- `setup.sh` sets it all up, once: it makes the bucket, adds the rule that deletes daily copies after 90 days, and installs the job.
  R2 has to be turned on in the Cloudflare dashboard first (R2 Object Storage, in the menu on the left). Uploads use wrangler, signed in
  as for the updater (`npx wrangler login`).

## Restoring

```bash
npx wrangler r2 object get morris-lisp-backup/latest.bundle --file morris_lisp.bundle --remote
git clone morris_lisp.bundle morris_lisp
cd morris_lisp && git remote set-url origin https://github.com/MorrisPearl/morris-lisp.git
```

An older copy is the same with `daily/2026-12-15.bundle` or `monthly/2026-12.bundle` in place of `latest.bundle`. The Cloudflare
dashboard (R2, the bucket) lists them and can download one too.

## Stopping it

```bash
launchctl bootout gui/$(id -u)/local.morris-lisp.git-backup
rm ~/Library/LaunchAgents/local.morris-lisp.git-backup.plist
```

The copies stay in the bucket until you delete them (or the bucket) in the dashboard.
