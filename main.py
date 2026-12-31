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
        if args.email and existing and existing.edition == today and mail_sent(conn, today) and not args.refresh:
            print("[newsroom] Today's edition was already mailed")
            return 0
        if existing and existing.edition == today and not args.refresh:
            digest = existing
            print("[newsroom] Using today's saved edition")
        else:
            digest = make_flow(conn, now).kickoff()
            if not isinstance(digest, Digest):
                raise RuntimeError("CrewAI Flow did not return a digest")
        write_digest(args.output, digest)
        save_edition(conn, digest)
        print(f"[newsroom] {digest.edition}: {len(digest.stories)} stories, {digest.status}")
        if args.email and not mail_sent(conn, today):
            html, plain = generate_newsletter(digest)
            if not send_newsletter(html, plain, f"Signal Digest — {today}"):
                return 2
            mark_mailed(conn, today)
        return 0
    finally:
        conn.close()

if __name__ == "__main__":
    raise SystemExit(main())