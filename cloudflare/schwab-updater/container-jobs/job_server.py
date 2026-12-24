"""What the programs that run in a container on Cloudflare have in common: each does one piece of work, while a small web server answers for it.

The Worker starts the container (src/containers.js), which fetches this repository from GitHub and runs one of the programs beside this file. The Worker
then asks, on PORT:

  GET /state        {"state": "working"}, {"state": "done"} or {"state": "failed", "error": "..."}, with whatever more the program says of its results
  GET /...          a result, at the path the program gave it, as soon as it is there

The container can't write to any database: the Worker fetches the results and saves them. What the program may read, it is told in its environment.
"""

import http.server
import json
import os
import sys
import threading
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lisp_interp"))        # (the Lisp interpreter's modules)

PORT = 8080
HTTP_OK = 200
HTTP_NOT_FOUND = 404
MOST_BLOCK_CHARACTERS = 1_000_000               # D1 takes no more than 2 MB as one value


def as_json(value):
    return json.dumps(value, allow_nan=False).encode("utf-8")


def blocks_of(rows):
    """Rows for the database, as JSON lists of no more than MOST_BLOCK_CHARACTERS each: the Worker hands each on to a statement as it is."""
    blocks, block, length = [], [], 0
    for text in (json.dumps(row, allow_nan=False) for row in rows):
        if block and length + len(text) > MOST_BLOCK_CHARACTERS:
            blocks.append("[%s]" % ",".join(block))
            block, length = [], 0
        block.append(text)
        length += len(text) + 1                 # (and a comma)
    if block:
        blocks.append("[%s]" % ",".join(block))
    return blocks


def write_credentials(folder, entries):
    """A credentials file with only these entries, for the interpreter's functions to read. Returns its path."""
    path = os.path.join(folder, "credentials.json")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)          # (readable only by this user)
    with os.fdopen(descriptor, "w") as f:
        json.dump(entries, f)
    return path


class Job:
    """The one piece of work of this container: how far it is, and the results it has so far."""

    def __init__(self, work):
        self.work = work                        # a function of the job and the environment, which calls publish with each of its results
        self.state = {"state": "working"}
        self.results = {}                       # {path: the result, as JSON}

    def publish(self, path, result, **said):
        """Has a result ready to be asked for at the path, and says more in the state."""
        self.results[path] = as_json(result)
        self.state = {**self.state, **said}

    def run(self, environment):
        try:
            self.work(self, environment)
            self.state = {**self.state, "state": "done"}
        except Exception as problem:            # (whatever it was, the Worker has to be told, and writes it in its log)
            traceback.print_exc()
            self.state = {**self.state, "state": "failed", "error": str(problem) or type(problem).__name__}

    def answer(self, path):
        """The answer to a request: its HTTP status, and what it says, as JSON."""
        if path == "/state":
            return HTTP_OK, as_json(self.state)
        if path in self.results:
            return HTTP_OK, self.results[path]
        return HTTP_NOT_FOUND, as_json({"error": "there is nothing at that address"})


def server_for(job, port):
    """A web server that gives the job's answers."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, data = job.answer(self.path)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *arguments):          # (the Worker asks every half minute: not worth a line each)
            pass

    return http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)


def serve(work):
    """Does the work, and answers for it until the container is stopped."""
    job = Job(work)
    threading.Thread(target=job.run, args=(dict(os.environ),), daemon=True).start()
    server_for(job, PORT).serve_forever()
