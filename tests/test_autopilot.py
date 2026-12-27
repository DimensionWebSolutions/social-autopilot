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


class ReliabilityTest(unittest.TestCase):
    """Relay timing, retries, recovery and the kill switch (all offline)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.s = config.load(data_dir=self.tmp)
        self.week = "2026-12-27"
        planner.run(self.s, self.week, log=lambda *_: None)
        creator.run(self.s, self.week, log=lambda *_: None)
        reviewer.run(self.s, self.week, log=lambda *_: None)
        self.store = Store(self.s)
        for d in self.store.post_dirs(self.week):
            p = self.store.load_post(d)
            if p["status"] == "ready":
                p["status"] = "approved"
                self.store.save_post(d, p)
        # enabled copy accounts (YouTube Shorts) get their week too, as make-week would do
        from autopilot.agents import crosspost
        for name in config.account_names(self.s.raw):
            a = config.load(data_dir=self.tmp, account=name)
            if a.get("derive_from"):
                crosspost.run(a, self.week, log=lambda *_: None)

    def tearDown(self):
        shutil.rmtree(self.tmp)
        os.environ.pop("AUTOPILOT_STOP", None)

    def first_when(self):
        return min(self.store.load_post(d)["when"] for d in self.store.post_dirs(self.week))

    def test_relay_publish_due_at_first_slot(self):
        from autopilot import relay
        self.s.now_override = "2026-12-22T18:00:00"
        relay.mark(self.s, "last_learn_at")
        relay.mark(self.s, "last_health_at")
        step, ev = relay.due_now(self.s)
        self.assertIsNone(step)
        self.assertEqual(ev["publish"].isoformat(), self.first_when())
        self.s.now_override = self.first_when()[:19]
        step, _ = relay.due_now(self.s)
        self.assertEqual(step, "publish")

    def test_relay_make_week_only_when_missing(self):
        from autopilot import relay
        self.s.now_override = "2026-12-20T18:30:00"   # Sunday evening; week of Dec 27 exists
        relay.mark(self.s, "last_learn_at"); relay.mark(self.s, "last_health_at")
        ev = relay.events(self.s)
        self.assertEqual(ev["make-week"].date().isoformat(), "2026-12-27")
        self.s.now_override = "2026-12-27T18:30:00"   # week of Jan 3 doesn't exist
        step, ev = relay.due_now(self.s)
        self.assertLessEqual(ev["make-week"].isoformat(), "2026-12-27T18:30:00+05:30")

    def test_stop_switch_blocks_publish_and_relay(self):
        from autopilot import relay
        os.environ["AUTOPILOT_STOP"] = "yes"
        self.s.now_override = self.first_when()[:19]
        self.assertNotIn("publish", relay.events(self.s))
        self.assertEqual(publisher.run(self.s, log=lambda *_: None), [])

    def test_failed_post_retries_then_fails(self):
        from autopilot.platforms.instagram import InstagramError
        self.s.now_override = self.first_when()[:19]
        self.s.live_flag = True
        self.s.raw["live_posting"] = True
        os.environ.update(AUTOPILOT_LIVE="yes", IG_USER_ID="1", IG_ACCESS_TOKEN="EAtest")
        orig = Instagram.publish
        Instagram.publish = lambda *a, **k: (_ for _ in ()).throw(InstagramError("boom"))
        try:
            probs = []
            publisher.run(self.s, log=lambda *_: None, problems=probs)
            first = [p for _, p in self.store.all_posts() if p["when"] == self.first_when()][0]
            self.assertEqual(first["status"], "approved")
            self.assertIn("retry_after", first)
            for _ in range(2):
                self.s.now_override = first["retry_after"][:19] if "retry_after" in first else self.s.now_override
                publisher.run(self.s, log=lambda *_: None, problems=probs)
                first = [p for _, p in self.store.all_posts() if p["when"] == self.first_when()][0]
            self.assertEqual(first["status"], "failed")
            self.assertTrue(any("FAILED" in p for p in probs))
        finally:
            Instagram.publish = orig
            for k in ("AUTOPILOT_LIVE", "IG_USER_ID", "IG_ACCESS_TOKEN"):
                os.environ.pop(k, None)

    def test_interrupted_post_is_found_not_reposted(self):
        self.s.now_override = self.first_when()[:19]
        self.s.live_flag = True
        self.s.raw["live_posting"] = True
        os.environ.update(AUTOPILOT_LIVE="yes", IG_USER_ID="1", IG_ACCESS_TOKEN="EAtest")
        d = [d for d in self.store.post_dirs(self.week) if self.store.load_post(d)["when"] == self.first_when()][0]
        p = self.store.load_post(d); p["status"] = "publishing"; self.store.save_post(d, p)
        calls = []
        orig_find, orig_pub = Instagram.find_by_caption, Instagram.publish
        Instagram.find_by_caption = lambda self_, cap, limit=10: {"id": "999", "permalink": "https://instagram.com/p/x"}
        Instagram.publish = lambda *a, **k: calls.append(1)
        try:
            publisher.run(self.s, log=lambda *_: None, only=p["id"])
            self.assertEqual(self.store.load_post(d)["status"], "posted")
            self.assertEqual(calls, [])
        finally:
            Instagram.find_by_caption, Instagram.publish = orig_find, orig_pub
            for k in ("AUTOPILOT_LIVE", "IG_USER_ID", "IG_ACCESS_TOKEN"):
                os.environ.pop(k, None)


class MultiAccountTest(unittest.TestCase):
    def test_accounts_load_with_their_own_settings(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            fb = config.load(data_dir=tmp, account="ancientmind-facebook")
            self.assertEqual(fb.platform, "facebook")
            self.assertEqual(fb.get("brand.theme"), "ancientmind")
            self.assertEqual(fb.data_dir, tmp / "accounts" / "ancientmind-facebook")
            self.assertEqual(fb.media_prefix(), "accounts/ancientmind-facebook/")
            ig = config.load(data_dir=tmp)
            self.assertEqual(ig.platform, "instagram")
            self.assertEqual(ig.media_prefix(), "")
        finally:
            shutil.rmtree(tmp)

    def test_threads_text_fits_and_uses_real_link(self):
        from autopilot.agents.crosspost import threads_text
        cap = ("Hook line here. 👀\n\n" + "A long paragraph of detail. " * 30 +
               "\n\nShort one.\n\nFree launch check: link in bio\n\n#vibecoding #aicoding")
        t = threads_text(cap, "launchpad.axonscape.com")
        self.assertLessEqual(len(t), 500)
        self.assertTrue(t.endswith("Free launch check: launchpad.axonscape.com"))
        self.assertNotIn("#vibecoding", t)

    def test_quotes_must_be_word_for_word(self):
        from autopilot import quotes
        tmp = Path(tempfile.mkdtemp())
        try:
            s = config.load(data_dir=tmp, account="ancientmind-facebook")
            d = quotes.source_dir(s)
            d.mkdir(parents=True)
            (d / "x.txt").write_text("You have power over your mind,\nnot outside events. Realize this.\n")
            from autopilot.store import write_json
            write_json(d / "index.json", {"x": {"author": "Marcus Aurelius", "cite": "Test", "url": ""}})
            self.assertTrue(quotes.verify(s, "You have power over your mind, not outside events.", "Marcus Aurelius"))
            self.assertFalse(quotes.verify(s, "You have power over your mind, not over events.", "Marcus Aurelius"))
            self.assertFalse(quotes.verify(s, "You have power over your mind, not outside events.", "Seneca"))
        finally:
            shutil.rmtree(tmp)

    def test_facebook_and_threads_dry_run(self):
        from autopilot.platforms.base import get_platform
        tmp = Path(tempfile.mkdtemp())
        try:
            post = {"id": "p", "week": "2026-12-27", "format": "carousel", "caption": "Hello", "hashtags": ["#a"]}
            fb = get_platform(config.load(data_dir=tmp, account="ancientmind-facebook"))
            res = fb.publish(post, ["https://x/1.jpg", "https://x/2.jpg"], dry_run=True)
            self.assertEqual([c["url"].rsplit("/", 1)[-1] for c in res["calls"]], ["photos", "photos", "feed"])
            th = get_platform(config.load(data_dir=tmp, account="axonscape-threads"))
            res = th.publish(dict(post, format="single"), ["https://x/1.jpg"], dry_run=True)
            self.assertTrue(res["calls"][-1]["url"].endswith("threads_publish"))
        finally:
            shutil.rmtree(tmp)


class YouTubeTest(unittest.TestCase):
    def test_shorts_metadata_and_dry_run(self):
        from autopilot import config
        from autopilot.platforms.base import get_platform
        s = config.load(account="axonscape-youtube")
        yt = get_platform(s)
        post = {"title": "Ship it safely", "caption": "Body", "hashtags": ["#ai"], "format": "reel"}
        res = yt.publish(post, ["https://x/v.mp4", "https://x/c.jpg"], dry_run=True)
        body = res["calls"][0]["body"]
        self.assertTrue(body["snippet"]["title"].endswith("#Shorts"))
        self.assertTrue(body["status"]["containsSyntheticMedia"])
        with self.assertRaises(Exception):
            yt.publish(dict(post, format="single"), ["https://x/a.jpg"], dry_run=True)
