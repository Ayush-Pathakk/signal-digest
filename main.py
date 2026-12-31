import argparse
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from src.config import DIGEST_PATH, DB_PATH
from src.db import init_db, save_edition, mail_sent, mark_mailed
from src.flow import make_flow
from src.generate import generate_newsletter
from src.mailer import send_newsletter
from src.models import Digest
from src.story_memory import update_story_memory
from src.startup_radar import update_startup_radar

def read_digest(path):
    try:
        return Digest.model_validate_json(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

def write_digest(path, digest):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(digest.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(path)

def main():
    parser = argparse.ArgumentParser(description="Signal Digest daily newsroom")
    parser.add_argument("--email", action="store_true", help="Send today's edition once")
    parser.add_argument("--refresh", action="store_true", help="Rebuild today's snapshot")
    parser.add_argument("--output", type=Path, default=DIGEST_PATH)
    parser.add_argument("--database", type=Path, default=DB_PATH)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()

    conn = init_db(args.database)
    try:
        existing = read_digest(args.output)
        articles = []
        if args.email and existing and existing.edition == today and mail_sent(conn, today) and not args.refresh:
            print("[newsroom] Today's edition was already mailed")
            return 0
        if existing and existing.edition == today and not args.refresh:
            digest = existing
            print("[newsroom] Using today's saved edition")
        else:
            digest = make_flow(conn, now, on_articles=articles.extend).kickoff()
            if not isinstance(digest, Digest):
                raise RuntimeError("CrewAI Flow did not return a digest")
        write_digest(args.output, digest)
        save_edition(conn, digest)
        intelligence_error = False
        try:
            memory = update_story_memory(digest, args.output.with_name("story-memory.json"))
            print(f"[intelligence] {len(memory['stories'])} archived reports")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            intelligence_error = True
            print(f"[intelligence] Story Memory update failed: {type(exc).__name__}")
        try:
            radar = update_startup_radar(digest, args.output.with_name("startup-radar.json"), articles)
            print(f"[intelligence] {len(radar['companies'])} tracked startups")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            intelligence_error = True
            print(f"[intelligence] Startup Radar update failed: {type(exc).__name__}")
        print(f"[newsroom] {digest.edition}: {len(digest.stories)} stories, {digest.status}")
        if args.email and not mail_sent(conn, today):
            html, plain = generate_newsletter(digest)
            if not send_newsletter(html, plain, f"Signal Digest — {today}"):
                return 2
            mark_mailed(conn, today)
        return 3 if intelligence_error else 0
    finally:
        conn.close()

if __name__ == "__main__":
    raise SystemExit(main())