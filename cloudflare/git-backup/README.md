# A backup of the git repository in Cloudflare R2

GitHub has the repository, and so does the Mac. This keeps a third copy in Cloudflare's file storage, R2, in the bucket
`morris-lisp-backup`: every branch and tag with all their history, as a **git bundle**, one file that `git clone` reads as if it were a
repository (about 7 MB). A Worker on Cloudflare, `git-backup`, makes it each day at 10:00 UTC, so it doesn't need the Mac to be on.

| In the bucket | What |
|---|---|
| `latest.bundle` | The newest copy |
| `daily/YYYY-MM-DD.bundle` | A copy for each day; R2 deletes them after 90 days |
| `monthly/YYYY-MM.bundle` | The month's last copy; kept until deleted |
| `last-run.json` | How the last run went: when, the size, the branches and tags, the commit `main` was at; or, if it failed, why, and when the last good copy was made (`last_good`) |

The Worker copies what is **on GitHub**: commits not yet pushed aren't in it, and neither are files git doesn't track (`data/`,
credentials, the notebooks it ignores).

## How it works

A Worker can't run git, so `src/backup.js` asks GitHub the way `git clone` does: it gets the list of branches and tags, asks for a pack of
everything they reach, checks the pack's checksum, and puts the list and the pack together as a bundle. If GitHub doesn't answer, it tries
again (three times, two minutes apart); if it still can't, `last-run.json` says why, and the run shows as failed in the Cloudflare dashboard
(Workers, `git-backup`, Logs). The repository is public, so it needs no GitHub key.

- `src/backup.js` makes and saves the bundle; `src/index.js` runs it on the schedule in `wrangler.toml`.
- `npm test` tests it against a repository it makes, served as GitHub would, and clones the bundle with git.
- `npx wrangler deploy` puts it on Cloudflare.

The bucket was made, and given the rule that deletes daily copies after 90 days, with:

```bash
npx wrangler r2 bucket create morris-lisp-backup
npx wrangler r2 bucket lifecycle add morris-lisp-backup delete-old-daily-copies daily/ --expire-days 90
```

## Restoring

```bash
npx wrangler r2 object get morris-lisp-backup/latest.bundle --file morris_lisp.bundle --remote
git clone morris_lisp.bundle morris_lisp
cd morris_lisp && git remote set-url origin https://github.com/MorrisPearl/morris-lisp.git
```

An older copy is the same with `daily/2026-12-16.bundle` or `monthly/2026-12.bundle` in place of `latest.bundle`. The Cloudflare
dashboard (R2, the bucket) lists them and can download one too. To see how the last run went:

```bash
npx wrangler r2 object get morris-lisp-backup/last-run.json --pipe --remote
```
