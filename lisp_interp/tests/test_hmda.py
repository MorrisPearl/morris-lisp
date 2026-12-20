"""Reading HMDA's files (lisp_hmda.py), with small files in their shape -- no network."""

from support import *  # noqa: F401,F403
from lisp_core import LispError

import io
import json
import zipfile

import lisp_hmda
import lisp_http

PANEL = """activity_year,lei,respondent_rssd,parent_rssd
2023,BANK,11,-1
2023,MORTGAGECO,22,11
2023,NOBODY,-1,
"""
LOANS = """activity_year,lei,county_code,purchaser_type,loan_amount
2025,BANK,34003,0,200000.0
2025,BANK,34003,0,100000.0
2025,BANK,34003,1,900000.0
2025,BANK,34009,0,50000.0
2025,BANK,NA,0,70000.0
"""


def panel_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("panel.csv", PANEL)
    return buffer.getvalue()


def fake_download(url, cache_hours, headers, name, check=None, **more):
    if "panel" in url:
        data = panel_zip() if "/2023/" in url else b"<html>no such file</html>"
    elif "filers" in url:
        data = json.dumps({"institutions": [{"lei": "BANK"}] if "years=%d" % THE_YEAR in url else []}).encode()
    else:
        data = LOANS.encode()
    if check:
        check(data)
    return data


THE_YEAR = lisp_hmda.newest_first("test")[1]           # (the newest isn't published yet)


class TestHMDA(unittest.TestCase):

    def setUp(self):
        patcher = mock.patch.object(lisp_http, "download", fake_download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lenders_are_listed_under_their_own_and_their_parents_numbers(self):
        with mock.patch.object(lisp_hmda, "newest_first", lambda who: [2025, 2023]):
            self.assertEqual(lisp_hmda.lenders_by_rssd("test"), {11: {"BANK", "MORTGAGECO"}, 22: {"MORTGAGECO"}})

    def test_the_newest_year_with_data(self):
        self.assertEqual(lisp_hmda.latest_year("test"), THE_YEAR)

    def test_loans_kept_are_added_up_by_county(self):
        self.assertEqual(lisp_hmda.loans_by_county("BANK", 2025, "test"), {"34003": (2, 300000.0), "34009": (1, 50000.0)})


if __name__ == "__main__":
    unittest.main()
