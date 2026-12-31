import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.models import Article, Source, ScoutItem, Story, Digest, ScoutResult, EditorResult
from src.fetch import parse_feed, canonical_url
from src.sources import Feed
from src.filter import relevant, story_from_item, merge_stories, same_event
from src.agents import scout, editor
from src.db import init_db, save_edition, recent, was_covered, mail_sent, mark_mailed
from src.generate import generate_newsletter
from src.flow import make_flow

NOW = datetime(2026, 12, 31, 10, tzinfo=timezone.utc)
def article(id="a", title="OpenAI releases a new AI model", age=3, category="global_tech", evidence="OpenAI releases a new AI model supporting 32 tools.", kind="primary"):
    return Article(id=id, title=title, evidence=evidence, source=Source(name="Example source", url=f"https://example.com/{id}", kind=kind),
                   published_at=NOW-timedelta(hours=age), categories=[category])

def item(id="a", **kwargs):
    fields = dict(id=id, impact=26, novelty=18, relevance=19,
                  summary="OpenAI released an AI model supporting 32 tools.",
                  why_it_matters="The release could affect developer workflows.",
                  anchor="OpenAI releases a new AI model", developing=False, impact_tags=[])
    fields.update(kwargs)
    return ScoutItem(**fields)

class EditorialTests(unittest.TestCase):
    def test_safe_url_and_stripping(self):
        self.assertEqual(canonical_url("https://example.com/post?utm_source=foo&x=1#frag"), "https://example.com/post?x=1")
        for url in ("javascript:alert(1)", "http://127.0.0.1/admin", "https://user:pass@example.com"):
            self.assertEqual(canonical_url(url), "")

    def test_dates_hosts_and_verified_x_link(self):
        def entry(title, link, date, text):
            return f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate><description><![CDATA[{text}]]></description></item>"
        fresh = "Thu, 31 Dec 2026 09:00:00 GMT"
        items = [
            entry("OpenAI releases a new model", "https://example.com/valid", fresh, '<p>News <a href="https://x.com/sama/status/123">post</a> <a href="https://x.com/unknown/status/123">other</a></p>'),
            entry("Old story about an AI release", "https://example.com/stale", "Mon, 23 Nov 2026 09:00:00 GMT", "old"),
            entry("Unexpected publisher in RSS", "https://evil.site/post", fresh, "invalid"),
            entry("Undated breaking news", "https://example.com/no-date", "", "none"),
        ]
        raw = ("<rss version='2.0'><channel><title>Test</title><link>https://example.com/</link><description>Test</description>" + "".join(items) + "</channel></rss>").encode()
        results, count = parse_feed(Feed("Example", "https://example.com/feed", ("example.com",), ("global_tech",)), raw, NOW)
        self.assertEqual(count, 4)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].related_sources[0].url, "https://x.com/sama/status/123")
        self.assertEqual(len(results[0].related_sources), 1)

    def test_relevance_and_evidence_validation(self):
        a = article()
        self.assertTrue(relevant(a, "global_tech"))
        self.assertFalse(relevant(a, "india"))
        self.assertIsNotNone(story_from_item(item(), a, "global_tech", NOW))
        self.assertIsNone(story_from_item(item(summary="A 900 billion AI model was released."), a, "global_tech", NOW))
        self.assertIsNone(story_from_item(item(anchor="Fabricated supporting source."), a, "global_tech", NOW))
        self.assertIsNone(story_from_item(item(id="invented"), a, "global_tech", NOW))

    def test_no_padded_low_scores_or_unverified_old_story(self):
        a = article()
        self.assertIsNone(story_from_item(item(impact=5, novelty=3, relevance=4), a, "global_tech", NOW))
        self.assertIsNone(story_from_item(item(), article(age=100), "global_tech", NOW))
        old = article(age=50)
        self.assertIsNone(story_from_item(item(impact=20, novelty=15, relevance=18), old, "global_tech", NOW))

    def test_developing_label(self):
        a = article(title="OpenAI reportedly releases a new AI model",
                    evidence="OpenAI reportedly releases a new AI model supporting 32 tools.", kind="reporting")
        s = story_from_item(item(anchor="OpenAI reportedly releases a new AI model",
                                 summary="OpenAI reportedly released an AI model supporting 32 tools."), a, "global_tech", NOW)
        self.assertEqual(s.status, "developing")
        a.source.kind = "social"
        self.assertIsNone(story_from_item(item(anchor="OpenAI reportedly releases a new AI model", developing=True), a, "global_tech", NOW))

    def test_dedup_and_history(self):
        s = story_from_item(item(), article(), "global_tech", NOW)
        self.assertTrue(same_event(s.headline, s.headline))
        self.assertEqual(len(merge_stories([s, s.model_copy()])), 1)
        self.assertFalse(same_event("OpenAI releases an AI model", "OpenAI invests in India"))
        with tempfile.TemporaryDirectory() as d:
            conn = init_db(Path(d)/"history.db")
            digest = Digest(edition="2026-12-29", generated_at=NOW, status="partial", stories=[s])
            save_edition(conn, digest)
            self.assertTrue(was_covered(s, recent(conn,"2026-12-31")))
            self.assertFalse(was_covered(s, recent(conn,"2027-02-01")))
            self.assertFalse(mail_sent(conn, digest.edition))
            mark_mailed(conn, digest.edition)
            self.assertTrue(mail_sent(conn, digest.edition))
            self.assertFalse(was_covered(s, [(s.id, s.headline, "developing", s.sources[0].url)]))
            conn.close()

    def test_scout_rejects_unknown_and_editor_fallback(self):
        a = article()
        def run(*args):
            return ScoutResult(stories=[item(id="unknown"), item(), item()])
        selected, ok = scout([a], "global_tech", NOW, runner=run)
        self.assertTrue(ok)
        self.assertEqual(len(selected), 1)
        chosen, ok = editor(selected, [a], runner=lambda *a: EditorResult(selected_ids=["fake", "a", "a"]))
        self.assertEqual([s.id for s in chosen], ["a"])
        def fail(*args):
            raise RuntimeError("mocked quota")
        fallback, healthy = scout([a], "global_tech", NOW, runner=fail)
        self.assertFalse(healthy)
        self.assertLessEqual(len(fallback), 2)
        chosen, ok = editor(selected, [a], runner=fail)
        self.assertEqual(len(chosen), 1)
        self.assertFalse(ok)

    def test_real_flow_with_mocked_sources_and_agents(self):
        a = article()
        def fetch(now):
            return [a], 1, 1
        def scout_mock(articles, category, now):
            if category == "global_tech":
                return [story_from_item(item(), a, category, now)], True
            return [], True
        def editor_mock(stories, articles):
            return stories, True
        with tempfile.TemporaryDirectory() as d:
            conn = init_db(Path(d)/"newsroom.db")
            captured = []
            result = make_flow(conn, NOW, fetch, scout_mock, editor_mock, facts_fn=lambda *a, **k: [], on_articles=captured.extend).kickoff()
            self.assertEqual(captured, [a])
            self.assertEqual(result.edition, "2026-12-31")
            self.assertEqual(result.status, "partial")
            self.assertEqual(len(result.stories), 1)
            conn.close()

    def test_email_is_escaped_and_contains_only_news(self):
        s = story_from_item(item(), article(), "global_tech", NOW)
        s.headline = "<script>example</script>"
        d = Digest(edition="2026-12-31", generated_at=NOW, status="partial", stories=[s])
        html, plain = generate_newsletter(d)
        self.assertNotIn("<script>", html)
        self.assertIn("https://example.com/a", plain)
        self.assertIn("Why it matters", html)
        self.assertNotIn("LinkedIn post:", plain)


    def test_public_x_posts_are_checked_for_identity_and_age(self):
        from src.social import public_statement
        date = NOW - timedelta(hours=2)
        post_id = str((int(date.timestamp() * 1000) - 1288834974657) << 22)
        url = f"https://x.com/openai/status/{post_id}"
        class Response:
            def raise_for_status(self):
                return None
            def json(self):
                return {"author_url": "https://twitter.com/openai", "html": f'<blockquote><p>OpenAI announces a new AI model for developer workflows.</p><a href="https://twitter.com/openai/status/{post_id}">Date</a></blockquote>'}
        result = public_statement(url, NOW, lambda *a, **k: Response())
        self.assertIsNotNone(result)
        self.assertEqual(result.source.kind, "social")
        self.assertIsNone(public_statement(url.replace("openai", "untrusted"), NOW, lambda *a, **k: Response()))
        self.assertIsNone(public_statement(url, NOW + timedelta(days=2), lambda *a, **k: Response()))

if __name__ == "__main__":
    unittest.main()