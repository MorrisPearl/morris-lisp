"""The World Bank's and the IMF's data: worldbank-data and imf-data and the
rest. Their servers are played by a fake that answers as they do. support.py
says how to run them."""

import json

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase


def bank_record(two, three, name, year, value):
    return {"country": {"id": two, "value": name}, "countryiso3code": three, "date": str(year), "value": value}


def bank_country(code, name, region):
    return {"id": code, "name": name, "region": {"value": region}, "incomeLevel": {"value": "Low income"},
            "capitalCity": "", "longitude": "", "latitude": ""}


class TestWorldData(LispTestCase):

    def setUp(self):
        super().setUp()
        import lisp_http
        self.urls = []
        records = [bank_record("KE", "KEN", "Kenya", 2025, None), bank_record("KE", "KEN", "Kenya", 2024, 10),
                   bank_record("KE", "KEN", "Kenya", 2023, 9), bank_record("US", "USA", "United States", 2025, 80),
                   bank_record("1W", "WLD", "World", 2025, 500)]

        def fake_download(url, cache_hours, headers, who, shown_url=None, check=None):
            self.urls.append(url)
            data = self.answer(url, records)
            data = data if isinstance(data, bytes) else json.dumps(data).encode()
            if check:
                check(data)
            return data
        patcher = mock.patch.object(lisp_http, "download", fake_download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def answer(self, url, records):
        if "worldbank" in url:
            if "NONE" in url:
                return [{"message": [{"value": "The provided parameter value is not valid"}]}]
            if "/indicator/" in url:
                # (two pages, to see that both are read)
                page = 2 if "&page=2" in url else 1
                return [{"pages": 2}, records[:2] if page == 1 else records[2:]]
            if "/indicator?" in url:
                return [{"pages": 1}, [{"id": "NY.GDP", "name": "GDP (current US$)", "source": {"value": "WDI"}},
                                       {"id": "SP.POP", "name": "Population, total", "source": {"value": "WDI"}}]]
            return [{"pages": 1}, [bank_country("KEN", "Kenya", "Africa"),
                                   bank_country("USA", "United States", "North America"),
                                   bank_country("WLD", "World", "Aggregates")]]
        part = url.rsplit("/", 1)[1]
        lists = {"countries": {"KEN": {"label": "Kenya"}, "USA": {"label": "United States"}, "ATL": {"label": None}},
                 "regions": {"AFQ": {"label": "Africa (Region)"}}, "groups": {"WEOWORLD": {"label": "World"}}}
        if part in lists:
            return {part: lists[part]}
        if part == "indicators":
            return {"indicators": {"NGDP_RPCH": {"label": "Real GDP growth", "unit": "Percent", "dataset": "WEO"}}}
        if part == "NGDP_RPCH":
            return {"values": {"NGDP_RPCH": {"USA": {"1980": 1, "2025": 2, "2026": 3}, "KEN": {"2026": 5},
                                             "WEOWORLD": {"2026": 4}}}}
        return b"<html><head><title>Request Rejected</title></head></html>"

    def column(self, source, name):
        return self.run_lisp('(table-column %s "%s")' % (source, name)).items.tolist()

    def test_world_bank_by_country(self):
        data = '(worldbank-data "NY.GDP" :start-year 2023 :end-year 2025)'
        self.assertEqual(self.column(data, "country"), ["KEN", "USA"])      # not the World, which is a group
        self.assertEqual(self.column(data, "2024")[0], 10.0)
        self.assertTrue(math.isnan(self.column(data, "2025")[0]))
        self.assertIn("date=2023%3A2025", self.urls[0])
        everything = '(worldbank-data "NY.GDP" :start-year 2023 :aggregates #t)'
        self.assertEqual(self.column(everything, "country"), ["KEN", "USA", "WLD"])
        latest = '(worldbank-data "NY.GDP" :start-year 2023 :latest #t)'
        self.assertEqual(self.column(latest, "value"), [10.0, 80.0])
        self.assertEqual(self.column(latest, "year"), [2024, 2025])

    def test_world_bank_series_and_lists(self):
        self.assertShows('(table-column-names (worldbank-series "NY.GDP" (list "us" "ke") :start-year 2023))',
                         '("year" "USA" "KEN" "WLD")')
        self.assertEqual(self.column('(worldbank-search "gdp US")', "code"), ["NY.GDP"])
        self.assertEqual(self.column("(worldbank-countries)", "country"), ["KEN", "USA"])
        self.assertLispError('(worldbank-search "zebras")', "no indicator's name")
        self.assertLispError('(worldbank-data "NONE")', "the World Bank says")

    def test_imf(self):
        data = '(imf-data "NGDP_RPCH" :start-year 2025 :end-year 2026)'
        self.assertEqual(self.column(data, "country"), ["KEN", "USA"])
        self.assertEqual(self.column(data, "2026"), [5.0, 3.0])
        self.assertEqual(self.column('(imf-data "NGDP_RPCH" :aggregates #t :start-year 2026)', "name"),
                         ["Kenya", "United States", "World"])
        self.assertShows('(table-column-names (imf-series "NGDP_RPCH" (list "usa" "WEOWORLD") :start-year 2026))',
                         '("year" "USA" "WEOWORLD")')
        self.assertEqual(self.column('(imf-indicators "gdp growth")', "code"), ["NGDP_RPCH"])
        self.assertEqual(self.column("(imf-countries)", "country"), ["KEN", "USA"])
        self.assertEqual(self.column("(imf-countries :aggregates #t)", "kind"),
                         ["country", "country", "region", "group"])
        self.assertLispError('(imf-data "NOSUCH")', "rejected the request")
        self.assertLispError('(imf-data "NGDP_RPCH" :start-year 2026 :end-year 2025)', "is after")


if __name__ == "__main__":
    unittest.main()
