import io
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timezone
from unittest.mock import patch

from scripts import query


def row(time, score="4 4 4 4"):
    return {"Time": time, "Riskrating": score}


FIXTURE = {
    "publishCode": "2026120407",
    "publishTime": "2026年12月04日07时",
    "anchors": {"秀山东锚地": {"PreciseForecast": [
        row("04日08时-11时"),
        row("04日11时-14时", "3 4 4 3"),
        row("04日14时-17时"),
        row("04日23时-05日02时"),
        row("05日02时-05时"),
        row("05日08时-11时"),
    ]}},
}


class QueryTest(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 12, 4)
        self.rows = FIXTURE["anchors"]["秀山东锚地"]["PreciseForecast"]
        self.now = datetime(2026, 12, 4, 4, 39, tzinfo=timezone.utc)

    def output(self, callback, *args):
        with redirect_stdout(io.StringIO()) as capture:
            callback(*args)
        return capture.getvalue()

    def test_current_uses_beijing_time_not_first_row(self):
        out = self.output(query.print_summary, FIXTURE, self.now)
        self.assertIn("当前窗口 (04日11时-14时, 北京时间)", out)
        self.assertIn("风力 ●一般 | 阵风 ●适宜 | 浪高 ●适宜 | 能见度 ●一般", out)

    def test_hour_boundary_includes_next_start_not_previous_end(self):
        target = datetime(2026, 12, 4, 14, tzinfo=query.BEIJING)
        self.assertIs(query.matching_window(self.rows, self.day, target), self.rows[2])

    def test_clock_and_relative_day_queries(self):
        for token in ("14:00", "14时", "04日14时", "2026-12-04 14:00"):
            with self.subTest(token=token):
                out = self.output(query.filter_anchor_and_time, FIXTURE, "秀山东", token, self.now)
                self.assertIn("时间: 04日14时-17时", out)
                self.assertNotIn("时间: 04日11时-14时", out)
        out = self.output(query.filter_anchor_and_time, FIXTURE, "秀山东", "明天08时", self.now)
        self.assertIn("时间: 05日08时-11时", out)

    def test_gap_does_not_borrow_a_rating_or_dump_all_rows(self):
        out = self.output(query.filter_anchor_and_time, FIXTURE, "秀山东", "18:00", self.now)
        self.assertIn("没有匹配", out)
        self.assertNotIn("MIO评分", out)
        stale = datetime(2027, 1, 4, 12, tzinfo=query.BEIJING)
        out = self.output(query.print_summary, FIXTURE, stale)
        self.assertIn("无覆盖当前时刻的预报", out)
        self.assertNotIn("MIO评分:", out)

    def test_cross_midnight(self):
        target = datetime(2026, 12, 5, 1, 59, tzinfo=query.BEIJING)
        self.assertIs(query.matching_window(self.rows, self.day, target), self.rows[3])
        self.assertIs(query.matching_window(self.rows, self.day, target.replace(hour=2, minute=0)), self.rows[4])

    def test_month_year_rollover_and_six_hour_window(self):
        start, end = query.slot_bounds("31日20时-01日02时", date(2026, 12, 31))
        self.assertEqual(start, datetime(2026, 12, 31, 20, tzinfo=query.BEIJING))
        self.assertEqual(end, datetime(2027, 1, 1, 2, tzinfo=query.BEIJING))
        self.assertIsNone(query.slot_bounds("31日20时-02日02时", date(2026, 12, 31)))

    def test_no_valid_issue_date_does_not_guess_from_viewers_clock(self):
        self.assertIsNone(query.issue_date({"publishCode": "2026130407"}))
        self.assertIsNone(query.matching_window(self.rows, None, self.now))

    def test_cli_dispatch(self):
        with patch.object(query, "fetch_data", return_value=FIXTURE), \
                patch.object(query.sys, "argv", ["query.py", "秀山东", "2026-12-04 14:00"]):
            out = self.output(query.main)
        self.assertIn("时间: 04日14时-17时", out)


if __name__ == "__main__":
    unittest.main()
