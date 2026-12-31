import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx
from src.archive_index import write_index
from src.db import init_db,mail_sent
from src.delivery import reserve_email,send_reserved,delivery_state
from src.fetch import fetch_one
from src.filter import same_event,story_from_item
from src.models import ScoutItem
from src.health import start_run,record,finish
from src.models import Article,Digest,Source,Story
from src.quality import claim_issues,publication_issues
from src.sources import Feed
from main import main,publish_snapshot

NOW=datetime.now(timezone.utc)
TODAY=NOW.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
SOURCE=Source(name="Fixture publisher",url="https://example.org/funding",kind="reporting")
def story(**overrides):
    data=dict(id="fixture",headline="Example AI startup raises $10 million",summary="The startup raised $10 million.",
              why_it_matters="Capital could support growth.",category="global_business",status="confirmed",
              score=85,published_at=NOW-timedelta(hours=2),sources=[SOURCE])
    data.update(overrides)
    return Story(**data)
def edition(stories=None,**kw):
    data=dict(edition=TODAY,status="partial",generated_at=NOW,stories=[story()] if stories is None else stories)
    data.update(kw)
    return Digest(**data)

class FactualityBenchmark(unittest.TestCase):
    def test_adversarial_claim_regression_set(self):
        # Fixed synthetic contrast pairs; not a human-labelled accuracy score for live news.
        cases=[
            ("OpenAI raises $10 million","OpenAI raised $10M.",True),
            ("OpenAI raises $10 million","OpenAI raised $10 billion.",False),
            ("OpenAI raises $10 million","OpenAI raised EUR 10 million.",False),
            ("OpenAI raises EUR 10 million","OpenAI raised EUR 10M.",True),
            ("OpenAI reports 20 percent growth","OpenAI reports 20% growth.",True),
            ("OpenAI reports 20 percent growth","OpenAI added 20 million.",False),
            ("OpenAI says 20 million users","OpenAI says 20 billion users.",False),
            ("OpenAI may launch its model","OpenAI may launch a model.",True),
            ("OpenAI may launch its model","OpenAI launched its model.",False),
            ("OpenAI reportedly buys a startup","OpenAI reportedly bought a startup.",True),
            ("OpenAI reportedly buys a startup","OpenAI bought a startup.",False),
            ("OpenAI denies acquiring a startup","OpenAI acquired a startup.",False),
            ("OpenAI denies acquiring a startup","OpenAI denied acquiring a startup.",True),
            ("OpenAI releases its API","OpenAI released its API.",True),
            ("OpenAI releases its API","OpenAI and DeepMind released an API.",False),
            ("OpenAI announces a model","OpenAI released an LLM.",True),
            ("OpenAI reports 32 parameters","OpenAI reports 32 tokens.",False),
            ("OpenAI reports 200 milliseconds","OpenAI reports 200 seconds.",False),
            ("OpenAI reports 200 milliseconds","OpenAI reports 200 milliseconds.",True),
            ("Google DeepMind announces a model","Google DeepMind announced a model.",True),
            ("OpenAI reports three times the performance","OpenAI reports ten times the performance.",False),
            ("OpenAI reports three times the performance","OpenAI reports 3 times the performance.",True),
        ]
        for title,summary,expected in cases:
            with self.subTest(title=title,summary=summary):
                self.assertEqual(not claim_issues(summary,"Developer context.",title,title),expected)
    def test_different_funding_amounts_are_distinct_events(self):
        self.assertFalse(same_event("Example AI startup raises $10 million in Series A funding",
                                    "Example AI startup raises $20 million in Series A funding"))
        self.assertFalse(same_event("Example AI raises USD 10 million","Example AI raises EUR 10 million"))
        self.assertFalse(same_event("Example AI raises $10 million","Example AI raises EUR 10 million"))

    def test_projection_in_summary_stays_developing_and_anchor_saved(self):
        article=Article(id="p",title="OpenAI announces AI model",evidence="OpenAI expects 20 percent growth with this AI model.",
                        source=SOURCE,published_at=NOW-timedelta(hours=1),categories=["global_tech"])
        item=ScoutItem(id="p",impact=26,novelty=18,relevance=19,
                       summary="OpenAI is projected to see 20 percent growth with this AI model.",
                       why_it_matters="Developers can compare the release.",
                       anchor="OpenAI expects 20 percent growth",developing=False)
        s=story_from_item(item,article,"global_tech",NOW)
        self.assertIsNotNone(s)
        self.assertEqual(s.status,"developing")
        self.assertEqual(s.evidence_anchor,item.anchor)

class PublicationTests(unittest.TestCase):
    def test_reject_bad_email_ids_duplicate_and_future_dates(self):
        self.assertEqual(publication_issues(edition()),[])
        self.assertIn("invalid_email_shortlist",publication_issues(edition(email_story_ids=["fake"])))
        self.assertIn("duplicate_story_ids",publication_issues(edition([story(),story()])))
        self.assertIn("future_story",publication_issues(edition([story(published_at=NOW+timedelta(hours=1))])))
        self.assertIn("no_dated_reporting",publication_issues(edition([])))
        self.assertIn("edition_date_mismatch",publication_issues(edition(edition="2000-01-01")))
        fact=story(category="watches",coverage="evergreen")
        self.assertIn("no_dated_reporting",publication_issues(edition([fact])))
    def test_source_identity(self):
        a=Article(id="fixture",title="Example",evidence="Example source",source=Source(name="Other",url="https://example.net/wrong",kind="reporting"),published_at=NOW,categories=["global_business"])
        self.assertIn("source_identity_mismatch",publication_issues(edition(),[a]))
    def test_no_good_story_retains_last_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"digest.json"; old=edition(edition=(NOW-timedelta(days=1)).astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat())
            p.write_text(old.model_dump_json(),encoding="utf-8")
            original=p.read_bytes()
            with patch("sys.argv",["main.py","--output",str(p),"--database",str(Path(tmp)/"history.db")]),patch("main.make_flow") as flow:
                flow.return_value.kickoff.return_value=edition([])
                self.assertEqual(main(),4)
            self.assertEqual(p.read_bytes(),original)
            health=json.loads((p.parent/"health.json").read_text(encoding="utf-8"))
            self.assertEqual(health["status"],"failed")
            self.assertEqual(health["published_edition"],old.edition)
    def test_corrupt_archive_does_not_replace_last_good_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"digest.json"; p.write_text(edition().model_dump_json(),encoding="utf-8")
            original=p.read_bytes(); (p.parent/"story-memory.json").write_text("bad json")
            with self.assertRaises(ValueError):publish_snapshot(p,edition(),[])
            self.assertEqual(p.read_bytes(),original)
            self.assertFalse((p.parent/"intelligence-index.json").exists())
    def test_snapshot_writes_compact_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"digest.json"; memory,radar=publish_snapshot(p,edition(),[])
            index=json.loads((p.parent/"intelligence-index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["story_count"],len(memory["stories"]))
            self.assertEqual(index["company_count"],len(radar["companies"]))
            self.assertEqual(index["current_stories"]["fixture"]["memory_id"],memory["stories"][0]["memory_id"])

class DeliveryTests(unittest.TestCase):
    def test_send_once_and_do_not_reserve_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"history.db"; conn=init_db(path); d=edition()
            self.assertTrue(reserve_email(conn,d,"run-a"))
            conn.close(); conn=init_db(path)
            self.assertFalse(reserve_email(conn,d,"run-b"))
            calls=[]
            self.assertFalse(send_reserved(conn,d,"run-b",lambda *a:calls.append(a)))
            self.assertTrue(send_reserved(conn,d,"run-a",lambda *a:(calls.append(a) or True)))
            self.assertFalse(send_reserved(conn,d,"run-a",lambda *a:(calls.append(a) or True)))
            self.assertEqual(len(calls),1)
            self.assertTrue(mail_sent(conn,d.edition))
            conn.close()
    def test_ambiguous_smtp_attempt_never_auto_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"history.db"; conn=init_db(path); d=edition()
            self.assertTrue(reserve_email(conn,d,"one"))
            self.assertFalse(send_reserved(conn,d,"one",lambda *a:False))
            self.assertEqual(delivery_state(conn,d.edition),"uncertain")
            conn.close(); conn=init_db(path)
            self.assertFalse(reserve_email(conn,d,"two"))
            self.assertFalse(send_reserved(conn,d,"one",lambda *a:self.fail("SMTP retried")))
            conn.close()
    def test_no_editorial_news_never_reserves(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn=init_db(Path(tmp)/"history.db")
            self.assertFalse(reserve_email(conn,edition([story(coverage="additional")]),"x"))
            conn.close()

class ModelResilienceTests(unittest.TestCase):
    def test_provider_retry_is_bounded_and_telemetry_records_attempts(self):
        from src.agents import crew_task
        class EmptyLLMResponseError(Exception):
            pass
        start_run(TODAY)
        with patch("src.agents._crew_task",side_effect=[EmptyLLMResponseError(),"ok"]) as invoke,patch("src.agents.sleep") as pause:
            self.assertEqual(crew_task("Fixture","goal","instruction",object,"mock",1),"ok")
            self.assertEqual(invoke.call_count,2)
            pause.assert_called_once()
        with tempfile.TemporaryDirectory() as tmp:
            report=finish(Path(tmp)/"health.json","healthy",edition())
            self.assertEqual(report["model_calls"],2)
            self.assertEqual(report["model_failures"],1)
        with patch("src.agents._crew_task",side_effect=EmptyLLMResponseError()) as invoke,patch("src.agents.sleep"):
            with self.assertRaises(EmptyLLMResponseError):
                crew_task("Fixture","goal","instruction",object,"mock",1)
            self.assertEqual(invoke.call_count,2)

class SourceResilienceTests(unittest.TestCase):
    FEED=Feed("Fixture","https://example.org/rss",("example.org",),("global_business",))
    def test_retry_transient_and_record_bounded_health(self):
        requests=[]
        stamp=NOW.strftime("%a, %d %b %Y %H:%M:%S GMT")
        rss=f'<rss version="2.0"><channel><title>Fixture</title><item><title>Example AI raises new capital</title><link>https://example.org/one</link><pubDate>{stamp}</pubDate><description>Example AI funding report for testing.</description></item></channel></rss>'
        def handler(request):
            requests.append(str(request.url))
            return httpx.Response(503) if len(requests)==1 else httpx.Response(200,text=rss)
        def client(**kwargs):return httpx.Client(transport=httpx.MockTransport(handler),**kwargs)
        start_run(TODAY)
        rows,ok=fetch_one(self.FEED,NOW,client,lambda _:None)
        self.assertTrue(ok); self.assertEqual(len(rows),1);self.assertEqual(len(requests),2)
        with tempfile.TemporaryDirectory() as tmp:
            report=finish(Path(tmp)/"health.json","healthy",edition())
            self.assertEqual(report["feeds"]["Fixture"]["attempts"],2)
            self.assertEqual(report["available_sources"],1)
    def test_redirect_to_untrusted_domain_is_never_fetched(self):
        requests=[]
        def handler(request):
            requests.append(str(request.url))
            return httpx.Response(302,headers={"Location":"http://evil.example.net/secret"})
        def client(**kwargs):return httpx.Client(transport=httpx.MockTransport(handler),**kwargs)
        rows,ok=fetch_one(self.FEED,NOW,client,lambda _:None)
        self.assertFalse(ok);self.assertEqual(requests,["https://example.org/rss"])

if __name__=="__main__":
    unittest.main()
