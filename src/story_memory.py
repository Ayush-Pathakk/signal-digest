"""Durable, source-linked archive of actually observed newsroom editions."""
from collections import defaultdict
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, urlencode, urlsplit

from src.models import Digest, Story, Article
from src.slow_day import funding_candidate

# Explicit aliases, not topical keywords: two headlines about AI in general are
# never linked simply because they share a desk or an impact tag.
ENTITY_ALIASES = {
    "OpenAI": (r"OpenAI",),
    "GPT": (r"GPT(?:-\d+(?:\.\d+)?)?",),
    "ChatGPT": (r"ChatGPT",),
    "Anthropic": (r"Anthropic",),
    "Claude": (r"Claude",),
    "Google": (r"Google",),
    "Google DeepMind": (r"DeepMind",),
    "Alphabet": (r"Alphabet",),
    "Gemini": (r"Gemini",),
    "Nvidia": (r"Nvidia",),
    "Microsoft": (r"Microsoft",),
    "Azure": (r"Azure",),
    "Meta": (r"Meta(?![- ]analysis)",),
    "Llama": (r"Llama",),
    "Apple": (r"Apple",),
    "Amazon": (r"Amazon",),
    "AWS": (r"AWS",),
    "Mistral AI": (r"Mistral(?: AI)?",),
    "DeepSeek": (r"DeepSeek",),
    "Alibaba": (r"Alibaba",),
    "Qwen": (r"Qwen",),
    "xAI": (r"xAI",),
    "Grok": (r"Grok",),
    "Hugging Face": (r"Hugging Face",),
    "Perplexity": (r"Perplexity",),
    "TSMC": (r"TSMC",),
    "AMD": (r"AMD",),
    "Intel": (r"Intel",),
    "Etched": (r"Etched",),
    "Groq": (r"Groq",),
    "Cerebras": (r"Cerebras",),
    "SpaceX": (r"SpaceX",),
    "ByteDance": (r"ByteDance",),
    "IndiaAI": (r"IndiaAI",),
    "MeitY": (r"MeitY", r"Ministry of Electronics and Information Technology"),
    "RBI": (r"RBI", r"Reserve Bank of India"),
    "Infosys": (r"Infosys",),
    "TCS": (r"TCS", r"Tata Consultancy Services"),
    "Wipro": (r"Wipro",),
    "HCLTech": (r"HCLTech",),
    "Reliance": (r"Reliance",),
    "Jio": (r"Jio",),
    "Sarvam AI": (r"Sarvam(?: AI)?",),
    "Krutrim": (r"Krutrim",),
    "NASSCOM": (r"NASSCOM",),
    "Ola": (r"Ola",),
    "Zoho": (r"Zoho",),
    "Flipkart": (r"Flipkart",),
    "Razorpay": (r"Razorpay",),
    "Fractal Analytics": (r"Fractal Analytics",),
    "Rolex": (r"Rolex",),
    "Seiko": (r"Seiko",),
    "Omega": (r"Omega",),
    "Casio": (r"Casio",),
    "Citizen": (r"Citizen",),
    "Tissot": (r"Tissot",),
    "Timex": (r"Timex",),
    "Titan": (r"Titan",),
    "Swatch": (r"Swatch",),
    "Patek Philippe": (r"Patek Philippe",),
    "Cartier": (r"Cartier",),
    "Audemars Piguet": (r"Audemars Piguet",),
    "Grand Seiko": (r"Grand Seiko",),
}
# Ambiguous words are case-sensitive to avoid linking an ordinary citizen,
# generic perplexity metrics, etc.; company names can still be searched manually.
CASE_SENSITIVE = {"GPT", "Claude", "Alphabet", "Gemini", "Llama", "Apple", "Meta", "Amazon",
                  "Perplexity", "Intel", "Etched", "Citizen", "Omega", "Titan", "Ola"}
WATCH_ENTITIES = {"Rolex","Seiko","Omega","Casio","Citizen","Tissot","Timex","Titan","Swatch",
                  "Patek Philippe","Cartier","Audemars Piguet","Grand Seiko"}
GENERIC_NAME = re.compile(r"\b(?:AI|startup|startups|company|companies|funding|fund|industry|sector|"
                          r"year|market|global|Indian|investors|founders|fintech|research)\b", re.I)
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref"}


def _url_key(raw):
    u = urlsplit(raw)
    query = tuple((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                  if not k.lower().startswith("utm_") and k.lower() not in TRACKING)
    host = (u.hostname or "").lower().removeprefix("www.")
    path = u.path.rstrip("/") or "/"
    if host == "arxiv.org" and path.startswith("/abs/"):
        path = re.sub(r"v\d+$", "", path)
    if host in {"twitter.com", "x.com"} and re.fullmatch(r"/[^/]+/status/\d+", path):
        host, path = "x.com", path.lower()
    # Keep meaningful query parameters and paths. Scheme/trailing slash and
    # tracking changes on the same article do not create a new event.
    return host, u.port if u.port not in {None, 80, 443} else None, path, urlencode(query)


def _timestamp(raw):
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _funding_entity(row):
    """Learn a distinctly named company only from a source-linked funding headline."""
    if row["status"] != "confirmed" or row["category"] not in {"india", "global_business"}:
        return None
    s = Story.model_validate(row)
    article = Article(id=s.id, title=s.headline, evidence=s.summary, source=s.sources[0],
                      published_at=s.published_at, categories=[s.category])
    result = funding_candidate(article, s.published_at)
    if not result:
        return None
    name, _ = result
    # Only specific proper names; avoid generic plural groups and descriptive prefixes.
    if GENERIC_NAME.search(name) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &.'/-]{1,49}", name):
        return None
    if any(not any(c.isupper() for c in word) for word in re.findall(r"[A-Za-z]+", name)
           if word.lower() not in {"and", "of", "the"}):
        return None
    return name


def _named_entities(row, learned):
    headline = row["headline"]
    is_watch = row["category"] == "watches"
    matches = set()
    for name, aliases in ENTITY_ALIASES.items():
        if (name in WATCH_ENTITIES) != is_watch:
            continue
        flags = 0 if name in CASE_SENSITIVE else re.I
        if any(re.search(r"(?<!\w)(?:" + alias + r")(?!\w)", headline, flags) for alias in aliases):
            matches.add(name)
    if not is_watch:
        for name in learned:
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", headline):
                # Avoid redundant aliases when a known company's name was learned.
                if not any(name.casefold() == known.casefold() for known in matches):
                    matches.add(name)
    return sorted(matches, key=str.casefold)


def _load(path):
    if not path.exists():
        return {"schema_version": 1, "editions": [], "stories": []}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema_version") != 1 or not isinstance(doc.get("editions"), list) or not isinstance(doc.get("stories"), list):
        raise ValueError("Unsupported story-memory archive; refusing to overwrite")
    for edition in doc["editions"]:
        date.fromisoformat(edition)
    seen = set()
    for row in doc["stories"]:
        Story.model_validate(row)
        date.fromisoformat(row["first_seen"])
        date.fromisoformat(row["last_seen"])
        memory_id = row["memory_id"]
        if not isinstance(memory_id, str) or not memory_id or memory_id in seen:
            raise ValueError("Invalid or duplicate memory ID; refusing to overwrite")
        if not isinstance(row["story_ids"], list) or not all(isinstance(s, str) for s in row["story_ids"]):
            raise ValueError("Invalid archived story IDs; refusing to overwrite")
        seen.add(memory_id)
    return doc


def _merge(old, story, edition):
    """Keep source identity and historical classification; rereading is not an event."""
    row = story.model_dump(mode="json")
    revisions = list(old.get("revisions", []))
    # A headline/status revision on the SAME source is worth preserving but
    # not treated as independent confirmation or a different dated event.
    same_source = _url_key(old["sources"][0]["url"]) == _url_key(row["sources"][0]["url"])
    replace = edition >= old["last_seen"] and same_source
    if replace:
        if old["status"] != row["status"] or old["headline"] != row["headline"]:
            revision = {key: old[key] for key in ("headline", "summary", "status", "published_at", "sources")}
            revision["last_seen"] = old["last_seen"]
            if revision not in revisions:
                revisions.append(revision)
        payload = row
        # Retain the original article's publication timestamp instead of
        # turning a feed refresh into a new publication date.
        payload["published_at"] = min((old["published_at"], row["published_at"]), key=_timestamp)
    else:
        payload = Story.model_validate(old).model_dump(mode="json")
    # Only union links when classifications agree; never quietly promote a
    # developing story with unrelated confirmed links.
    if old["status"] == row["status"]:
        primary = payload["sources"][0]
        others = old["sources"] + row["sources"]
        unique = {_url_key(primary["url"]): primary}
        for source in others:
            unique.setdefault(_url_key(source["url"]), source)
        payload["sources"] = list(unique.values())
    payload.update(memory_id=old["memory_id"],
                   story_ids=sorted(set(old["story_ids"]) | {story.id}),
                   first_seen=min(old["first_seen"], edition),
                   last_seen=max(old["last_seen"], edition),
                   revisions=revisions)
    return payload


def _link_related(stories):
    learned = sorted({name for row in stories if (name := _funding_entity(row))}, key=str.casefold)
    previous = defaultdict(list)
    # Link to earlier source publication times only, with a visible explicit
    # shared named entity. These are related reporting, NOT proof of a shared event.
    for row in sorted(stories, key=lambda r: (_timestamp(r["published_at"]), r["memory_id"])):
        row["entities"] = _named_entities(row, learned)
        candidates = {}
        current_time = _timestamp(row["published_at"])
        for name in row["entities"]:
            found = 0
            for earlier in reversed(previous[name]):
                if _timestamp(earlier["published_at"]) >= current_time:
                    continue
                related = candidates.setdefault(earlier["memory_id"], (earlier, set()))
                related[1].add(name)
                found += 1
                if found == 8:
                    break
        ranked = sorted(candidates.values(), key=lambda pair: (_timestamp(pair[0]["published_at"]), pair[0]["memory_id"]), reverse=True)
        row["related"] = [{"id": earlier["memory_id"], "entities": sorted(names, key=str.casefold)}
                          for earlier, names in ranked[:8]]
        for name in row["entities"]:
            previous[name].append(row)


def update_story_memory(digest: Digest, path):
    """Archive unique observed source-linked stories, update timeline links and save atomically.

    No network, language model calls, or guessed historical events. A new edition
    extends the archive; reruns of the same edition are safe and do not erase it.
    """
    path = Path(path)
    date.fromisoformat(digest.edition)
    archive = _load(path)
    stories = {row["memory_id"]: row for row in archive["stories"]}
    known_ids = {sid: row["memory_id"] for row in stories.values() for sid in row["story_ids"]}
    known_urls = {_url_key(row["sources"][0]["url"]): row["memory_id"] for row in stories.values()}
    for story in digest.stories:
        # These are reference facts/composite lead lists, not individual dated events.
        if story.coverage == "evergreen" or story.feature == "funding_watch":
            continue
        key = _url_key(story.sources[0].url)
        # ID is derived from a source URL; never merge different-source stories
        # on just a similar title. New funding rounds and follow-ups survive.
        memory_id = known_urls.get(key) or known_ids.get(story.id)
        if memory_id:
            old = stories[memory_id]
            stories[memory_id] = _merge(old, story, digest.edition)
        else:
            memory_id = story.id
            stories[memory_id] = {**story.model_dump(mode="json"), "memory_id": memory_id,
                                  "first_seen": digest.edition, "last_seen": digest.edition,
                                  "story_ids": [story.id], "revisions": []}
        known_ids[story.id] = memory_id
        known_urls[key] = memory_id
    rows = list(stories.values())
    _link_related(rows)
    rows.sort(key=lambda row: (_timestamp(row["published_at"]), row["memory_id"]), reverse=True)
    editions = sorted(set(archive["editions"]) | {digest.edition})
    result = {"schema_version": 1, "first_edition": editions[0], "last_edition": editions[-1],
              "editions": editions, "stories": rows}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False) as stream:
            tmp = Path(stream.name)
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        tmp.replace(path)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()
    return result
