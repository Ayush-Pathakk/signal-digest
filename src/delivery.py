"""Durable delivery claims for an unattended GitHub Actions run.

Persist a reservation before any SMTP request. A crash after reservation is
ambiguous and requires investigation; never automatically send it twice.
"""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from src.config import DIGEST_PATH, DB_PATH
from src.db import init_db, mail_sent
from src.generate import generate_newsletter
from src.health import set_delivery
from src.mailer import send_newsletter
from src.models import Digest


def reserve_email(conn, digest, token):
    if not digest.email_stories() or mail_sent(conn,digest.edition):
        return False
    with conn:
        cursor=conn.execute(
            "INSERT OR IGNORE INTO delivery_attempts(edition,token,state) VALUES(?,?,'reserved')",
            (digest.edition,token))
    return cursor.rowcount == 1


def delivery_state(conn, edition):
    if mail_sent(conn,edition):
        return "sent"
    row=conn.execute("SELECT state FROM delivery_attempts WHERE edition=?",(edition,)).fetchone()
    return row[0] if row else "not_attempted"


def send_reserved(conn, digest, token, sender=send_newsletter):
    if mail_sent(conn,digest.edition) or not digest.email_stories():
        return False
    with conn:
        cursor=conn.execute(
            "UPDATE delivery_attempts SET state='attempting' WHERE edition=? AND token=? AND state='reserved'",
            (digest.edition,token))
    if cursor.rowcount != 1:
        return False
    try:
        html,plain=generate_newsletter(digest)
        sent=bool(sender(html,plain,f"Signal Digest - {digest.edition}"))
    except Exception:
        sent=False
    # SMTP failure after submission may be ambiguous. No automatic re-send.
    with conn:
        conn.execute("UPDATE delivery_attempts SET state=? WHERE edition=? AND token=?",
                     ("sent" if sent else "uncertain",digest.edition,token))
        if sent:
            conn.execute("INSERT OR IGNORE INTO editions(edition) VALUES(?)",(digest.edition,))
            conn.execute("UPDATE editions SET mail_sent=1 WHERE edition=?",(digest.edition,))
    return sent


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["reserve","send"])
    parser.add_argument("--token",required=True)
    parser.add_argument("--output",type=Path,default=DIGEST_PATH)
    parser.add_argument("--database",type=Path,default=DB_PATH)
    args=parser.parse_args()
    digest=Digest.model_validate_json(args.output.read_text(encoding="utf-8"))
    today=datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
    if digest.edition!=today:
        print("[mail] Refusing stale edition")
        return 4
    conn=init_db(args.database)
    health=args.output.with_name("health.json")
    try:
        if args.action=="reserve":
            claimed=reserve_email(conn,digest,args.token)
            state=delivery_state(conn,digest.edition) if digest.email_stories() else "no_editorial_news"
            set_delivery(health,state)
            print("[mail] reservation:",claimed,state)
            if output:=os.environ.get("GITHUB_OUTPUT"):
                with open(output,"a",encoding="utf-8") as stream:
                    stream.write("claimed="+("true" if claimed else "false")+"\n")
            return 0
        sent=send_reserved(conn,digest,args.token)
        state=delivery_state(conn,digest.edition)
        set_delivery(health,state)
        print("[mail] final state:",state)
        return 0 if sent or state=="sent" else 2
    finally:
        conn.close()


if __name__=="__main__":
    raise SystemExit(main())
