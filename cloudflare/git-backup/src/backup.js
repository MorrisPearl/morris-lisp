// A copy of the morris_lisp git repository, from GitHub, in Cloudflare R2: every branch and tag with all their history, as a git bundle (one
// file that `git clone` reads as if it were a repository).
//
// A Worker can't run git, so it asks GitHub the way `git clone` does (git's "smart HTTP" protocol, https://git-scm.com/docs/http-protocol):
//
//   1. GET  <repository>/info/refs?service=git-upload-pack   GitHub lists the branches and tags, each with the id (SHA-1) of what it points to.
//   2. POST <repository>/git-upload-pack                      "want" each of those, and "done" (we have nothing yet): GitHub answers with a
//                                                              pack, one file of every commit, tree and file they reach.
//
// A bundle is just those two things together (https://git-scm.com/docs/gitformat-bundle): a line "# v2 git bundle", a line for each branch
// and tag ("<id> <name>"), an empty line, and the pack. The pack ends with a SHA-1 of the rest of it, which is checked before anything is
// saved. It is put in the bucket three times:
//
//   latest.bundle              always the newest copy
//   daily/YYYY-MM-DD.bundle    one for each day; R2 deletes these after 90 days (the bucket's lifecycle rule; see README.md)
//   monthly/YYYY-MM.bundle     replaced each day of the month, so it ends up the month's last copy; these are kept
//
// and last-run.json says how the last run went.

export const REPOSITORY = "https://github.com/MorrisPearl/morris-lisp.git";
export const TRIES = 3;                         // a run tries this many times before it gives up until tomorrow
export const MINUTES_BETWEEN_TRIES = 2;
const USER_AGENT = "git/morris-lisp-backup";    // (GitHub expects a git client to say it is one)
const LENGTH_DIGITS = 4;                        // a pkt-line starts with its length, these many hexadecimal digits, counting themselves
const FLUSH = "0000";                           // the pkt-line that ends a list
const PACK_CHECKSUM_BYTES = 20;                 // a pack ends with the SHA-1 of the rest of it
const SECONDS_PER_MINUTE = 60;
const MILLISECONDS_PER_SECOND = 1000;

const text = new TextDecoder();
const bytes = new TextEncoder();

/** A pkt-line: the text, after its length (with the length's own four digits) in hexadecimal. */
export function pktLine(line) {
  return (bytes.encode(line).length + LENGTH_DIGITS).toString(16).padStart(LENGTH_DIGITS, "0") + line;
}

/** The pkt-lines at the start of data (a Uint8Array): {lines (text of each; null for a flush), rest (the bytes after the last one read)}.
 *  It stops after `count` lines, or at the end. */
export function readPktLines(data, count = Infinity) {
  const lines = [];
  let at = 0;
  while (lines.length < count && at + LENGTH_DIGITS <= data.length) {
    const length = parseInt(text.decode(data.subarray(at, at + LENGTH_DIGITS)), 16);
    if (Number.isNaN(length)) throw new Error(`GitHub's answer isn't in git's form at byte ${at}`);
    if (length === 0) {
      lines.push(null);
      at += LENGTH_DIGITS;
      continue;
    }
    lines.push(text.decode(data.subarray(at + LENGTH_DIGITS, at + length)));
    at += length;
  }
  return { lines, rest: data.subarray(at) };
}

/** The branches and tags (and HEAD) of GitHub's list, as [name, id] pairs. Left out: GitHub's pull-request refs (refs/pull/...), and the
 *  "peeled" lines of annotated tags (name^{}, the commit a tag object points to; the tag object itself is kept). */
export function refsToCopy(advertisement) {
  const refs = [];
  for (const line of readPktLines(advertisement).lines) {
    if (line === null || line.startsWith("#")) continue;
    const [id, name] = line.split("\0")[0].trim().split(" ");
    const wanted = name === "HEAD" || name.startsWith("refs/heads/") || name.startsWith("refs/tags/");
    if (wanted && !name.endsWith("^{}")) refs.push([name, id]);
  }
  return refs;
}

/** What to send GitHub for a pack of everything the refs reach: a "want" of each id, and "done". */
export function packRequest(refs) {
  const ids = [...new Set(refs.map(([, id]) => id))];
  return ids.map((id) => pktLine(`want ${id}\n`)).join("") + FLUSH + pktLine("done\n");
}

/** The pack in GitHub's answer to packRequest: after a "NAK" line (we said we have nothing), the pack's bytes. */
export function packOf(answer) {
  const { lines, rest } = readPktLines(answer, 1);
  const first = lines[0] || "";
  if (first.startsWith("ERR")) throw new Error(`GitHub said: ${first.trim()}`);
  if (first.trim() !== "NAK") throw new Error(`GitHub's answer didn't start as expected: ${JSON.stringify(first.slice(0, 80))}`);
  return rest;
}

/** Throws unless pack is a whole pack: "PACK" at the start, and at the end the SHA-1 of everything before it. */
export async function checkPack(pack) {
  if (pack.length < PACK_CHECKSUM_BYTES || text.decode(pack.subarray(0, 4)) !== "PACK") throw new Error("what GitHub sent isn't a pack");
  const body = pack.subarray(0, pack.length - PACK_CHECKSUM_BYTES);
  const computed = new Uint8Array(await crypto.subtle.digest("SHA-1", body));
  const given = pack.subarray(pack.length - PACK_CHECKSUM_BYTES);
  if (!computed.every((byte, index) => byte === given[index])) throw new Error("the pack GitHub sent is damaged (its checksum doesn't match)");
}

/** The bundle: its header (the refs), then the pack. */
export function bundleOf(refs, pack) {
  const header = bytes.encode("# v2 git bundle\n" + refs.map(([name, id]) => `${id} ${name}\n`).join("") + "\n");
  const bundle = new Uint8Array(header.length + pack.length);
  bundle.set(header);
  bundle.set(pack, header.length);
  return bundle;
}

async function ask(fetcher, url, options = {}) {
  const answer = await fetcher(url, { ...options, headers: { "User-Agent": USER_AGENT, ...(options.headers || {}) } });
  if (!answer.ok) throw new Error(`GitHub answered HTTP ${answer.status} to ${url}`);
  return new Uint8Array(await answer.arrayBuffer());
}

/** Makes the bundle of the repository, from GitHub: {bundle, refs}. */
export async function makeBundle(fetcher, repository = REPOSITORY) {
  const refs = refsToCopy(await ask(fetcher, `${repository}/info/refs?service=git-upload-pack`));
  if (!refs.some(([name]) => name.startsWith("refs/heads/"))) throw new Error("GitHub listed no branches");
  const answer = await ask(fetcher, `${repository}/git-upload-pack`, {
    method: "POST",
    headers: { "Content-Type": "application/x-git-upload-pack-request", Accept: "application/x-git-upload-pack-result" },
    body: packRequest(refs),
  });
  const pack = packOf(answer);
  await checkPack(pack);
  return { bundle: bundleOf(refs, pack), refs };
}

/** Saves a copy of the repository in the bucket, as of `now` (a Date): latest, the day's, and the month's. Returns what last-run.json says. */
export async function backUp(bucket, fetcher, now) {
  const { bundle, refs } = await makeBundle(fetcher);
  const day = now.toISOString().slice(0, "YYYY-MM-DD".length);
  const month = day.slice(0, "YYYY-MM".length);
  const main = (refs.find(([name]) => name === "refs/heads/main") || [])[1] || null;
  const about = { customMetadata: { main: main || "", refs: String(refs.length) } };
  for (const key of ["latest.bundle", `daily/${day}.bundle`, `monthly/${month}.bundle`]) await bucket.put(key, bundle, about);
  const status = { at: now.toISOString(), ok: true, bytes: bundle.length, refs: refs.map(([name]) => name), main };
  await bucket.put("last-run.json", JSON.stringify(status, null, 2));
  return status;
}

/** A day's run: backUp, tried up to TRIES times. Where it couldn't, last-run.json says why and when the last good copy was made (last_good),
 *  and the run fails (so Cloudflare's dashboard shows it). */
export async function dailyRun(bucket, fetcher, now, pause = MINUTES_BETWEEN_TRIES * SECONDS_PER_MINUTE * MILLISECONDS_PER_SECOND) {
  let problem;
  for (let tried = 1; tried <= TRIES; tried++) {
    try {
      return await backUp(bucket, fetcher, now);
    } catch (error) {
      problem = error;
      if (tried < TRIES) await new Promise((resolve) => setTimeout(resolve, pause));
    }
  }
  const before = await bucket.get("last-run.json");
  const last = before ? JSON.parse(await before.text()) : {};
  const lastGood = last.ok ? last.at : last.last_good || null;
  await bucket.put("last-run.json", JSON.stringify({ at: now.toISOString(), ok: false, problem: String(problem && problem.message),
                                                     last_good: lastGood }, null, 2));
  throw problem;
}
