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

    def test_composite_watchlist_cannot_create_events_without_raw_evidence(self):
        source=Source(name="Antares Nuclear — Source A",url="https://example.org/antares",kind="reporting")
        card=watch("Antares Nuclear: $935M (reported 2026-12-14). Recent published funding announcements.",[source])
        raw=article("Antares Nuclear has raised $935M in less than 5 months as AI demand rises","antares",
                    evidence="AI power demand and two financing rounds.")
        self.assertEqual(update_startup_radar(digest([card]),self.path,[raw])["companies"],[])
        self.assertEqual(update_startup_radar(digest([card]),self.path)["companies"],[])
        direct=article("Alpha raises $465M in Series D for AI infrastructure","series-d")
        radar=update_startup_radar(digest([card]),self.path,[raw,direct])
        self.assertEqual(len(radar["companies"]),1)
        event=radar["companies"][0]["events"][0]
        self.assertEqual((event["amount"],event["round"]),("$465M","Series D"))
        self.assertEqual(update_startup_radar(digest([card]),self.path)["companies"],radar["companies"])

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
