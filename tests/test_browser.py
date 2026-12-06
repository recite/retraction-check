import functools
import os
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class BrowserChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = os.environ.get("PUBLISHED_SITE_URL")
        if not base:
            handler = functools.partial(QuietHandler, directory=Path("build").resolve())
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            cls.addClassCleanup(server.server_close)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cls.addClassCleanup(server.shutdown)
            base = f"http://127.0.0.1:{server.server_port}/site/"
        cls.base = base.rstrip("/") + "/"
        runner = sync_playwright().start()
        cls.addClassCleanup(runner.stop)
        cls.browser = runner.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.page.close)
        self.page.goto(self.base)
        self.refs = self.page.get_by_label("References or DOIs")
        self.status = self.page.get_by_role("status")

    def check(self, text):
        self.refs.fill(text)
        self.page.get_by_role("button", name="Check references").click()

    def test_real_examples_in_published_guide(self):
        self.page.get_by_text("User guide", exact=True).click()
        expect(self.page.get_by_role("heading", name="Use the Data")).to_be_visible()
        self.page.get_by_text("Open the checker").click()
        self.page.get_by_role("button", name="Try an example").click()
        sections = self.page.locator("#results section")
        expect(sections).to_have_count(2, timeout=60000)
        first, second = sections.nth(0), sections.nth(1)
        expect(first).to_contain_text("Exact article DOI")
        for expected in ["Correction · 2004-03-06", "Retraction · 2010-02-06"]:
            expect(first).to_contain_text(expected)
        dates = first.locator("strong").all_text_contents()
        self.assertLess(
            dates.index("Correction · 2004-03-06"),
            dates.index("Retraction · 2010-02-06"),
        )
        expect(second).to_contain_text("Possible title match")
        expect(second.get_by_text("Publisher notice").first).to_have_attribute(
            "href", "https://doi.org/10.1038/nature13598"
        )

    def test_doi_precedence_ama_group_authors_and_privacy(self):
        title = "Stimulus-triggered Fate Conversion of Somatic Cells Into Pluripotency"
        secret = "LocalBibliographyMarker"
        sent = []
        self.page.on(
            "request", lambda req: sent.append((req.url, req.method, req.post_data))
        )
        self.check(
            "\n".join(
                [
                    "https://doi.org/10.1038/NATURE12968.",
                    title + " doi:10.9999/no-entry-" + secret,
                    "Lee A, Po B, Ye C, Lu D, Foo E, Poe F, Yu G; Study Group. "
                    + title
                    + ". Nature. 2014.",
                    "<b>short</b>",
                    "10.1038/nature12968 10.1038/nature13598",
                ]
            )
        )
        sections = self.page.locator("#results section")
        expect(sections).to_have_count(5, timeout=60000)
        expect(sections.nth(0)).to_contain_text("Exact article DOI")
        expect(sections.nth(1)).to_contain_text("No notice found for this DOI")
        expect(sections.nth(1).locator("li")).to_have_count(0)
        expect(sections.nth(2)).to_contain_text("Possible title match")
        expect(sections.nth(3)).to_contain_text("<b>short</b>")
        expect(sections.nth(3).locator("b")).to_have_count(0)
        expect(sections.nth(4)).to_contain_text("Multiple DOIs")
        for url, method, body in sent:
            self.assertEqual(urlsplit(url).netloc, urlsplit(self.base).netloc)
            self.assertNotIn(secret, url)
            self.assertEqual(method, "GET")
            self.assertIsNone(body)

    def test_later_reinstatement_stays_visible(self):
        self.check("10.1159/000443123")
        result = self.page.locator("#results")
        expect(result).to_contain_text("Reinstatement · 2020-09-01", timeout=60000)
        timeline = result.locator("strong").all_text_contents()
        self.assertLess(
            timeline.index("Retraction · 2020-08-01"),
            timeline.index("Reinstatement · 2020-09-01"),
        )

    def test_failed_download_can_retry_and_empty_input_is_distinct(self):
        self.check("")
        expect(self.status).to_have_text("Enter a reference or DOI.")
        self.check("\n".join(["reference"] * 101))
        expect(self.status).to_contain_text("up to 100")
        self.page.route("**/notices.json", lambda route: route.abort())
        self.check("10.1038/nature12968")
        expect(self.status).to_contain_text("Could not load")
        expect(self.page.locator("#results section")).to_have_count(0)
        self.page.unroute("**/notices.json")
        self.check("10.1038/nature12968")
        expect(self.page.locator("#results")).to_contain_text(
            "Retraction · 2014-07-02", timeout=60000
        )
