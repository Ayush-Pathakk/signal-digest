import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.models import Digest, Story, Source
from src.story_memory import update_story_memory


def event(id, headline, day, url=None, status="confirmed", category="global_tech",
          coverage="editorial", feature="news", other_sources=None):
    return Story(id=id, headline=headline, summary=f"Source reports: {headline}.",
                 why_it_matters="A source-backed development for the newsroom.",
                 category=category, status=status, score=90,
                 published_at=datetime(2026, 12, day, 9, tzinfo=timezone.utc),
                 sources=[Source(name="Example reporting", url=url or f"https://example.org/{id}",
                                 kind="reporting"), *(other_sources or [])],
                 coverage=coverage, feature=feature)


def edition(day, stories):
    now = datetime(2026, 12, day, 15, tzinfo=timezone.utc)
    return Digest(edition=now.date().isoformat(), generated_at=now,
                  status="complete" if stories else "empty", stories=stories)


class StoryMemoryTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "memory.json"

    def test_editions_persist_and_exact_source_rerun_is_idempotent(self):
        first = event("a", "Nvidia launches a new enterprise AI chip", 29,
                      url="https://example.org/nvidia-chip/?utm_source=first")
        day1 = update_story_memory(edition(30, [first]), self.path)
        repeated = event("b", first.headline, 30, url="http://www.example.org/nvidia-chip#section")
        next_story = event("c", "Nvidia announces new inference benchmarks", 31)
        day2 = edition(31, [repeated, next_story])
        result = update_story_memory(day2, self.path)
        self.assertEqual(result, update_story_memory(day2, self.path))
        self.assertEqual(result, json.loads(self.path.read_text(encoding="utf-8")))
        self.assertEqual(day1["first_edition"], "2026-12-30")
        self.assertEqual(result["editions"], ["2026-12-30", "2026-12-31"])
        self.assertEqual(len(result["stories"]), 2)
        current, prior = result["stories"]
        self.assertEqual(prior["memory_id"], "a")
        self.assertEqual(prior["first_seen"], "2026-12-30")
        self.assertEqual(prior["last_seen"], "2026-12-31")
        self.assertEqual(prior["story_ids"], ["a", "b"])
        self.assertEqual(prior["published_at"], first.model_dump(mode="json")["published_at"])
        self.assertEqual(current["related"], [{"id":"a", "entities":["Nvidia"]}])
        self.assertEqual(prior["related"], [])

    def test_generic_topics_and_shared_secondary_source_do_not_merge_or_link(self):
        extra = Source(name="Background", url="https://example.org/ai-background", kind="reporting")
        a = event("a", "AI models reshape the education industry", 29, other_sources=[extra])
        b = event("b", "AI models reshape the finance industry", 30, other_sources=[extra])
        c = event("c", "AI models reshape the finance industry", 31, other_sources=[extra])
        update_story_memory(edition(30, [a, b]), self.path)
        result = update_story_memory(edition(31, [c]), self.path)
        self.assertEqual(len(result["stories"]), 3)
        self.assertTrue(all(not row["entities"] and not row["related"] for row in result["stories"]))

    def test_later_rounds_remain_distinct_and_form_company_timeline(self):
        a = event("a", "AlphaSphere raises $5 million in seed funding for AI agents", 28,
                  category="global_business")
        b = event("b", "AlphaSphere launches new AI tool", 30, category="global_business")
        c = event("c", "AlphaSphere raises $25 million in Series A for AI agents", 31,
                  category="global_business")
        update_story_memory(edition(29, [a]), self.path)
        result = update_story_memory(edition(31, [b, c]), self.path)
        new, middle, old = result["stories"]
        self.assertEqual([row["id"] for row in result["stories"]], ["c", "b", "a"])
        self.assertEqual(new["entities"], ["AlphaSphere"])
        self.assertEqual(new["related"], [{"id":"b", "entities":["AlphaSphere"]},
                                           {"id":"a", "entities":["AlphaSphere"]}])
        self.assertEqual(middle["related"], [{"id":"a", "entities":["AlphaSphere"]}])
        self.assertEqual(old["related"], [])

    def test_rumour_and_follow_up_keep_distinct_evidence_and_status(self):
        a = event("a", "OpenAI reportedly in talks with Nvidia", 28, status="developing")
        b = event("b", "OpenAI confirms deal with Nvidia", 31)
        update_story_memory(edition(28, [a]), self.path)
        result = update_story_memory(edition(31, [b]), self.path)
        latest, rumor = result["stories"]
        self.assertEqual(rumor["status"], "developing")
        self.assertEqual(latest["status"], "confirmed")
        self.assertEqual(latest["related"], [{"id":"a", "entities":["Nvidia","OpenAI"]}])
        self.assertNotEqual(latest["sources"], rumor["sources"])

    def test_same_source_status_update_retains_previous_classification(self):
        a = event("a", "Google reportedly considers an acquisition", 28, status="developing")
        updated = a.model_copy(update={"headline":"Google confirms an acquisition", "status":"confirmed"})
        update_story_memory(edition(28, [a]), self.path)
        result = update_story_memory(edition(29, [updated]), self.path)
        self.assertEqual(len(result["stories"]), 1)
        latest = result["stories"][0]
        self.assertEqual(latest["status"], "confirmed")
        self.assertEqual(latest["revisions"][0]["status"], "developing")
        self.assertEqual(latest["revisions"][0]["headline"], a.headline)
        self.assertEqual(latest["revisions"][0]["last_seen"], "2026-12-28")

    def test_skip_reference_facts_and_composite_watchlists_but_keep_dated_watch_news(self):
        fact = event("f", "Rolex fact", 29, category="watches", coverage="evergreen")
        watchlist = event("w", "5 recently funded AI startups to explore", 29,
                          category="global_business", feature="funding_watch")
        news = event("n", "Rolex introduces a new collection", 29, category="watches")
        result = update_story_memory(edition(30, [fact, watchlist, news]), self.path)
        self.assertEqual([row["id"] for row in result["stories"]], ["n"])

    def test_historic_replay_does_not_erase_new_observation(self):
        old = event("a", "Anthropic makes its original announcement", 28)
        new = old.model_copy(update={"headline":"Anthropic updates its announcement"})
        update_story_memory(edition(31, [new]), self.path)
        result = update_story_memory(edition(29, [old]), self.path)
        self.assertEqual(result["stories"][0]["headline"], new.headline)
        self.assertEqual(result["first_edition"], "2026-12-29")
        self.assertEqual(result["last_edition"], "2026-12-31")
        self.assertEqual(result["stories"][0]["first_seen"], "2026-12-29")
        self.assertEqual(result["stories"][0]["last_seen"], "2026-12-31")

    def test_query_identity_is_preserved_and_arxiv_revisions_are_deduped(self):
        a = event("a", "Paper on model architectures", 28, url="https://arxiv.org/abs/2612.12345v1")
        b = event("b", a.headline, 28, url="https://arxiv.org/abs/2612.12345v2")
        x = event("x", "Publisher post 1", 29, url="https://example.org/article?id=1")
        y = event("y", "Publisher post 2", 31, url="https://example.org/article?id=2")
        update_story_memory(edition(29, [a, x]), self.path)
        result = update_story_memory(edition(31, [b, y]), self.path)
        self.assertEqual(len(result["stories"]), 3)
        self.assertEqual(result["stories"][-1]["story_ids"], ["a", "b"])

    def test_archive_damage_does_not_silently_destroy_history(self):
        self.path.write_text('{"schema_version":2,"stories":[]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            update_story_memory(edition(31, []), self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), '{"schema_version":2,"stories":[]}')


if __name__ == "__main__":
    unittest.main()
