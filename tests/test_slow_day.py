import unittest
from datetime import datetime,timezone,timedelta
from src.models import Article,Source
from src.slow_day import research_features,funding_candidate,funding_watchlist
from src.coverage import expanded_digest,source_card
from src.filter import verified_fallback

NOW=datetime(2026,12,31,12,tzinfo=timezone.utc)
def article(id,title,evidence,category="global_business",kind="reporting",source="TechCrunch Fundraising",url=None,age=12):
    return Article(id=id,title=title,evidence=evidence,source=Source(name=source,url=url or f"https://example.org/{id}",kind=kind),published_at=NOW-timedelta(hours=age),categories=[category])

class SlowDayTests(unittest.TestCase):
    def test_arxiv_preprint_uses_actual_abstract_and_dedups_versions(self):
        a=article("a","Model compression for efficient inference","We propose a compression method for model inference with a detailed evaluation methodology.",category="global_tech",kind="primary",source="arXiv",url="https://arxiv.org/abs/2612.12345v1")
        b=a.model_copy(update={"id":"b","source":Source(name="arXiv",url="https://arxiv.org/abs/2612.12345v2",kind="primary")})
        items=research_features([a,b],NOW)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0].feature,"research_paper")
        self.assertIn("Preprint",items[0].summary)
        self.assertIn("We propose a compression",items[0].summary)

    def test_funding_watchlist_five_verified_unique_and_no_speculation(self):
        good=[article(str(i),f"{name} raises $15 million in seed funding for AI agents",f"{name} is an AI startup that raised the funding round today.") for i,name in enumerate(["Alpha","Beta","Gamma","Delta","Epsilon"])]
        bad=[
            article("p","Zeta reportedly aims to raise $30 million","An AI startup is still in talks."),
            article("q","VC fund raises $100 million for AI startups","VC fund closes a fund."),
            article("r","Founders raise $20M for AI robots","Unnamed founders raised money."),
            article("agg","Indian AI Raised $1.7 Bn in 2026","Indian AI startups collectively raised funding over the year."),
        ]
        self.assertTrue(all(funding_candidate(a,NOW) is None for a in bad))
        watch=funding_watchlist(good+bad+[good[0]],NOW)
        self.assertTrue(watch.headline.startswith("5 "))
        self.assertEqual(len(watch.sources),5)
        self.assertIn("not evidence of open jobs",watch.why_it_matters)
        self.assertEqual(watch.feature,"funding_watch")

    def test_cumulative_funding_never_becomes_a_watchlist_round(self):
        aggregate=article("cumulative","Antares Nuclear has raised $935M in less than 5 months as AI demand rises","Two financing rounds contributed to this total.")
        good=article("round","Alpha raises $465M in Series D for AI infrastructure","Alpha announced a new financing round.")
        self.assertIsNone(funding_candidate(aggregate,NOW))
        watch=funding_watchlist([aggregate,good],NOW)
        self.assertIn("$465M",watch.summary)
        self.assertNotIn("$935M",watch.summary)
        self.assertEqual(len(watch.sources),1)

    def test_policy_fallback_does_not_misread_raise_act_as_funding(self):
        a=article("policy","AI companies will be regulated under New York's RAISE Act",
                  "The RAISE Act regulates AI companies and sets new reporting requirements in New York.")
        items=verified_fallback([a],"global_business",NOW)
        self.assertEqual(len(items),1)
        self.assertIn("rules or constraints",items[0].why_it_matters)
        self.assertNotIn("financing",items[0].why_it_matters)

    def test_slow_day_features_not_email(self):
        a=article("a","Agent routing architecture","We introduce a new AI architecture for routing tools to agents and evaluate the approach.",category="global_tech",kind="primary",source="arXiv",url="https://arxiv.org/abs/2612.12345")
        items=expanded_digest("2026-12-31",NOW,[],[a],facts_fn=lambda *args,**kw: [])
        self.assertTrue(any(s.feature=="research_paper" for s in items.stories))
        self.assertEqual(items.email_stories(),[])

    def test_investment_rumor_is_developing_only_with_named_reporting(self):
        a=article("r","AI company reportedly in talks to raise $50 million","TechCrunch reports that the company is discussing a financing round, but no deal is confirmed.",source="TechCrunch Fundraising")
        s=source_card(a,"global_business",NOW)
        self.assertIsNotNone(s)
        self.assertEqual(s.status,"developing")
        self.assertEqual(s.feature,"developing")
        a.source.name="Anonymous social account"
        self.assertIsNone(source_card(a,"global_business",NOW))
if __name__=="__main__":unittest.main()
