import unittest
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from src.watch_facts import FACTS, watch_facts


class WatchFactsTests(unittest.TestCase):
    NOW = datetime(2026, 12, 31, 8, 0, tzinfo=timezone.utc)

    def test_default_ten_distinct_facts(self):
        cards = watch_facts(self.NOW)
        self.assertEqual(len(cards), 10)
        self.assertEqual(len({card.id for card in cards}), 10)
        self.assertEqual(len({card.headline for card in cards}), 10)
        for card in cards:
            self.assertEqual(card.category, "watches")
            self.assertEqual(card.status, "confirmed")
            self.assertEqual(card.coverage, "evergreen")
            self.assertEqual(card.score, 50)
            self.assertEqual(card.published_at, self.NOW)
            self.assertEqual(card.impact_tags, [])
            self.assertEqual(len(card.sources), 1)
            self.assertEqual(card.sources[0].kind, "reference")
            self.assertEqual(urlsplit(card.sources[0].url).hostname, "en.wikipedia.org")
            self.assertTrue(urlsplit(card.sources[0].url).path.startswith("/wiki/"))

    def test_deterministic_and_rotates_daily(self):
        first = watch_facts(self.NOW)
        same_day = watch_facts(self.NOW + timedelta(hours=1))
        following_day = watch_facts(self.NOW + timedelta(days=1))
        self.assertEqual([c.id for c in first], [c.id for c in same_day])
        self.assertFalse({c.id for c in first} & {c.id for c in following_day})

    def test_ist_date_boundary(self):
        before = datetime(2026, 12, 31, 18, 29, tzinfo=timezone.utc)
        after = before + timedelta(minutes=1)
        self.assertNotEqual([c.id for c in watch_facts(before)], [c.id for c in watch_facts(after)])

    def test_exclude_and_limit(self):
        first = watch_facts(self.NOW)
        excluded = {c.id for c in first}
        following = watch_facts(self.NOW, limit=10, exclude_ids=excluded)
        self.assertEqual(len(following), 10)
        self.assertFalse(excluded & {c.id for c in following})
        self.assertEqual(watch_facts(self.NOW, limit=0), [])
        self.assertEqual(watch_facts(self.NOW, limit=-1), [])

    def test_complete_catalog(self):
        self.assertTrue(15 <= len(FACTS) <= 25)
        all_cards = watch_facts(self.NOW, limit=100)
        self.assertEqual(len(all_cards), len(FACTS))
        self.assertEqual(len({c.id for c in all_cards}), len(FACTS))
        self.assertEqual(len({c.sources[0].url for c in all_cards}), len(FACTS))
        self.assertEqual(watch_facts(self.NOW, exclude_ids=[c.id for c in all_cards]), [])

    def test_naive_datetime_rejected(self):
        with self.assertRaises(ValueError):
            watch_facts(datetime(2026, 12, 31, 9, 0))


if __name__ == "__main__":
    unittest.main()
