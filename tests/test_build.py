import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from build import build_css, convert  # noqa: E402


class ConvertTest(unittest.TestCase):
    def test_domain_formats_are_merged_and_deduplicated(self):
        rules, _ = convert(["ads.com", "||ads.com^", "0.0.0.0 track.net", "127.0.0.1 localhost"])
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0]["condition"]["requestDomains"], ["ads.com", "track.net"])

    def test_comments_and_cosmetic_filters(self):
        rules, skipped = convert(["! a", "# b", "## Abschnitt", "[Adblock Plus 2.0]", "", "example.com##.ad"])
        self.assertEqual(rules, [])
        self.assertEqual(sum(skipped.values()), 1)

    def test_options(self):
        rules, _ = convert(["||x.com/ad$script,third-party,domain=a.de|~b.de"])
        self.assertEqual(rules[0]["condition"], {
            "urlFilter": "||x.com/ad",
            "resourceTypes": ["script"],
            "domainType": "thirdParty",
            "initiatorDomains": ["a.de"],
            "excludedInitiatorDomains": ["b.de"],
        })

    def test_exceptions_have_higher_priority(self):
        rules, _ = convert(["||x.com^", "@@||x.com/ok.js", "@@||site.de^$document"])
        by_action = {r["action"]["type"]: r for r in rules}
        self.assertGreater(by_action["allow"]["priority"], by_action["block"]["priority"])
        self.assertEqual(by_action["allowAllRequests"]["condition"]["resourceTypes"], ["main_frame", "sub_frame"])

    def test_unsupported_lines_are_skipped_not_widened(self):
        rules, skipped = convert(["||x.com^$popup", r"/banner\d+/", "*", "||x.com^$domain=google.*"])
        self.assertEqual(rules, [])
        self.assertEqual(sum(skipped.values()), 4)

    def test_document_block_only_affects_page_visits(self):
        rules, _ = convert(["||x.com^$document"])
        self.assertEqual(rules[0]["condition"], {"resourceTypes": ["main_frame"], "requestDomains": ["x.com"]})

    def test_youtube_css(self):
        css = build_css(["! Kommentar", "", "#player-ads", "#player-ads", "a { color: red }"])
        self.assertEqual(css, "#player-ads { display: none !important; }\n")

    def test_path_patterns(self):
        rules, _ = convert(["/adsbygoogle.js", "/pagead/js/*"])
        self.assertEqual([r["condition"]["urlFilter"] for r in rules], ["/adsbygoogle.js", "/pagead/js/*"])


if __name__ == "__main__":
    unittest.main()
