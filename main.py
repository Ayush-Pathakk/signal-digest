import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

from src.config import DIGEST_PATH, DB_PATH
from src.db import init_db, save_edition, mail_sent
from src.flow import make_flow
from src.models import Digest
from src.story_memory import update_story_memory
from src.startup_radar import update_startup_radar
from src.quality import publication_issues
from src.health import start_run, record, finish, set_delivery
from src.archive_index import write_index
from src.delivery import reserve_email, send_reserved, delivery_state


def read_digest(path):
    try:
        return Digest.model_validate_json(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def publish_snapshot(path, digest, articles):
    """Stage every public file before replacing any; Git commits the bundle."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix=".staging-") as tmp:
        staged=Path(tmp)
        for name in ("story-memory.json","startup-radar.json"):
            if (path.parent/name).exists():
                shutil.copy2(path.parent/name,staged/name)
        memory=update_story_memory(digest,staged/"story-memory.json")
        radar=update_startup_radar(digest,staged/"startup-radar.json",articles)
        write_index(staged/"intelligence-index.json",digest,memory,radar)
        (staged/path.name).write_text(digest.model_dump_json(indent=2),encoding="utf-8")
        for name in ("story-memory.json","startup-radar.json","intelligence-index.json",path.name):
            (staged/name).replace(path.parent/name)
    return memory,radar


def main():
    parser=argparse.ArgumentParser(description="Signal Digest daily newsroom")
    parser.add_argument("--email",action="store_true",help="Send once from this database; for production use durable CI reservation")
    parser.add_argument("--refresh",action="store_true",help="Rebuild today's snapshot")
    parser.add_argument("--output",type=Path,default=DIGEST_PATH)
    parser.add_argument("--database",type=Path,default=DB_PATH)
    args=parser.parse_args()
    now=datetime.now(timezone.utc)
    today=now.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
    conn=init_db(args.database)
    health=args.output.with_name("health.json")
    existing=read_digest(args.output)
    articles=[]
    cached=existing is not None and existing.edition==today and not args.refresh
    start_run(today,"cached" if cached else "fresh")
    try:
        if args.email and existing and existing.edition==today and mail_sent(conn,today) and not args.refresh:
            print("[newsroom] Today's edition was already mailed")
            return 0
        if cached:
            digest=existing
            print("[newsroom] Using today's saved edition")
        else:
            digest=make_flow(conn,now,on_articles=articles.extend).kickoff()
            if not isinstance(digest,Digest):
                raise RuntimeError("CrewAI Flow did not return a digest")
        issues=publication_issues(digest,articles)
        if issues:
            print("[newsroom] Publication blocked:",", ".join(issues))
            finish(health,"failed",existing,issues)
            return 4
        stage=monotonic()
        memory,radar=publish_snapshot(args.output,digest,articles)
        save_edition(conn,digest)
        record("stages","publish",seconds=round(monotonic()-stage,2),archived=len(memory["stories"]),startups=len(radar["companies"]),quality_gate="passed")
        finish(health,"healthy" if digest.status=="complete" else "degraded",digest)
        print(f"[newsroom] {digest.edition}: {len(digest.stories)} stories, {digest.status}")
        if args.email and not mail_sent(conn,today):
            if not digest.email_stories():
                set_delivery(health,"no_editorial_news")
                return 0
            token="local-"+uuid4().hex
            if not reserve_email(conn,digest,token):
                set_delivery(health,delivery_state(conn,today))
                print("[mail] Prior attempt exists; no duplicate send")
                return 0
            sent=send_reserved(conn,digest,token)
            set_delivery(health,delivery_state(conn,today))
            if not sent:
                return 2
        return 0
    except Exception as exc:
        # Keep existing edition if collection, validation or staging failed. Do
        # not log exception bodies, which can contain provider secrets.
        print(f"[newsroom] failed: {type(exc).__name__}")
        finish(health,"failed",read_digest(args.output),[type(exc).__name__])
        return 3
    finally:
        conn.close()


if __name__=="__main__":
    raise SystemExit(main())
