import unittest
from datetime import datetime, timedelta, timezone
from collections import Counter
from src.coverage import expanded_digest
from src.models import Article, Story, Source
from src.generate import generate_newsletter
from src.watch_facts import watch_facts

NOW = datetime(2026,12,31,12,tzinfo=timezone.utc)
def candidate(i, category, age=4):
    titles={
        "global_tech": f"AI model benchmark for technology project {i}",
        "global_business": f"AI investment funding for business venture {i}",
        "india": f"Indian AI startup research project {i}",
        "watches": f"New watch launch brand collection {i}",
    }
    title = titles[category] + f" distinct entity-{i}-{category}"
    return Article(id=f"{category}-{i}",title=title,
        evidence=title+" The source describes the development and relevant industry context in detail.",
        source=Source(name="Fixture",url=f"https://example.org/{category}/{i}",kind="reporting"),
        published_at=NOW-timedelta(hours=age),categories=[category])

class CoverageTests(unittest.TestCase):
    def test_sparse_desks_expand_without_email_filler(self):
        # Distinct topical publishers and headlines: no fabricated public fixture is deployed.
        arts=[]
        topics={
          "global_tech": ["Hydra model compression","Lyra speech recognition","Orion image segmentation","Pegasus robot mapping","Atlas database inference","Nova language translation","Zephyr model evaluation","Cetus reasoning benchmarks","Cygnus distributed training","Aurora privacy methods"],
          "global_business": ["Acme funding round","Borealis strategic partnership","Cobalt earnings report","Dynamo company acquisition","Elm startup investment","Fjord data center contracts","Grove chip market revenue","Harbor funding valuation","Ivory software pricing","Juniper IPO strategy"],
          "india": ["Indian healthcare adoption","Bengaluru robotics research","Delhi policy regulations","Mumbai fintech automation","Hyderabad chip manufacturing","Pune startup funding","Chennai model development","Noida coding framework","Gurugram education technology","Sarvam language interfaces"]
        }
        for cat, names in topics.items():
            for i, topic in enumerate(names):
                a=candidate(i,cat,age=6 if i<4 else 100)
                a.title=topic+" AI developments"
                a.evidence=a.title+". The source provides context and information about the development."
                arts.append(a)
        first=arts[0]
        seed=Story(id=first.id, headline=first.title,summary=first.evidence,why_it_matters="Editorial coverage",
                   category="global_tech",status="confirmed",score=96,published_at=first.published_at,
                   sources=[first.source],impact_tags=["developers"])
        result=expanded_digest("2026-12-31",NOW,[seed],arts)
        counts=Counter(s.category for s in result.stories)
        self.assertEqual(counts["watches"],10)
        self.assertEqual(counts["global_tech"],10)
        self.assertEqual(counts["global_business"],10)
        self.assertEqual(counts["india"],10)
        self.assertEqual(len(result.email_stories()),1)
        self.assertEqual(result.email_stories()[0].id,seed.id)
        self.assertEqual(len(set(s.id for s in result.stories)),40)
        self.assertTrue(any(s.coverage=="additional" and (NOW-s.published_at).total_seconds()>72*3600 for s in result.stories))
        self.assertTrue(all(s.coverage=="evergreen" for s in result.stories if s.category=="watches"))
        html,plain=generate_newsletter(result)
        self.assertNotIn("Wikipedia",html)
        self.assertEqual(plain.count("Why it matters:"),1)

    def test_no_unknown_source_or_invented_news_when_empty(self):
        result=expanded_digest("2026-12-31",NOW,[],[],facts_fn=lambda *a,**k: [])
        self.assertEqual(result.stories,[])
        self.assertEqual(result.status,"empty")
        self.assertEqual(result.email_stories(),[])

if __name__=="__main__":
    unittest.main()