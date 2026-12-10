"""Regression: the branding step looked for the zone in the page text, found it inside the URLs
(https://interviewprep.era-soft.app/...), never added the authorized domain and Google kept Save
disabled ("Falta el dominio era-soft.app"), so publishing timed out (2026-12-09)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gcp_auth  # noqa: E402

URLS = ["Interview Prep", "https://interviewprep.era-soft.app/", "https://interviewprep.era-soft.app/privacy/",
        "https://interviewprep.era-soft.app/terms/", ""]


class AuthorizedDomainTest(unittest.TestCase):
    def test_urls_with_the_zone_do_not_count_as_the_domain(self):
        self.assertTrue(gcp_auth.needs_authorized_domain(URLS, "era-soft.app"))

    def test_domain_already_added(self):
        self.assertFalse(gcp_auth.needs_authorized_domain(URLS + ["era-soft.app"], "era-soft.app"))


if __name__ == "__main__":
    unittest.main()
