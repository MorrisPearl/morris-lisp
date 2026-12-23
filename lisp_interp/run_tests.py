"""Run the interpreter's tests at the same time, each part of them in a process of its own. From lisp_interp:

    python3 run_tests.py                              # every test
    python3 run_tests.py test_builtins test_tables    # some of the files in tests/
    python3 run_tests.py --workers 4                  # fewer at a time

A test file is one job, except the slow ones (SLOW_FILES), whose test classes, or for the slowest of those (SLOW_CLASSES)
their tests, are each a job: otherwise the last minutes would be spent waiting for one file. The slow ones start first, for the same reason.

It prints a line for each job as it ends, the whole report of any that failed, and at the end how many tests ran and which
failed. A job that ends without running any test, or without a report, counts as failed. The exit code is 0 if all passed."""

import argparse
import ast
import concurrent.futures
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(ROOT, "tests")

SHARE_OF_CORES = 0.75                   # the share of the computer's cores to use: the rest are left for other work
LOW_PRIORITY = 10                       # how much the tests give way to other programs (as the Unix command nice)
# numpy's libraries would start a thread for every core in every job, which then wait for each other: one thread each is as fast
ONE_THREAD = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"}

# The files that take longest, slowest first: each of their classes is a job, or for these classes, each of their tests.
SLOW_FILES = ["test_programs", "test_deal_builder", "test_deal_changes", "test_deal_object", "test_deal_views", "test_deal",
              "test_average_life", "test_reference_doc", "test_backgammon", "test_deal_save", "test_e_means"]
SLOW_CLASSES = {"test_programs.TestChessProgram", "test_deal_builder.TestChangingAndTakingAwayInTheBuilder",
                "test_deal_changes.TestReplacingASplit", "test_deal_object.TestChangingTheCollateral",
                "test_average_life.TestSizingByAverageLife", "test_reference_doc.TestReferenceDocExamples"}


class Job:
    """Some tests to run in one process: a file's, a class's, or a single test, by the name unittest gives them
    (test_programs.TestConsole)."""

    def __init__(self, name):
        self.name = name
        self.seconds = 0.0
        self.tests = self.skipped = 0
        self.failed = []                # the names of the tests that failed
        self.report = ""

    def run(self):
        start = time.monotonic()
        environment = dict(os.environ, PYTHONPATH=os.pathsep.join([TESTS, os.environ.get("PYTHONPATH", "")]), **ONE_THREAD)
        done = subprocess.run([sys.executable, "-m", "unittest", self.name], cwd=ROOT, env=environment, text=True, errors="replace",
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              preexec_fn=lambda: os.nice(LOW_PRIORITY))
        self.seconds = time.monotonic() - start
        self.report = done.stdout
        ran = re.findall(r"^Ran (\d+) tests? in", done.stdout, re.MULTILINE)
        skipped = re.findall(r"skipped=(\d+)", done.stdout)
        self.tests = int(ran[-1]) if ran else 0
        self.skipped = int(skipped[-1]) if skipped else 0
        if done.returncode != 0 or self.tests == 0:
            self.failed = re.findall(r"^(?:FAIL|ERROR): (.*)", done.stdout, re.MULTILINE) or [self.name + " (it ran no tests, or didn't finish)"]
        return self


def classes_of(name):
    """The test classes of a test file, each with its test methods: [(class name, [method, ...]), ...]."""
    with open(os.path.join(TESTS, name + ".py")) as source:
        tree = ast.parse(source.read())
    found = [(node.name, [part.name for part in node.body if isinstance(part, ast.FunctionDef) and part.name.startswith("test")])
             for node in tree.body if isinstance(node, ast.ClassDef)]
    return [(name, methods) for name, methods in found if methods]


def jobs_of(name):
    """The jobs of a test file: one, or for a slow file one for each class (or each test, for SLOW_CLASSES)."""
    if name not in SLOW_FILES:
        return [Job(name)]
    jobs = []
    for class_name, methods in classes_of(name):
        whole = "%s.%s" % (name, class_name)
        jobs += [Job("%s.%s" % (whole, method)) for method in methods] if whole in SLOW_CLASSES else [Job(whole)]
    return jobs


def test_files():
    """Every test file's name, the slow ones first, and then the longest."""
    names = [entry[:-len(".py")] for entry in os.listdir(TESTS) if entry.startswith("test_") and entry.endswith(".py")]
    size = {name: os.path.getsize(os.path.join(TESTS, name + ".py")) for name in names}
    return sorted(names, key=lambda name: (SLOW_FILES.index(name) if name in SLOW_FILES else len(SLOW_FILES), -size[name]))


def main():
    parser = argparse.ArgumentParser(description="Run the tests at the same time, each part of them in a process of its own.")
    parser.add_argument("files", nargs="*", help="test files, such as test_builtins (every one, if none is named)")
    parser.add_argument("--workers", type=int, default=max(1, int(SHARE_OF_CORES * (os.cpu_count() or 1))),
                        help="how many to run at a time (default: %(default)s)")
    chosen = parser.parse_args()
    every = test_files()
    wanted = [os.path.basename(name).removesuffix(".py") for name in chosen.files]
    unknown = [name for name in wanted if name not in every]
    if unknown:
        sys.exit("There is no test file %s in %s." % (", ".join(unknown), TESTS))
    jobs = [job for name in every if not wanted or name in wanted for job in jobs_of(name)]

    print("%d jobs, %d at a time." % (len(jobs), chosen.workers), flush=True)
    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(chosen.workers) as pool:
        for count, done in enumerate(concurrent.futures.as_completed([pool.submit(job.run) for job in jobs]), 1):
            job = done.result()
            print("[%d/%d] %s %s: %d tests, %.0f s" % (count, len(jobs), "FAILED" if job.failed else "ok", job.name, job.tests, job.seconds), flush=True)
            if job.failed:
                print(job.report, flush=True)

    slowest = max(jobs, key=lambda job: job.seconds)
    failed = [name for job in jobs for name in job.failed]
    print("\n%d tests in %.0f seconds (the longest job, %s, took %.0f); %d skipped."
          % (sum(job.tests for job in jobs), time.monotonic() - start, slowest.name, slowest.seconds, sum(job.skipped for job in jobs)))
    print("%d FAILED:\n  %s" % (len(failed), "\n  ".join(failed)) if failed else "All passed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
