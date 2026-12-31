"""Source-backed startup funding archive. Funding does not establish hiring."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit

from src.filter import AI, RUMOR
from src.models import Article, Source
from src.slow_day import FUNDING, INCOMPLETE, funding_candidate

DISCLAIMER = "Funding is a discovery lead, not proof of hiring. Check official company careers pages."
AMOUNT = re.compile(
    r"(?:[$\u20ac\u00a3\u20b9]|(?:US\$|USD|EUR|GBP|INR|Rs\.?)\s*)\s*"
    r"\d+(?:[.,]\d+)*(?:\s*(?:billion|million|crore|lakh|bn|mn|cr|m|b)\b)?"
    r"|\b\d+(?:[.,]\d+)*\s*(?:million|billion|crore|lakh)\b", re.I
)
ROUND = re.compile(r"\b(?:pre[- ]seed|seed|series\s+[a-h]\d?)\b", re.I)
INDIA_EXPLICIT = re.compile(
    r"\b(?:India[- ]based|Indian\s+(?:AI\s+)?(?:startup|company)|"
    r"(?:Bengaluru|Bangalore|Mumbai|Delhi|Hyderabad|Pune|Chennai|Noida|Gurugram|Gurgaon)[- ]based)\b",
    re.I
)
AGGREGATE = re.compile(
    r"\b(?:industr(?:y|ies)|sectors?|ecosystems?|startups?|founders|investors|funds?|"
    r"capital firms?|venture capital|market|global ai|indian ai|government|"
    r"compan(?:y|ies)|bank|researchers|users|businesses|ceo|funding|concerns?|questions?|"
    r"investment firm|private equity)\b", re.I
)
INCUMBENTS = {"google", "alphabet", "microsoft", "meta", "amazon", "apple", "nvidia", "intel", "ibm",
              "samsung", "tcs", "infosys", "reliance", "jio", "oracle", "salesforce", "adobe"}
MARKER = re.compile(r"^(.+?):\s*(.*?)\s*\(reported (\d{4}-\d{2}-\d{2})\)$")


def _digest_key(value):
    return sha256(value.encode("utf-8")).hexdigest()[:20]


def _name_key(name):
    return re.sub(r"[^\w]", "", name.casefold(), flags=re.UNICODE)


def _valid_name(name):
    words = name.split()
    return (
        2 <= len(name) <= 64 and 1 <= len(words) <= 5
        and name[0].isalnum() and any(c.isalpha() for c in name)
        and _name_key(name) not in INCUMBENTS
        and not AGGREGATE.search(name)
        and not re.search(r"\b(?:the|an|a|how|why|which|what|in|for|and|of|to)\b", name, re.I)
        and all(c.isalnum() or c.isspace() or c in ".'’&+/-_" for c in name)
    )


def _public_source(source):
    return source.kind in {"reporting", "primary"} and bool(urlsplit(source.url).path.strip("/"))


def _url_key(url):
    parts = urlsplit(url)
    # Query strings can identify a resource (e.g. article?id=...). Do not strip
    # everything except conventional tracking parameters.
    from urllib.parse import parse_qsl, urlencode
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                             if not k.casefold().startswith("utm_") and k.casefold() not in {"fbclid", "gclid"}))
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def _norm_amount(amount):
    if not amount:
        return ""
    text = amount.casefold().replace(",", "").replace(" ", "")
    text = re.sub(r"(?<=\d)(?:millions?|mn|m)$", "m", text)
    text = re.sub(r"(?<=\d)(?:billions?|bn|b)$", "b", text)
    text = re.sub(r"(?<=\d)(?:crores?|cr)$", "cr", text)
    for original, replacement in (("us$", "$"), ("usd", "$"), ("eur", "\u20ac"), ("gbp", "\u00a3"), ("inr", "\u20b9"), ("rs.", "\u20b9"), ("rs", "\u20b9")):
        if text.startswith(original):
            text = replacement + text[len(original):]
    return text


def _event(name, reported_on, headline, info, source, region):
    if not _valid_name(name) or not _public_source(source):
        return None
    amt = AMOUNT.search(info)
    rnd = ROUND.search(info)
    if not amt and not rnd:
        return None
    # Reject impossible/monetary ambiguous matches rather than infer currency.
    amount = amt.group().strip() if amt else None
    if amount and amount[0].isdigit():
        amount = None
    if not amount and not rnd:
        return None
    return {
        "id": _digest_key(_name_key(name) + "|" + _url_key(source.url)),
        "kind": "funding",
        "reported_on": reported_on,
        "headline": headline,
        "amount": amount,
        "round": re.sub(r"\s+", " ", rnd.group()).strip() if rnd else None,
        "sources": [source.model_dump(mode="json")],
        "region": region,
    }


def _source_round(name, amount, evidence):
    if not amount:
        return None
    for sentence in re.split(r"(?<=[.!?])\s+", evidence):
        if not re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", sentence, re.I):
            continue
        if not re.search(r"(?:has\s*)?raised\b|\b(?:secures?|secured|raises?|closes?|closed|bags?|bagged)\b", sentence, re.I):
            continue
        for hit in AMOUNT.finditer(sentence):
            if _norm_amount(hit.group()) != _norm_amount(amount):
                continue
            remainder = sentence[hit.end():].lstrip(" ,(-")
            remainder = re.sub(r"^(?:in\s+(?:an?\s+)?|at\s+(?:an?\s+)?)", "", remainder, flags=re.I)
            if stage := ROUND.match(remainder):
                return stage.group()
    return None


def _raw_candidate(article, now):
    match = funding_candidate(article, now)
    if not match or not _public_source(article.source):
        return None
    name, _ = match
    title = article.title
    verb = FUNDING.search(title)
    if not verb or not _valid_name(name):
        return None
    remainder = title[verb.end():].strip()
    # A cumulative capital figure is not a new funding round.
    amount_prefix = AMOUNT.match(remainder)
    amount_tail = remainder[amount_prefix.end():].strip(" ,") if amount_prefix else remainder
    if re.match(r"(?:in (?:less than |just |the last |the past )?\d+\s*(?:months?|years?|weeks?|days?)|"
                 r"to date|over (?:the |its )?(?:past |last )?\d+\s*(?:months?|years?|weeks?)|"
                 r"total raised|total funding|cumulative funding|across multiple rounds)\b", amount_tail, re.I):
        return None
    if re.search(r"\b(?:for|into|to launch|to establish)\s+(?:an?\s+|the\s+|its\s+)?(?:(?:seed|venture|investment|venture capital|private equity|new)\s+)?fund\b", remainder, re.I):
        return None
    if re.match(r"(?:a\s+)?(?:concerns?|questions?|awareness|the stakes|valuation|its valuation|prices?|fears?)\b", remainder, re.I):
        return None
    # The amount or round must follow the verb directly, not a later referenced company.
    # Examples: raises $15M; closes a Series A; secures INR 30 crore.
    if not (AMOUNT.match(remainder) or ROUND.match(re.sub(r"^(?:an?|its)\s+", "", remainder, flags=re.I))):
        return None
    # Require actual AI context, not just the metadata desk or AI in a generated label.
    if not AI.search(title + " " + article.evidence[:240]):
        return None
    if RUMOR.search(title) or INCOMPLETE.search(title):
        return None
    # A later valuation/market figure or earlier backer's fund must not be assigned
    # to the startup. Extract amount from the start of the verb complement only.
    amt = AMOUNT.match(remainder)
    cleaned = re.sub(r"^(?:an?|its)\s+", "", remainder, flags=re.I)
    rnd = ROUND.match(cleaned)
    if amt and not rnd:
        after_amount = remainder[amt.end():].lstrip(" ,(-")
        after_amount = re.sub(r"^(?:in\s+(?:an?\s+)?|at\s+(?:an?\s+)?)", "", after_amount, flags=re.I)
        rnd = ROUND.match(after_amount)
    stage = rnd.group().strip() if rnd else _source_round(name, amt.group() if amt else None, article.evidence)
    info = " / ".join(x for x in (amt.group().strip() if amt else None, stage) if x)
    region = "india" if INDIA_EXPLICIT.search(title + " " + article.evidence[:160]) else (
        "india" if "india" in article.categories and "global_business" not in article.categories else "global"
    )
    event = _event(name, article.published_at.date().isoformat(), title, info, article.source, region)
    return (name, event) if event else None


def _watch_candidates(story):
    if story.status != "confirmed" or story.feature != "funding_watch":
        return
    body = story.summary.split(". Recent published funding announcements", 1)[0]
    # Source names are bound to the structured list by exact company label.
    sources = {re.split(r"\s+[-\u2013\u2014]\s+", s.name, maxsplit=1)[0].strip().casefold(): s
               for s in story.sources if re.search(r"\s+[-\u2013\u2014]\s+", s.name) and _public_source(s)}
    for segment in body.split("; "):
        hit = MARKER.fullmatch(segment.strip())
        if not hit:
            continue
        name, info, reported_on = hit.groups()
        source = sources.get(name.casefold())
        if not source or not _valid_name(name):
            continue
        try:
            date.fromisoformat(reported_on)
        except ValueError:
            continue
        region = "india" if story.category == "india" else "global"
        event = _event(name, reported_on, f"{name}: {info}", info, source, region)
        if event:
            yield name, event


def _story_candidate(story, now):
    if story.status != "confirmed" or story.category not in {"india", "global_business", "global_tech"}:
        return None
    if story.coverage == "evergreen" or story.feature == "funding_watch":
        return None
    source = next((s for s in story.sources if _public_source(s)), None)
    if not source:
        return None
    # Only an actual source-card headline may establish a funding fact. LLM
    # summaries can provide context but are not used as amounts or round evidence.
    article = Article(id=story.id, title=story.headline, evidence=story.summary,
                      source=source, published_at=story.published_at, categories=[story.category])
    return _raw_candidate(article, now)


def _same_event(left, right):
    left_urls = {_url_key(s["url"]) for s in left["sources"]}
    right_urls = {_url_key(s["url"]) for s in right["sources"]}
    if left_urls & right_urls:
        return True
    # Different publishers often report the same round days apart. Never merge
    # distinct rounds or amounts; use a narrow window and explicit matching value.
    amount = _norm_amount(left.get("amount"))
    if not amount or amount != _norm_amount(right.get("amount")):
        return False
    round_left = (left.get("round") or "").casefold().replace("-", " ")
    round_right = (right.get("round") or "").casefold().replace("-", " ")
    if round_left and round_right and round_left != round_right:
        return False
    return abs((date.fromisoformat(left["reported_on"]) - date.fromisoformat(right["reported_on"])).days) <= 3


def _merge_event(existing, incoming):
    urls = {_url_key(s["url"]) for s in existing["sources"]}
    for source in incoming["sources"]:
        if _url_key(source["url"]) not in urls:
            existing["sources"].append(source)
            urls.add(_url_key(source["url"]))
    if not existing.get("amount") and incoming.get("amount"):
        existing["amount"] = incoming["amount"]
    if not existing.get("round") and incoming.get("round"):
        existing["round"] = incoming["round"]
    if incoming["reported_on"] < existing["reported_on"]:
        existing["reported_on"] = incoming["reported_on"]
    # Prefer a genuine reported headline to the compact watchlist label.
    if re.match(r"^.+?:\s", existing["headline"]) and not re.match(r"^.+?:\s", incoming["headline"]):
        existing["headline"] = incoming["headline"]
    if incoming["region"] == "india":
        existing["region"] = "india"


def update_startup_radar(digest, path, articles=()):
    """Append source-linked funding events to a durable, public JSON archive.

    An existing malformed archive is treated as an error, never overwritten with
    an empty replacement. The caller decides how to report/recover from errors.
    """
    path = Path(path)
    if path.exists():
        archive = json.loads(path.read_text(encoding="utf-8"))
        if archive.get("schema_version") != 1 or not isinstance(archive.get("companies"), list):
            raise ValueError("Unsupported or invalid startup radar archive")
    else:
        archive = {"schema_version": 1, "coverage_start": digest.edition, "companies": []}
    companies = {_name_key(company["name"]): company for company in archive["companies"]}
    candidates = []
    for story in digest.stories:
        candidates.extend(_watch_candidates(story) or ())
        candidate = _story_candidate(story, digest.generated_at)
        if candidate:
            candidates.append(candidate)
    for article in articles:
        candidate = _raw_candidate(article, digest.generated_at)
        if candidate:
            candidates.append(candidate)
    for name, event in candidates:
        key = _name_key(name)
        if key not in companies:
            companies[key] = {"id": _digest_key(key), "name": name, "region": event["region"],
                              "first_seen": digest.edition, "last_seen": digest.edition,
                              "hiring_status": "not_verified", "events": []}
        company = companies[key]
        matched = next((e for e in company["events"] if _same_event(e, event)), None)
        if matched:
            _merge_event(matched, event)
        else:
            company["events"].append(event)
        company["first_seen"] = min(company["first_seen"], digest.edition)
        company["last_seen"] = max(company["last_seen"], digest.edition)
        if event["region"] == "india":
            company["region"] = "india"
    for company in companies.values():
        company["events"].sort(key=lambda event: (event["reported_on"], event["id"]), reverse=True)
    archive["companies"] = sorted(companies.values(), key=lambda c: (c["events"][0]["reported_on"], c["name"].casefold()), reverse=True)
    archive["updated_at"] = digest.generated_at.isoformat()
    archive["coverage_start"] = min(archive["coverage_start"], digest.edition)
    archive["disclaimer"] = DISCLAIMER
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(archive, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return archive
