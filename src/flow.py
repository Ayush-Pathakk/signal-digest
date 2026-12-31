from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.config import CATEGORIES
from time import monotonic
from src.health import record
from src.coverage import expanded_digest
from src.fetch import fetch_all
from src.agents import scout, editor
from src.filter import merge_stories
from src.db import recent, was_covered

IST = ZoneInfo("Asia/Kolkata")

def make_flow(conn, now=None, fetcher=fetch_all, scout_fn=scout, editor_fn=editor, facts_fn=None, on_articles=None):
    from crewai.flow.flow import Flow, start, listen

    now = now or datetime.now(timezone.utc)
    edition = now.astimezone(IST).date().isoformat()
    previous = recent(conn, edition)

    class NewsroomFlow(Flow):
        @start()
        def collect(self):
            started = monotonic()
            articles, available, total = fetcher(now)
            record("stages", "collect", seconds=round(monotonic()-started,2), records=len(articles), available=available, total=total)
            if on_articles is not None:
                on_articles(articles)
            print(f"[newsroom] {len(articles)} recent source records; {available}/{total} feeds available")
            return articles, available, total

        @listen(collect)
        def scout_parallel(self, fetched):
            articles, available, total = fetched
            started = monotonic()
            with ThreadPoolExecutor(max_workers=4) as pool:
                jobs = [pool.submit(scout_fn, articles, category, now) for category in CATEGORIES]
                results = [job.result() for job in jobs]
            candidates = merge_stories([s for stories, _ in results for s in stories])
            fresh = [s for s in candidates if not was_covered(s, previous)]
            healthy = available == total and all(ok for _, ok in results)
            record("stages", "scout", seconds=round(monotonic()-started,2), candidates=len(candidates), fresh=len(fresh), healthy=healthy)
            return fresh, articles, healthy

        @listen(scout_parallel)
        def curate(self, result):
            stories, articles, healthy = result
            started = monotonic()
            selected, editor_ok = editor_fn(stories, articles)
            digest = expanded_digest(edition, now, selected, articles, previous, healthy and editor_ok, facts_fn=facts_fn)
            record("stages", "curate", seconds=round(monotonic()-started,2), selected=len(selected), published=len(digest.stories), editor_ok=editor_ok)
            return digest

    return NewsroomFlow(tracing=False)