"""Best-effort public X discovery without a paid X API or account scraping."""
from datetime import datetime, timezone
from hashlib import sha256
import re
from urllib.parse import urlsplit

import httpx
from groq import Groq

from src.config import GROQ_API_KEY, GROQ_SCOUT_MODEL
from src.models import Article, Source
from src.sources import TRUSTED_X_HANDLES
from src.fetch import clean_html, trusted_x_links

def post_date(post_id):
    # X snowflake IDs encode creation time; never use discovery time.
    return datetime.fromtimestamp(((int(post_id) >> 22) + 1288834974657) / 1000, tz=timezone.utc)

def public_statement(url, now, request_get=None):
    try:
        match = re.fullmatch(r"/([A-Za-z0-9_]+)/status/([0-9]+)", urlsplit(url).path)
        if not match or urlsplit(url).hostname not in {"x.com", "twitter.com"}:
            return None
        handle, post_id = match.groups()
        if handle.lower() not in TRUSTED_X_HANDLES:
            return None
        stamped = post_date(post_id)
        age = (now - stamped).total_seconds() / 3600
        if age < -1 or age > 24:
            return None
        get = request_get or httpx.get
        response = get("https://publish.twitter.com/oembed", params={"url": url, "omit_script": "true", "dnt": "true"}, timeout=10, follow_redirects=True)
        response.raise_for_status()
        payload = response.json()
        if urlsplit(payload.get("author_url", "")).path.rstrip("/").lower() != "/" + handle.lower():
            return None
        markup = payload.get("html", "")
        if not re.search(r"/status/" + re.escape(post_id) + r"(?:[?\"<]|$)", markup):
            return None
        snippet = re.search(r"<p(?:\s[^>]*)?>(.*?)</p>", markup, flags=re.S | re.I)
        if not snippet:
            return None
        evidence, _ = clean_html(snippet.group(1))
        if len(evidence) < 35:
            return None
        compact = " ".join(evidence.split()[:13])
        if len(evidence.split()) > 13:
            compact += "…"
        name = f"@{handle} on X"
        return Article(id=sha256(url.encode()).hexdigest()[:16],
                       title=f"{name}: {compact}"[:230], evidence=evidence[:600],
                       source=Source(name=name, url=url, kind="social"),
                       published_at=stamped, categories=["global_tech", "global_business", "india"])
    except Exception:
        return None

def discover_x(now):
    from src.health import record
    from time import monotonic
    started=monotonic()
    if not GROQ_API_KEY:
        return []
    handles = " ".join("@" + handle for handle in sorted(TRUSTED_X_HANDLES))
    prompt = (f"Find credible, consequential public AI or technology announcements on X within the last 24 hours as of {now.isoformat()}. "
              f"Check only these accounts: {handles}. Use browser search, return only exact visible x.com or twitter.com status URLs, up to six. "
              "Never guess a URL. If no reliable current post is accessible, return NONE.")
    try:
        response = Groq(api_key=GROQ_API_KEY, timeout=45, max_retries=0).chat.completions.create(
            model=GROQ_SCOUT_MODEL, messages=[{"role":"user","content":prompt}],
            tools=[{"type":"browser_search"}], reasoning_effort="low", max_completion_tokens=800)
        record("stages","social_usage",tokens=getattr(response.usage,"total_tokens",None))
        raw = response.choices[0].message.content or ""
        urls = re.findall(r"https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]+/status/[0-9]+", raw)
        sources = trusted_x_links(urls)
        results = [statement for source in sources if (statement := public_statement(source.url, now))]
        record("models","X discovery",model=GROQ_SCOUT_MODEL,ok=True,seconds=round(monotonic()-started,2))
        record("stages","social",ok=True,verified_posts=len(results))
        print(f"[social] {len(results)} current, authenticated public statements from {len(sources)} discovered links")
        return results
    except Exception as error:
        record("models","X discovery",model=GROQ_SCOUT_MODEL,ok=False,seconds=round(monotonic()-started,2))
        record("stages","social",ok=False,error=type(error).__name__)
        print(f"[social unavailable] {type(error).__name__}; curated RSS sources continue")
        return []