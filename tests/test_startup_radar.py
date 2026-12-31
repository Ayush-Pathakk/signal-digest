import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.models import Article, Digest, Source, Story
from src.startup_radar import update_startup_radar

NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


def article(title, suffix, evidence="The AI startup announced the financing.", category="global_business", published=NOW, kind="reporting"):
    return Article(id=suffix, title=title, evidence=evidence,
                   source=Source(name="Funding source", url="https://example.org/" + suffix, kind=kind),
                   published_at=published, categories=[category])


def digest(stories=(), now=NOW):
    return Digest(edition=now.date().isoformat(), generated_at=now, status="partial",
                  stories=list(stories))


def watch(summary, sources, status="confirmed"):
    return Story(id="watch", headline="Recently funded AI companies to explore", summary=summary,
                 why_it_matters="Research official careers pages.", category="global_business",
                 status=status, score=67, published_at=NOW, sources=sources,
                 coverage="additional", feature="funding_watch")


class StartupRadarTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "startup-radar.json"

    def test_current_digest_five_exact_source_backed_company_records(self):
        path = Path(__file__).resolve().parents[1] / "web" / "public" / "digest.json"
        current = Digest.model_validate_json(path.read_text(encoding="utf-8"))
        # This test is also useful on a fresh checkout, after the daily digest changes.
        # Check the historical seed when present; otherwise watchlist behavior is
        # covered by the fully specified synthetic fixture below.
        if current.edition != "2026-12-31":
            self.skipTest("Historical starting snapshot no longer current")
        radar = update_startup_radar(current, self.path)
        by_name = {row["name"]: row for row in radar["companies"]}
        for name, amount, source_host in [
            ("Vocals", "\u20ac1.3 million", "eu-startups.com"),
            ("Desert Ant Labs", "\u20ac21M", "tech.eu"),
            ("XIOS/3", "\u20ac12M", "tech.eu"),
            ("Crux", "$100M", "techcrunch.com"),
            ("Freebuff", "$15M", "techcrunch.com"),
        ]:
            self.assertEqual(by_name[name]["events"][0]["amount"], amount)
            self.assertIn(source_host, by_name[name]["events"][0]["sources"][0]["url"])
        self.assertEqual(by_name["Crux"]["events"][0]["round"], "Series C")
        self.assertNotIn("Indian AI", by_name)
        self.assertTrue(all(row["hiring_status"] == "not_verified" for row in radar["companies"]))

    def test_watchlist_requires_matched_company_source_and_valid_reported_date(self):
        sources = [
            Source(name="Alpha \u2014 Source A", url="https://example.org/alpha", kind="reporting"),
            Source(name="Beta - Source B", url="https://example.org/beta", kind="reporting"),
            Source(name="Delta \u2013 Source D", url="https://example.org/delta", kind="reporting"),
            Source(name="Gamma - Source C", url="https://example.org/gamma", kind="social"),
        ]
        card = watch("Alpha: $10M / Seed (reported 2026-12-30); Beta: \u20ac20M (reported 2026-99-99); "
                     "Delta: \u20ac30M (reported 2026-12-28); Gamma: $1M (reported 2026-12-29); "
                     "Unmatched: $100M (reported 2026-12-31). Recent published funding announcements.", sources)
        radar = update_startup_radar(digest([card]), self.path)
        self.assertEqual({c["name"] for c in radar["companies"]}, {"Alpha", "Delta"})
        self.assertIn("not proof of hiring", radar["disclaimer"])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), radar)

    def test_raw_candidates_reject_uncertain_aggregate_incumbent_valuation_and_social(self):
        items = [
            article("Alpha raises $5M in seed funding for AI agents", "alpha"),
            article("Beta reportedly seeks to raise $5M for AI robots", "rumor"),
            article("Indian AI raised $1.7 billion in 2026", "aggregate"),
            article("Venture capital fund raises $20M for AI startups", "fund"),
            article("Google raises $10M for AI", "incumbent"),
            article("Gamma raises its valuation to $10M as AI grows", "valuation"),
            article("Delta raises concerns over $20 million of AI investment", "concerns"),
            article("Echo raises $5M for AI agents", "social", kind="social"),
            article("NoAI raises $5M to build furniture", "furniture", evidence="A startup that makes furniture."),
            article("Zeta raises $20 million for the seed fund of AI startups", "fund2"),
            article("Eta has raised $935M in less than 5 months as AI demand rises", "cumulative"),
            article("Mumbai-based AI startup Kappa secures INR 30 crore in Series A", "kappa", category="india"),
        ]
        radar = update_startup_radar(digest(), self.path, items)
        by_name = {c["name"]: c for c in radar["companies"]}
        self.assertEqual(set(by_name), {"Alpha", "Kappa"})
        self.assertEqual(by_name["Alpha"]["events"][0]["round"].casefold(), "seed")
        self.assertEqual(by_name["Kappa"]["region"], "india")
        self.assertEqual(by_name["Kappa"]["events"][0]["amount"], "INR 30 crore")
        self.assertEqual(by_name["Kappa"]["events"][0]["round"].casefold(), "series a")

    def test_round_source_evidence_requires_named_company_and_same_amount(self):
        items = [
            article("Alpha raises \u20ac1.3 million to build an AI assistant", "alpha",
                    evidence="Alpha, a startup, has raised \u20ac1.3 million in a pre-Seed funding round."),
            article("Beta raises $20M for AI", "beta",
                    evidence="Other Company has raised $20M in seed funding. Beta has raised $20M."),
            article("Delta raises $10M for AI", "delta",
                    evidence="Delta raised $2M in seed funding two years ago."),
        ]
        radar=update_startup_radar(digest(), self.path, items)
        result={c["name"]:c["events"][0]["round"] for c in radar["companies"]}
        self.assertEqual(result, {"Alpha":"pre-Seed","Beta":None,"Delta":None})

    def test_durable_merge_new_round_and_empty_day(self):
        first = article("Alpha raises $5 million in seed funding for AI agents", "first")
        radar = update_startup_radar(digest(), self.path, [first])
        self.assertEqual(len(radar["companies"]), 1)
        event_id = radar["companies"][0]["events"][0]["id"]
        next_day = NOW + timedelta(days=1)
        same = article("Alpha secures $5M in seed funding for AI", "second", published=next_day)
        repeated = first.model_copy(update={"source": Source(name="Funding source", url=first.source.url+"?utm_source=rss", kind="reporting")})
        radar = update_startup_radar(digest(now=next_day), self.path, [same, repeated])
        company = radar["companies"][0]
        self.assertEqual(company["first_seen"], "2026-12-31")
        self.assertEqual(company["last_seen"], "2027-01-01")
        self.assertEqual(len(company["events"]), 1)
        self.assertEqual(company["events"][0]["id"], event_id)
        self.assertEqual(len(company["events"][0]["sources"]), 2)
        later = next_day + timedelta(days=12)
        new = article("Alpha raises $12M in Series A for AI", "later", published=later)
        radar = update_startup_radar(digest(now=later), self.path, [new])
        self.assertEqual(len(radar["companies"]), 1)
        self.assertEqual(len(radar["companies"][0]["events"]), 2)
        self.assertEqual(radar["companies"][0]["events"][0]["amount"], "$12M")
        final = update_startup_radar(digest(now=later+timedelta(days=1)), self.path)
        self.assertEqual(final["companies"], radar["companies"])
        self.assertEqual(final["coverage_start"], "2026-12-31")

    def test_invalid_archive_not_overwritten(self):
        self.path.write_text("not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            update_startup_radar(digest(), self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "not json")


if __name__ == "__main__":
    unittest.main()
