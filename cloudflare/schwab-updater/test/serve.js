// A stand-in for the deployed Worker, for the Python tests of the Lisp client (lisp_interp/tests/test_cloud_database.py): it serves the Worker's own API
// from a SQLite file, on a port of this computer, with the fake D1 of fakes.js.
//
//   node test/serve.js database.sqlite KEY [PAGE_CELLS [SIGN_IN_KEY]]
//
// With SIGN_IN_KEY it also gives out the Schwab sign-in (handout.js), of the fake Schwab of fakes.js: for lisp_interp/tests/test_schwab_worker.py.
// It prints {"port": N} when it is ready, and stops when its input closes.

import http from "node:http";
import zlib from "node:zlib";

import worker from "../src/index.js";
import { fakeD1, fakeSchwab } from "./fakes.js";

const [path, key, pageCells, signInKey] = process.argv.slice(2);
const db = fakeD1(path);
db.sqlite.exec("CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT)");
const env = { DB: db, DATABASE_KEY: key, API_PAGE_CELLS: pageCells, SCHWAB_SIGN_IN_KEY: signInKey, SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret" };
globalThis.fetch = fakeSchwab().fetch;

const server = http.createServer(async (incoming, outgoing) => {
  const chunks = [];
  for await (const chunk of incoming) chunks.push(chunk);
  const body = Buffer.concat(chunks);
  const answer = await worker.fetch(new Request(`http://localhost${incoming.url}`, {
    method: incoming.method, headers: incoming.headers, body: body.length > 0 ? body : undefined,
  }), env);
  let payload = Buffer.from(await answer.arrayBuffer());
  const headers = Object.fromEntries(answer.headers);
  if ((incoming.headers["accept-encoding"] || "").includes("gzip")) {       // (as Cloudflare does)
    payload = zlib.gzipSync(payload);
    headers["content-encoding"] = "gzip";
  }
  outgoing.writeHead(answer.status, headers);
  outgoing.end(payload);
});

server.listen(0, "127.0.0.1", () => console.log(JSON.stringify({ port: server.address().port })));
process.stdin.on("end", () => process.exit(0));
process.stdin.resume();
