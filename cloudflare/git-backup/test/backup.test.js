// Tests of src/backup.js. A real git repository, made here, stands in for GitHub: the fake GitHub lists its refs as GitHub does (with a
// pull-request ref and a peeled tag, which are left out) and answers with a pack git makes of it; the bundle is then cloned with git.

import { test, describe, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { REPOSITORY, TRIES, backUp, dailyRun, packRequest, pktLine, readPktLines, refsToCopy } from "../src/backup.js";

const git = (folder, ...args) => execFileSync("git", ["-C", folder, ...args], { encoding: "utf8" }).trim();
const gitBytes = (folder, args, input) => execFileSync("git", ["-C", folder, ...args], { input, maxBuffer: 1 << 28 });

/** A repository with two branches, a lightweight and an annotated tag, and a few commits. */
function makeRepository() {
  const folder = mkdtempSync(join(tmpdir(), "repository-"));
  git(folder, "init", "-q", "-b", "main");
  git(folder, "config", "user.email", "test@example.com");
  git(folder, "config", "user.name", "Test");
  for (const [file, words] of [["a.txt", "one"], ["b.txt", "two"], ["a.txt", "three"]]) {
    writeFileSync(join(folder, file), words + "\n");
    git(folder, "add", file);
    git(folder, "commit", "-q", "-m", `${file}: ${words}`);
  }
  git(folder, "tag", "light");
  git(folder, "tag", "-a", "annotated", "-m", "a tag with a message", "HEAD~1");
  git(folder, "checkout", "-q", "-b", "side", "HEAD~2");
  writeFileSync(join(folder, "c.txt"), "side\n");
  git(folder, "add", "c.txt");
  git(folder, "commit", "-q", "-m", "on the side");
  git(folder, "checkout", "-q", "main");
  return folder;
}

/** A fake GitHub serving the repository: its ref list, and a pack of what is wanted. `damage` changes a byte of the pack. */
function fakeGitHub(folder, { damage = false, failures = 0 } = {}) {
  let failed = 0;
  const asked = [];
  async function fetcher(url, options = {}) {
    asked.push({ url, options });
    if (failed < failures) {
      failed++;
      return new Response("busy", { status: 503 });
    }
    if (url === `${REPOSITORY}/info/refs?service=git-upload-pack`) {
      const refs = git(folder, "show-ref", "--head", "--dereference").split("\n").map((line) => line.split(" "));
      refs.push([refs[0][0], "refs/pull/1/head"]);
      const lines = refs.map(([id, name], index) => pktLine(index === 0 ? `${id} ${name}\0multi_ack side-band-64k symref=HEAD:refs/heads/main\n` : `${id} ${name}\n`));
      return new Response(pktLine("# service=git-upload-pack\n") + "0000" + lines.join("") + "0000");
    }
    if (url === `${REPOSITORY}/git-upload-pack` && options.method === "POST") {
      const wants = readPktLines(new TextEncoder().encode(options.body)).lines.filter((line) => line && line.startsWith("want "))
        .map((line) => line.split(" ")[1].trim());
      const pack = new Uint8Array(gitBytes(folder, ["pack-objects", "--stdout", "--revs", "-q"], wants.join("\n") + "\n"));
      if (damage) pack[Math.floor(pack.length / 2)] ^= 1;
      const answer = new Uint8Array(pktLine("NAK\n").length + pack.length);
      answer.set(new TextEncoder().encode(pktLine("NAK\n")));
      answer.set(pack, pktLine("NAK\n").length);
      return new Response(answer);
    }
    return new Response("not found", { status: 404 });
  }
  return { fetcher, asked };
}

/** A fake R2 bucket: put and get, kept in a Map. */
function fakeBucket() {
  const objects = new Map();
  return {
    objects,
    async put(key, value, about) { objects.set(key, { value: typeof value === "string" ? value : new Uint8Array(value), about }); },
    async get(key) {
      const found = objects.get(key);
      return found ? { text: async () => (typeof found.value === "string" ? found.value : new TextDecoder().decode(found.value)) } : null;
    },
  };
}

const NOW = new Date("2026-12-15T10:00:00Z");

describe("a copy of the repository from GitHub", () => {
  let repository;
  beforeEach(() => { repository = makeRepository(); });

  test("pkt-lines: the length counts its own four digits; 0000 ends a list", () => {
    assert.equal(pktLine("done\n"), "0009done\n");
    const { lines } = readPktLines(new TextEncoder().encode("0009done\n0000" + "0008NAK\n"));
    assert.deepEqual(lines, ["done\n", null, "NAK\n"]);
  });

  test("the refs copied are the branches, the tags and HEAD, not pull requests or peeled tags", () => {
    const advertisement = new TextEncoder().encode(pktLine("# service=git-upload-pack\n") + "0000" +
      pktLine("aaa HEAD\0caps\n") + pktLine("aaa refs/heads/main\n") + pktLine("bbb refs/pull/7/head\n") +
      pktLine("ccc refs/tags/v1\n") + pktLine("ddd refs/tags/v1^{}\n") + "0000");
    assert.deepEqual(refsToCopy(advertisement), [["HEAD", "aaa"], ["refs/heads/main", "aaa"], ["refs/tags/v1", "ccc"]]);
    assert.equal(packRequest([["HEAD", "aaa"], ["refs/heads/main", "aaa"]]), pktLine("want aaa\n") + "0000" + pktLine("done\n"),
                 "each id wanted once");
  });

  test("the bundle is put in the bucket three times, and git clones it with every branch, tag and commit", async () => {
    const bucket = fakeBucket();
    const status = await backUp(bucket, fakeGitHub(repository).fetcher, NOW);
    assert.deepEqual([...bucket.objects.keys()].sort(), ["daily/2026-12-15.bundle", "last-run.json", "latest.bundle", "monthly/2026-12.bundle"]);
    assert.equal(status.main, git(repository, "rev-parse", "main"));
    assert.deepEqual(status.refs, ["HEAD", "refs/heads/main", "refs/heads/side", "refs/tags/annotated", "refs/tags/light"]);
    assert.equal(bucket.objects.get("latest.bundle").about.customMetadata.main, status.main);

    const folder = mkdtempSync(join(tmpdir(), "restored-"));
    const file = join(folder, "copy.bundle");
    writeFileSync(file, bucket.objects.get("latest.bundle").value);
    git(repository, "bundle", "verify", "--quiet", file);
    execFileSync("git", ["clone", "-q", file, join(folder, "copy")]);
    const copy = join(folder, "copy");
    assert.equal(git(copy, "rev-parse", "HEAD"), git(repository, "rev-parse", "main"), "main is checked out");
    assert.equal(git(copy, "rev-parse", "origin/side"), git(repository, "rev-parse", "side"));
    assert.equal(git(copy, "cat-file", "-t", "annotated"), "tag", "the annotated tag is the tag object, with its message");
    assert.equal(git(copy, "rev-parse", "light"), git(repository, "rev-parse", "light"));
    assert.equal(git(copy, "rev-list", "--all", "--count"), git(repository, "rev-list", "--all", "--count"));
    git(copy, "fsck", "--no-progress", "--full");
  });

  test("a damaged pack isn't saved; after a few tries the run fails, and last-run.json says why and when the last good copy was", async () => {
    const bucket = fakeBucket();
    await backUp(bucket, fakeGitHub(repository).fetcher, new Date("2026-12-14T10:00:00Z"));
    const github = fakeGitHub(repository, { damage: true });
    await assert.rejects(dailyRun(bucket, github.fetcher, NOW, 0), /damaged/);
    assert.equal(github.asked.length, 2 * TRIES, "each try asks for the refs and the pack");
    assert.ok(!bucket.objects.has("daily/2026-12-15.bundle"));
    const status = JSON.parse(await (await bucket.get("last-run.json")).text());
    assert.deepEqual([status.ok, status.last_good], [false, "2026-12-14T10:00:00.000Z"]);
    assert.match(status.problem, /checksum/);
  });

  test("when GitHub is busy it tries again", async () => {
    const bucket = fakeBucket();
    const status = await dailyRun(bucket, fakeGitHub(repository, { failures: 1 }).fetcher, NOW, 0);
    assert.equal(status.ok, true);
    assert.ok(bucket.objects.has("daily/2026-12-15.bundle"));
  });

  test("an error from GitHub is passed on", async () => {
    const fetcher = async (url) => (url.includes("info/refs")
      ? fakeGitHub(repository).fetcher(url)
      : new Response(pktLine("ERR upload-pack: not our ref\n")));
    await assert.rejects(backUp(fakeBucket(), fetcher, NOW), /GitHub said: ERR upload-pack: not our ref/);
  });
});
