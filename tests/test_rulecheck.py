"""No-AI Short fact check (autopilot/rulecheck.py), offline with saved copies of Launchpad's pages (read 1 Jan 2027)."""
import copy, json, unittest
from datetime import date
from pathlib import Path

from autopilot import config
from autopilot.facts import Facts
from autopilot.rulecheck import check_short

ROOT = Path(__file__).resolve().parent.parent
PAGES = {"https://launchpad.axonscape.com": "home", "https://launchpad.axonscape.com/pricing": "pricing",
         "https://launchpad.axonscape.com/changelog": "changelog", "https://launchpad.axonscape.com/fix": "fix"}


def saved(u):
    return (ROOT / "tests/fixtures/launchpad_pages" / f"{PAGES[u]}.txt").read_text()


class RuleCheckTest(unittest.TestCase):
    def setUp(self):
        self.s = config.load(account="axonscape-youtube")
        self.facts = Facts(self.s.path(self.s.get("brand.facts_file")))
        self.post = {"title": "Check your app from your terminal", "fact_ids": ["check.cli", "check.free", "check.speed"],
                     "caption": "Run npx @axonscape/launchpad launch-check. It takes about 30 seconds and needs no account.",
                     "slides": [], "voiceover": ""}

    def run_check(self, post, fetch=saved, facts=None):
        return check_short(self.s, post, facts or self.facts, fetch, today=date(2027, 1, 3))

    def test_true_short_passes(self):
        self.assertTrue(self.run_check(self.post)["ok"])

    def test_known_wrong_claim_held(self):
        p = copy.deepcopy(self.post); p["caption"] += " It uploads nothing."
        self.assertFalse(self.run_check(p)["ok"])

    def test_wrong_figure_and_command_held(self):
        for extra in (" It takes 10 seconds.", " Then run launchpad up."):
            p = copy.deepcopy(self.post); p["caption"] += extra
            self.assertFalse(self.run_check(p)["ok"], extra)

    def test_unreachable_page_holds(self):
        def down(u): raise IOError("down")
        self.assertFalse(self.run_check(self.post, fetch=down)["ok"])

    def test_site_change_holds(self):
        p = {"title": "Plans", "caption": "Builder is $15 a month.", "slides": [], "voiceover": "", "fact_ids": ["pricing.plans"]}
        self.assertTrue(self.run_check(p)["ok"])
        changed = lambda u: saved(u).replace("$15", "$19")
        self.assertFalse(self.run_check(p, fetch=changed)["ok"])


if __name__ == "__main__":
    unittest.main()
