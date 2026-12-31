from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, urljoin
from time import monotonic, sleep
from src.health import record

import feedparser
import httpx

from src.config import MAX_AGE_HOURS
from src.models import Article, Source
from src.sources import FEEDS, Feed, TRUSTED_X_HANDLES

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        if tag == "a":
            self.links.extend(v for k, v in attrs if k == "href" and v)

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, text):
        if not self.hidden:
            self.parts.append(text)

def clean_html(raw):
    parser = TextParser()
    parser.feed(str(raw or ""))
    return " ".join(" ".join(parser.parts).split()), parser.links

def canonical_url(raw):
    try:
        u = urlsplit(str(raw).strip())
        if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password:
            return ""
        if u.port not in {None, 80, 443}:
            return ""
        host = u.hostname.lower().removeprefix("www.")
        if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host):
            return ""
        query = urlencode([(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                           if not k.startswith("utm_") and k not in {"fbclid", "gclid", "ref", "mc_cid", "mc_eid"}])
        return urlunsplit(("https" if u.scheme == "https" else "http", u.netloc.lower(),
                           u.path.rstrip("/") or "/", query, ""))
    except (ValueError, TypeError):
        return ""

def allowed_host(url, hosts):
    host = (urlsplit(url).hostname or "").lower()
    return any(host == x or host.endswith("." + x) for x in hosts)

def trusted_x_links(links):
    results = {}
    for link in links:
        url = canonical_url(link)
        if not url:
            continue
        host = urlsplit(url).hostname
        match = re.fullmatch(r"/([A-Za-z0-9_]+)/status/([0-9]+)", urlsplit(url).path)
        if host not in {"x.com", "twitter.com", "www.x.com", "www.twitter.com"} or not match:
            continue
        handle, post_id = match.groups()
        if handle.lower() in TRUSTED_X_HANDLES:
            real = f"https://x.com/{handle}/status/{post_id}"
            results[real] = Source(name=f"@{handle} (cited in report)", url=real, kind="social")
    return list(results.values())[:3]

def article_date(entry):
    for name in ("published_parsed", "updated_parsed", "created_parsed"):
        value = entry.get(name)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc)
            except (ValueError, TypeError):
                pass
    for name in ("published", "updated", "created"):
        raw = entry.get(name)
        if raw:
            try:
                date = parsedate_to_datetime(raw)
                return date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date.astimezone(timezone.utc)
            except (ValueError, TypeError):
                try:
                    date = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                    return date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date.astimezone(timezone.utc)
                except (ValueError, TypeError):
                    pass
    return None

def parse_feed(feed, raw, now):
    parsed = feedparser.parse(raw)
    results = []
    dated = [(article_date(entry), entry) for entry in parsed.entries]
    entries = sorted((pair for pair in dated if pair[0] is not None), key=lambda pair: pair[0], reverse=True)
    for date, entry in entries[:50]:
        title, _ = clean_html(entry.get("title"))
        raw_summary = entry.get("summary") or entry.get("description") or ""
        evidence, links = clean_html(raw_summary)
        for content in entry.get("content", [])[:1]:
            if not evidence or len(evidence) < 100:
                extra, extra_links = clean_html(content.get("value", ""))
                evidence = extra or evidence
                links.extend(extra_links)
            else:
                _, extra_links = clean_html(content.get("value", "")[:20000])
                links.extend(extra_links)
        url = canonical_url(entry.get("link", ""))
        if not url or not title or not date or not allowed_host(url, feed.hosts):
            continue
        age = (now - date).total_seconds() / 3600
        if age < -5/60 or age > MAX_AGE_HOURS:
            continue
        if len(title) < 12 or len(title) > 250:
            continue
        results.append(Article(
            id=sha256(url.encode()).hexdigest()[:16], title=title, evidence=evidence[:2000] if feed.name.startswith("arXiv") else evidence[:600],
            source=Source(name=feed.name, url=url, kind=feed.kind),
            published_at=date, categories=list(feed.categories),
            related_sources=trusted_x_links(links),
        ))
    return results, len(parsed.entries)

def _read_feed(client, feed):
    # A feed may redirect, but not to an arbitrary domain or private URL.
    url = feed.url
    allowed = tuple(set(feed.hosts) | {urlsplit(feed.url).hostname})
    for _ in range(4):
        if not canonical_url(url) or not allowed_host(url, allowed):
            raise ValueError("Feed redirect outside approved publisher")
        with client.stream("GET", url) as response:
            if response.status_code in {301,302,303,307,308}:
                target = response.headers.get("location")
                if not target:
                    raise ValueError("Feed redirect missing location")
                url = urljoin(url,target)
                continue
            response.raise_for_status()
            raw = bytearray()
            for chunk in response.iter_bytes():
                raw.extend(chunk)
                if len(raw)>3_000_000:
                    raise ValueError("RSS feed too large")
            return bytes(raw)
    raise ValueError("Too many publisher redirects")


def fetch_one(feed, now, client_factory=httpx.Client, wait=sleep):
    started = monotonic()
    error_name = None
    for attempt in range(1,3):
        try:
            with client_factory(timeout=httpx.Timeout(12, connect=6), follow_redirects=False,
                              headers={"User-Agent":"SignalDigest/2.0 RSS reader"}) as client:
                raw = _read_feed(client,feed)
            rows,count = parse_feed(feed, raw, now)
            ok = count > 0
            record("feeds",feed.name,ok=ok,records=len(rows),entries=count,attempts=attempt,
                   seconds=round(monotonic()-started,2),error=None if ok else "empty_or_invalid_feed")
            print(f"[feed] {feed.name}: {len(rows)} recent / {count} entries")
            return rows,ok
        except Exception as exc:
            error_name = type(exc).__name__
            transient = isinstance(exc,(httpx.TimeoutException,httpx.NetworkError))
            if isinstance(exc,httpx.HTTPStatusError):
                transient = exc.response.status_code in {408,425,429,500,502,503,504}
                error_name = f"HTTP_{exc.response.status_code}"
            if transient and attempt==1:
                wait(2)
                continue
            break
    record("feeds",feed.name,ok=False,records=0,entries=0,attempts=attempt,
           seconds=round(monotonic()-started,2),error=error_name)
    print(f"[feed unavailable] {feed.name}: {error_name}")
    return [],False

def fetch_all(now=None, feeds=FEEDS):
    now = now or datetime.now(timezone.utc)
    articles = {}
    available = 0
    with ThreadPoolExecutor(max_workers=6) as executor:
        jobs = [executor.submit(fetch_one, feed, now) for feed in feeds]
        for job in as_completed(jobs):
            rows, ok = job.result()
            available += int(ok)
            for article in rows:
                old = articles.get(article.id)
                if old:
                    old.categories = list(dict.fromkeys(old.categories + article.categories))
                    if len(article.evidence) > len(old.evidence):
                        old.evidence = article.evidence
                    old.related_sources = list({s.url: s for s in old.related_sources + article.related_sources}.values())
                else:
                    articles[article.id] = article
    if feeds is FEEDS:
        from src.social import discover_x
        try:
            for article in discover_x(now):
                articles.setdefault(article.id, article)
        except Exception as error:
            print(f"[social unavailable] {type(error).__name__}")
            record("stages","social",ok=False,error=type(error).__name__)
    return list(articles.values()), available, len(feeds)