"""Regression: Cloudflare answers 403 to Python's default User-Agent, so `site_urls` said the site of
Interview Prep was not live (2026-12-09) and `setup --only publish` skipped publishing although
https://interviewprep.era-soft.app answered 200 to a browser. The check must send a browser-like agent."""
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gcp_auth  # noqa: E402


class Response:
    def __init__(self, status):
        self.status = status


def cloudflare_like(request, timeout=None):
    agent = request.get_header("User-agent") or "Python-urllib/3.14"
    if agent.startswith("Python-urllib"):
        raise OSError("HTTP Error 403: Forbidden")

    @contextmanager
    def ok():
        yield Response(200)
    return ok()


class UrlAnswersTest(unittest.TestCase):
    def test_site_behind_cloudflare_counts_as_live(self):
        self.assertTrue(gcp_auth.url_answers("https://example.app/privacy/", opener=cloudflare_like))

    def test_unreachable_site_is_not_live(self):
        def down(request, timeout=None):
            raise OSError("no route")
        self.assertFalse(gcp_auth.url_answers("https://example.app/", opener=down))


if __name__ == "__main__":
    unittest.main()
