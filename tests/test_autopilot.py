"""Offline tests. Run: python -m unittest discover tests"""
import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ["AUTOPILOT_OFFLINE"] = "1"
for k in ("AUTOPILOT_LIVE", "IG_ACCESS_TOKEN", "IG_USER_ID"):
    os.environ.pop(k, None)

from autopilot import config  # noqa: E402
from autopilot.agents import creator, planner, publisher, reviewer  # noqa: E402
from autopilot.facts import Facts  # noqa: E402
from autopilot.platforms.instagram import Instagram  # noqa: E402
from autopilot.store import Store  # noqa: E402


class AutopilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.s = config.load(data_dir=cls.tmp)
        cls.week = "2026-12-27"
        planner.run(cls.s, cls.week, log=lambda *_: None)
        creator.run(cls.s, cls.week, log=lambda *_: None)
        reviewer.run(cls.s, cls.week, log=lambda *_: None)
        cls.store = Store(cls.s)
        cls.facts = Facts(cls.s.path(cls.s.get("brand.facts_file")))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def posts(self):
        return [(d, self.store.load_post(d)) for d in self.store.post_dirs(self.week)]

    def test_plan_has_14_posts_with_format_mix(self):
        ps = [p for _, p in self.posts()]
        self.assertEqual(len(ps), 14)
        fm = {f: sum(p["format"] == f for p in ps) for f in ("single", "carousel", "reel")}
        self.assertEqual(fm, {"single": 8, "carousel": 4, "reel": 2})
        self.assertEqual(len({p["topic"] for p in ps}), 14, "no topic twice in one week")

    def test_all_library_posts_pass_review(self):
        for _, p in self.posts():
            self.assertEqual(p["status"], "ready", (p["id"], p["review"]))

    def test_reviewer_blocks_figures_not_in_facts(self):
        d, p = self.posts()[0]
        bad = copy.deepcopy(p)
        bad["caption"] += "\n\nBuilder is $20 a month and 97% of apps fail."
        problems, _, _ = reviewer.check(self.s, self.facts, bad, d)
        joined = " ".join(problems)
        self.assertIn("97%", joined)
        self.assertIn("$20", joined)

    def test_reviewer_blocks_secrets_and_links(self):
        d, p = self.posts()[0]
        bad = copy.deepcopy(p)
        bad["caption"] += " key sk-ant-api03-abcdefghijklmnopqrstuv see evil-site.com/x"
        problems, _, _ = reviewer.check(self.s, self.facts, bad, d)
        self.assertTrue(any("key or token" in x for x in problems))
        self.assertTrue(any("evil-site.com" in x for x in problems))

    def test_images_are_instagram_ready_jpegs(self):
        from PIL import Image
        for d, p in self.posts():
            for f in p["files"]:
                with Image.open(d / f) as im:
                    self.assertEqual((im.format, im.size), ("JPEG", (1080, 1350)))
            if p["format"] == "reel":
                self.assertTrue((d / "reel.mp4").stat().st_size > 50_000)

    def test_live_is_locked_by_default(self):
        self.assertFalse(self.s.is_live)
        s2 = config.load(data_dir=self.tmp, live=True)
        self.assertFalse(s2.is_live, "--live alone must not publish")

    def test_dry_run_publish_makes_no_network_calls(self):
        ig = Instagram(self.s)
        ps = {p["format"]: p for _, p in self.posts()}
        res = ig.publish(ps["carousel"], publisher.media_urls(self.s, ps["carousel"]), dry_run=True)
        methods = [(c["method"], c["url"].rsplit("/", 1)[-1]) for c in res["calls"]]
        self.assertEqual(methods[-1], ("POST", "media_publish"))
        self.assertTrue(any(c["params"].get("media_type") == "CAROUSEL" for c in res["calls"]))
        self.assertTrue(all("access_token" not in c["params"] for c in res["calls"]))
        res = ig.publish(ps["reel"], publisher.media_urls(self.s, ps["reel"]), dry_run=True)
        self.assertEqual(res["calls"][0]["params"]["media_type"], "REELS")


if __name__ == "__main__":
    unittest.main()
