"""run_tests.py: its jobs have every test of every file, once, and it says so when tests fail or none run."""

import importlib
import os
import subprocess

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase
import run_tests


def names_of_tests(suite):
    """The names of the tests in a unittest suite, in its suites too."""
    for part in suite:
        if isinstance(part, unittest.TestSuite):
            yield from names_of_tests(part)
        else:
            yield part.id()


class TestTheJobs(unittest.TestCase):

    def test_every_test_of_the_slow_files_is_in_one_job(self):
        """(The files that are not slow are a job each, so they can't lose a test.)"""
        loader = unittest.TestLoader()
        for name in run_tests.SLOW_FILES:
            with self.subTest(file=name):
                every = sorted(names_of_tests(loader.loadTestsFromModule(importlib.import_module(name))))
                in_jobs = sorted(test for job in run_tests.jobs_of(name) for test in names_of_tests(loader.loadTestsFromName(job.name)))
                self.assertEqual(in_jobs, every)

    def test_every_file_has_jobs_and_the_slow_ones_come_first(self):
        files = run_tests.test_files()
        self.assertEqual(sorted(files), sorted(entry[:-3] for entry in os.listdir(run_tests.TESTS) if entry.startswith("test_") and entry.endswith(".py")))
        self.assertEqual(files[:len(run_tests.SLOW_FILES)], run_tests.SLOW_FILES)

    def test_the_slow_classes_are_in_the_slow_files(self):
        jobs = [job.name for name in run_tests.SLOW_FILES for job in run_tests.jobs_of(name)]
        for name in run_tests.SLOW_CLASSES:
            self.assertGreater(sum(job.startswith(name + ".") for job in jobs), 1, name)


class TestRunningThem(unittest.TestCase):

    def run_job(self, source):
        """The job of a test file with this source, run."""
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "test_made_up.py"), "w") as out:
                out.write("import unittest, os\n" + source)
            with mock.patch.dict(os.environ, PYTHONPATH=folder):
                return run_tests.Job("test_made_up").run()

    def test_what_a_job_says_of_its_tests(self):
        passing = "class T(unittest.TestCase):\n    def test_a(self): pass\n    @unittest.skip('no')\n    def test_b(self): pass\n"
        job = self.run_job(passing)
        self.assertEqual((job.tests, job.skipped, job.failed), (2, 1, []))
        job = self.run_job(passing + "    def test_c(self): self.fail('c is wrong')\n    def test_d(self): 1 / 0\n")
        self.assertEqual(job.tests, 4)
        self.assertEqual(sorted(name.split()[0] for name in job.failed), ["test_c", "test_d"])
        self.assertIn("c is wrong", job.report)

    def test_a_job_that_runs_no_tests_or_stops_has_failed(self):
        for source in ("", "import no_such_module\n", "class T(unittest.TestCase):\n    def test_a(self): os._exit(0)\n"):
            with self.subTest(source=source):
                self.assertEqual(len(self.run_job(source).failed), 1)

    def test_a_file_it_does_not_have_is_an_error(self):
        done = subprocess.run([sys.executable, "run_tests.py", "test_nothing"], cwd=run_tests.ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("There is no test file test_nothing", done.stderr)


if __name__ == "__main__":
    unittest.main()
