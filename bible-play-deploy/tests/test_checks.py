"""python -I -m unittest discover -s <skill>/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import checks as c  # noqa: E402

# Real shape of the store page of com.timeless.bible (2026-11-27).
PAGE = ('..."141":[[["26.11.19"]],[[[36]],[[[24,"7.0"]]]]],"145":[null,[null,"x"]]]...'
        '"26.11.19",null,null,null,null,null,1]]...')


def rows(*pairs):
    return [{"track": "production", "name": str(code), "versionCodes": [code], "state": state} for code, state in pairs]


class StoreVersion(unittest.TestCase):
    def test_reads_the_version_field(self):
        self.assertEqual(c.store_version(PAGE), "26.11.19")

    def test_a_loose_mention_of_the_version_is_not_enough(self):
        # The 2026-11-19 mistake in another form: the version string appearing somewhere in the HTML.
        self.assertIsNone(c.store_version('<p>novedades de 26.11.28</p> "26.11.28"'))

    def test_two_different_values_or_no_page_is_unreadable(self):
        self.assertIsNone(c.store_version(PAGE + '"141":[[["26.11.28"]]'))
        self.assertIsNone(c.store_version(""))
        self.assertIsNone(c.store_version(None))

    def test_varies_with_device_is_unreadable(self):
        self.assertIsNone(c.store_version('"141":[[["Varies with device"]]'))


class Verdict(unittest.TestCase):
    def v(self, releases, store, code=20, name="26.11.28", api_ok=True):
        state, highest = c.review_state(releases, code)
        return c.verdict(api_ok, state, highest, code, store, name)[0]

    def test_in_review_is_waiting_even_if_the_track_says_completed(self):
        # The track of 26.11.19 said "completed" right after publishing; only the review state counts.
        self.assertEqual(self.v(rows((19, "published"), (20, "in-review")), ["26.11.19", "26.11.19"]), c.WAITING)

    def test_published_but_the_store_still_offers_the_old_version_is_waiting(self):
        self.assertEqual(self.v(rows((20, "published")), ["26.11.19", "26.11.28"]), c.WAITING)

    def test_published_and_every_store_page_offers_it_is_a_candidate(self):
        self.assertEqual(self.v(rows((20, "published")), ["26.11.28", "26.11.28"]), c.CANDIDATE)

    def test_an_unreadable_store_page_is_never_conclusive(self):
        self.assertEqual(self.v(rows((20, "published")), ["26.11.28", None]), c.UNKNOWN)
        self.assertEqual(self.v(rows((20, "published")), []), c.UNKNOWN)

    def test_api_failure_is_unknown(self):
        self.assertEqual(self.v([], ["26.11.28"], api_ok=False), c.UNKNOWN)

    def test_rejected_or_gone_from_production(self):
        self.assertEqual(self.v(rows((20, "not-approved")), ["26.11.19"]), c.REJECTED)
        self.assertEqual(self.v(rows((19, "published")), ["26.11.19"]), c.REJECTED)

    def test_a_newer_release_in_production_is_an_anomaly(self):
        self.assertEqual(self.v(rows((20, "published"), (21, "in-review")), ["26.11.28"]), c.ANOMALY)

    def test_states_that_need_the_user(self):
        for state in (c.APPROVED_NOT_PUBLISHED, c.NOT_SENT, c.DRAFT):
            self.assertEqual(self.v(rows((20, state)), ["26.11.19"]), c.ATTENTION)


class TrackerTest(unittest.TestCase):
    def test_live_needs_two_candidates_in_a_row(self):
        t = c.Tracker()
        self.assertEqual(t.feed(c.CANDIDATE), "confirm")
        self.assertEqual(t.feed(c.CANDIDATE), "live")

    def test_anything_between_two_candidates_resets_the_confirmation(self):
        t = c.Tracker()
        t.feed(c.CANDIDATE)
        self.assertEqual(t.feed(c.UNKNOWN), "wait")
        self.assertEqual(t.feed(c.CANDIDATE), "confirm")

    def test_one_odd_rejection_does_not_stop(self):
        t = c.Tracker()
        self.assertEqual(t.feed(c.REJECTED), "recheck")
        self.assertEqual(t.feed(c.WAITING), "wait")
        self.assertEqual(t.feed(c.REJECTED), "recheck")
        self.assertEqual(t.feed(c.REJECTED), "stop-rejected")

    def test_anomaly_twice_stops(self):
        t = c.Tracker()
        t.feed(c.ANOMALY)
        self.assertEqual(t.feed(c.ANOMALY), "stop-anomaly")

    def test_rejected_then_anomaly_is_not_two_of_a_kind(self):
        t = c.Tracker()
        t.feed(c.REJECTED)
        self.assertEqual(t.feed(c.ANOMALY), "recheck")

    def test_state_survives_a_restart_of_the_watcher(self):
        t = c.Tracker()
        t.feed(c.CANDIDATE)
        self.assertEqual(c.Tracker(t.to_dict()).feed(c.CANDIDATE), "live")

    def test_attention(self):
        self.assertEqual(c.Tracker().feed(c.ATTENTION), "attention")


class Flag(unittest.TestCase):
    TEXT = '{\r\n  "underMaintenance": false,\r\n  "languages": {"es": {"underMaintenanceNote": "x"}}\r\n}\r\n'

    def test_sets_only_that_boolean_and_keeps_line_endings(self):
        out = c.set_flag(self.TEXT, "underMaintenance", True)
        self.assertEqual(out, self.TEXT.replace('"underMaintenance": false', '"underMaintenance": true'))
        self.assertTrue(c.get_flag(out, "underMaintenance"))
        self.assertEqual(c.set_flag(out, "underMaintenance", False), self.TEXT)

    def test_missing_or_repeated_key_is_refused(self):
        with self.assertRaises(ValueError):
            c.set_flag('{"other": true}', "underMaintenance", True)
        with self.assertRaises(ValueError):
            c.set_flag('{"underMaintenance": true, "a": {"underMaintenance": false}}', "underMaintenance", True)
        self.assertIsNone(c.get_flag('{"other": true}', "underMaintenance"))


class CafecitoEnd(unittest.TestCase):
    def test_normal_mode_at_start_ends_in_normal_mode_without_asking(self):
        self.assertFalse(c.cafecito_end(False, None))
        self.assertFalse(c.cafecito_end(False, True))

    def test_always_on_at_start_follows_the_users_choice(self):
        self.assertTrue(c.cafecito_end(True, True))
        self.assertFalse(c.cafecito_end(True, False))

    def test_always_on_at_start_without_a_choice_is_refused(self):
        with self.assertRaises(ValueError):
            c.cafecito_end(True, None)


if __name__ == "__main__":
    unittest.main()
