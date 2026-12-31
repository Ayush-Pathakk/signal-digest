"""Conservative evidence checks and publication invariants, not a truth oracle."""
from datetime import timedelta
from zoneinfo import ZoneInfo
import re

# Compare attached currency / quantity units, not bare digits alone.
_AMOUNT = re.compile(
    r"(?<![\w.])(?P<currency>US\$|\$|€|£|₹|USD|EUR|GBP|INR|Rs\.?\s*)?\s*"
    r"(?P<number>\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"(?P<unit>trillion|billion|million|crore|lakh|percent|percentage points|tokens?|parameters?|"
    r"milliseconds?|seconds?|hours?|days?|times?|B|M|K|mn|bn|cr|%)?(?![\w]|\.(?=\d))",
    re.I,
)
_CURRENCIES = {"$":"USD","us$":"USD","usd":"USD","€":"EUR","eur":"EUR",
               "£":"GBP","gbp":"GBP","₹":"INR","inr":"INR","rs":"INR"}
_UNITS = {"m":"million","mn":"million","b":"billion","bn":"billion","k":"thousand",
          "cr":"crore","%":"percent","parameters":"parameter","tokens":"token",
          "seconds":"second","milliseconds":"millisecond","hours":"hour","days":"day"}
_DENIAL = re.compile(r"\b(?:denies|denied|refutes|refuted|debunks|debunked|false claim|not (?:acquiring|buying|launching|releasing|raising|confirmed))\b", re.I)
_UNCERTAIN = re.compile(r"\b(?:reportedly|allegedly|in talks|could|might|may|expected|projected|forecast|unconfirmed|rumou?r|developing|according to|reports?)\b",re.I)
_SAFE_ACRONYMS = {"AI","LLM","LLMS","API","APIS","ML","DL","GPU","GPUS","CPU","CPUS","SDK","SDKS","RAG","NLP","UI","UX","IPO","VC","USD","EUR","INR","GBP","CEO","CTO","CFO","SAAS","B2B","B2C","YOUTUBE","IST","UTC"}
_NAME = re.compile(r"\b(?:[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[A-Z]{2,}(?:\d+[A-Z]*)?|[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
_NUMBER_WORDS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety".split(),[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,30,40,50,60,70,80,90]))
_WORD_QUANTITY=re.compile(r"\b((?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ -](?:one|two|three|four|five|six|seven|eight|nine)|"+"|".join(_NUMBER_WORDS)+r")\s+(?=(?:trillion|billion|million|crore|lakh|percent|tokens?|parameters?|milliseconds?|seconds?|hours?|days?|times?)\b)",re.I)
def quantities(text):
    text=_WORD_QUANTITY.sub(lambda m:str(sum(_NUMBER_WORDS[w] for w in re.split(r"[ -]",m[1].casefold())))+" ",text)
    rows = set()
    for m in _AMOUNT.finditer(text):
        c = (m["currency"] or "").strip(" .").casefold()
        u = (m["unit"] or "").casefold()
        if not c and not u:
            continue
        rows.add((_CURRENCIES.get(c,c), m["number"].replace(",",""), _UNITS.get(u,u)))
    return rows

def claim_issues(summary, implication, title, evidence):
    text = summary + " " + implication
    source = title + " " + evidence
    issues=[]
    if quantities(text) - quantities(source):
        issues.append("unsupported_quantity_or_unit")
    if _DENIAL.search(title) and not _DENIAL.search(summary):
        issues.append("denial_removed")
    if _UNCERTAIN.search(title) and re.search(r"\b(?:reportedly|allegedly|in talks|could|might|may|expected|projected|forecast|unconfirmed|rumou?r)\b",title,re.I) and not _UNCERTAIN.search(summary):
        issues.append("uncertainty_removed")
    # Strong name signals only. Common technical acronyms may appear in context.
    source_words = set(re.findall(r"\w+", source.casefold()))
    for name in _NAME.findall(summary+" "+implication):
        tokens = name.split()
        if name.upper() in _SAFE_ACRONYMS or all(t.casefold() in source_words for t in tokens):
            continue
        # Ignore common two-word capitalized sentence-start phrasing only if
        # at least the second word appears in evidence.
        if len(tokens)>1 and all(t.casefold() in source_words for t in tokens[1:]):
            continue
        issues.append("unsupported_named_entity")
        break
    return issues


def publication_issues(digest, articles=()):
    """Invariants checked before a new snapshot may replace last known good."""
    issues=[]
    if digest.generated_at.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat() != digest.edition:
        issues.append("edition_date_mismatch")
    ids=[s.id for s in digest.stories]
    if not digest.stories or not any(s.coverage != "evergreen" for s in digest.stories):
        issues.append("no_dated_reporting")
    if len(ids)!=len(set(ids)):
        issues.append("duplicate_story_ids")
    email_ids=digest.email_story_ids if digest.email_story_ids is not None else [s.id for s in digest.email_stories()]
    editorial={s.id for s in digest.stories if s.coverage=="editorial"}
    if len(email_ids)>15 or len(email_ids)!=len(set(email_ids)) or set(email_ids)-editorial:
        issues.append("invalid_email_shortlist")
    evidence_by_id={a.id:a for a in articles}
    for story in digest.stories:
        if not story.headline.strip() or not story.summary.strip() or not story.why_it_matters.strip():
            issues.append("missing_story_content")
        if story.published_at > digest.generated_at + timedelta(minutes=5):
            issues.append("future_story")
        if story.coverage=="evergreen" and (story.category!="watches" or story.status!="confirmed"):
            issues.append("invalid_reference_feature")
        if story.status=="developing" and not _UNCERTAIN.search(story.summary+" "+story.headline):
            issues.append("unlabelled_developing_story")
        # For regular articles in a fresh run, enforce original source identity.
        article=evidence_by_id.get(story.id)
        if article and story.sources[0].url != article.source.url:
            issues.append("source_identity_mismatch")
    return sorted(set(issues))
