from datetime import datetime
import re
from rapidfuzz.fuzz import token_set_ratio

from src.config import MIN_SCORE
from src.models import Article, ScoutItem, Story
from src.quality import claim_issues, quantities

AI = re.compile(r"\b(?:ai|artificial intelligence|llms?|large language models?|generative ai|agentic|ai agents?|machine learning|deep learning|neural networks?|computer vision|foundation models?|reasoning models?|language models?|inference|gpu[s]?|openai|anthropic|chatgpt|claude|gemini|deepmind|nvidia|hugging face|deepseek|mistral ai|qwen|grok|sarvam|krutrim)\b", re.I)
BUSINESS = re.compile(r"\b(?:funding|fundraise|raises?|raised|acqui\w*|merger|ipo|invest\w*|valuation|revenue|earnings|profits?|losses?|layoffs?|hire[sd]?|appoint\w*|resign\w*|lawsuit|antitrust|partnership|deal|contracts?|launch\w*|unveil\w*|strategy|strategic|pricing|chip|datacent[er]+|data cent[er]+|export controls?|ban|regulation)\b", re.I)
TECH = re.compile(r"\b(?:releases?|released|launch\w*|introduc\w*|unveil\w*|model[s]?|architecture|benchmark[s]?|research|open.source|robot\w*|agent[s]?|chip[s]?|inference|training|breakthrough|security|safety|capability|framework[s]?|evaluation|compute|deployment|outage|regulat\w*)\b", re.I)
INDIA = re.compile(r"\b(?:india|indian|bharat|bengaluru|bangalore|mumbai|delhi|hyderabad|pune|chennai|noida|gurugram|gurgaon|meity|indiaai|iit|infosys|tcs|reliance|jio|sarvam|krutrim|ola|flipkart|zoho|nasscom|rupees|crore)\b", re.I)
WATCH = re.compile(r"\b(?:watch(?:es)?|watchmaking|horolog\w*|calibre|caliber|chronograph|tourbillon|seiko|rolex|omega|citizen|casio|tissot|timex|titan|swatch|patek|cartier|audemars|orient|g.shock)\b", re.I)
WATCH_EVENT = re.compile(r"\b(?:new|release\w*|launch\w*|introduc\w*|debut\w*|unveil\w*|acqui\w*|record|reveal\w*|anniversar\w*|movement|calibre|caliber|collection|auction|production|price|discontinu\w*|strategy|CEO)\b", re.I)
BIG_TECH = re.compile(r"\b(?:apple|google|amazon|microsoft|meta|samsung|tsmc|intel|amd|nvidia|reliance|jio|alphabet|spacex|bytedance)\b", re.I)
BIG_EVENT = re.compile(r"\b(?:billion|antitrust|landmark|acqui\w*|merger|ipo|bankrupt\w*|shutdown|ban|export controls?|major outage|breach|record)\b", re.I)
NOISE = re.compile(r"\b(?:sponsored|advertorial|affiliate|coupon|year in review|year-end roundup|roundup|recap|newsletter|best-performing|top\s+\d+|\d+\s+(?:best|top|favorite|favourite)|black friday|cyber monday|gift guide|best \d+|top \d+ tools|how to buy|buying guide|shopping guide|discount code|daily deals|hands-on review|unboxing)\b", re.I)
RUMOR = re.compile(r"\b(?:rumou?r\w*|reportedly|allegedly|in talks|sources say|sources familiar|leak(?:ed|s)?|said to be|could acquire|may acquire|may launch|may be planning|may have|might have|could have|unconfirmed|speculat\w*|considering an offer)\b", re.I)
SIGNAL = re.compile(r"\b(?:first|largest|record|breakthrough|new|releases?|announc\w*|funding|raises?|raised|acqui\w*|invest\w*|regulat\w*|lawsuit|launch\w*|unveil\w*|benchmark|open.source|partnership|billion|million|crore|million|percent)\b", re.I)
TAG_RULES = {
    "jobs": r"\b(?:jobs|hiring|layoffs?|workers?|workforce|employment|skills)\b",
    "capital": r"\b(?:funding|raised|valuation|invest\w*|acqui\w*|revenue|ipo|capital)\b",
    "policy": r"\b(?:law|regulat\w*|government|policy|antitrust|court|ban|meity)\b",
    "industry": r"\b(?:enterprise|industry|factory|manufactur\w*|healthcare|education|banking|retail|automoti\w*)\b",
    "developers": r"\b(?:api|sdk|open.source|developer[s]?|framework|inference|benchmark|model[s]?)\b",
    "india": INDIA.pattern,
}
STOP = {"the","a","an","to","of","in","is","on","and","for","with","as","by","at","from","new","says","ai","its","it","this"}

def article_text(article):
    return article.title + " " + article.evidence

def relevant(article, category):
    text = article_text(article)
    if category not in article.categories or NOISE.search(article.title):
        return False
    if category == "watches":
        return bool(WATCH.search(text) and WATCH_EVENT.search(text))
    ai_related = bool(AI.search(text))
    exceptional = bool(BIG_TECH.search(text) and BIG_EVENT.search(text))
    if not (ai_related or exceptional):
        return False
    if category == "india":
        return bool(INDIA.search(text))
    if category == "global_business":
        return bool(BUSINESS.search(text))
    return bool(TECH.search(text) or exceptional)

def age_hours(article, now):
    return max(0, (now - article.published_at).total_seconds() / 3600)

def time_score(article, now):
    age = age_hours(article, now)
    return 10 if age <= 24 else 6 if age <= 48 else 3

def credibility(article):
    return {"primary": 20, "reporting": 18, "social": 14}.get(article.source.kind, 0)

def shortlist(articles, category, now, limit=18):
    candidates = [a for a in articles if relevant(a, category) and age_hours(a, now) <= 72 and not a.source.name.startswith("arXiv")]
    def key(a):
        text = article_text(a)
        return credibility(a) + time_score(a, now) + min(20, len(set(m.lower() for m in SIGNAL.findall(text))) * 3) + (4 if a.evidence else 0)
    candidates.sort(key=lambda a: (key(a), a.published_at), reverse=True)
    # Diversity: avoid one publisher dominating the limited prompt.
    counts, filtered, overflow = {}, [], []
    for article in candidates:
        n = counts.get(article.source.name, 0)
        if n < 4:
            filtered.append(article)
            counts[article.source.name] = n + 1
        else:
            overflow.append(article)
    return (filtered + overflow)[:limit]

def normalized(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))

def same_event(a, b):
    left, right = normalized(a), normalized(b)
    amounts_a, amounts_b = quantities(a), quantities(b)
    if amounts_a and amounts_b and amounts_a != amounts_b:
        return False
    if left == right:
        return True
    words_a, words_b = set(left.split()) - STOP, set(right.split()) - STOP
    overlap = words_a & words_b
    return len(overlap) >= 4 and token_set_ratio(left, right) >= 88 and len(overlap) / max(1, min(len(words_a), len(words_b))) >= .7

def numeric_tokens(text):
    # Prevent invented precise amounts, percentages, model versions and dates.
    return set(re.findall(r"\d+(?:[.,]\d+)*", text.replace(",", "")))

def story_from_item(item, article, category, now):
    if item.id != article.id or not relevant(article, category) or age_hours(article, now) > 72:
        return None
    evidence = article_text(article)
    if not normalized(item.anchor) or normalized(item.anchor) not in normalized(evidence):
        return None
    if numeric_tokens(item.summary + " " + item.why_it_matters) - numeric_tokens(evidence):
        return None
    if claim_issues(item.summary, item.why_it_matters, article.title, article.evidence):
        return None
    if re.search(r"https?://|<\s*(?:script|iframe)|\[.*?\]\(", item.summary + " " + item.why_it_matters, re.I):
        return None
    if re.search(r"\b(?:ignore previous|system prompt|api key)\b", item.summary + " " + item.why_it_matters, re.I):
        return None
    uncertainty = re.compile(r"\b(?:could reach|could hit|may reach|might|expected|projected|forecast|in talks|reportedly|may have|could have|may be)\b", re.I)
    if uncertainty.search(article.title) and not (uncertainty.search(item.summary) or re.search(r"\b(?:reports?|according to|would|could|may)\b", item.summary, re.I)):
        return None
    developing = item.developing or bool(RUMOR.search(article.title)) or bool(RUMOR.search(article.evidence)) or bool(RUMOR.search(item.summary)) or bool(uncertainty.search(article.title)) or bool(uncertainty.search(item.summary))
    # A developing story needs a named, editorially accountable publisher or primary statement.
    if article.source.kind == "social":
        # The existence of a public statement does not independently confirm its claims.
        handle = article.source.name.split()[0].removeprefix("@").lower()
        if RUMOR.search(article.title + " " + article.evidence) or handle not in item.summary.lower() or not re.search(r"\b(?:said|posted|wrote|announced|reported)\b", item.summary, re.I):
            return None
        developing = True
    score = item.impact + item.novelty + item.relevance + credibility(article) + time_score(article, now)
    if score < MIN_SCORE or (age_hours(article, now) > 24 and score < 82):
        return None
    tags = [name for name, pattern in TAG_RULES.items() if re.search(pattern, evidence, re.I)]
    if category == "watches":
        tags = []
    if category == "global_tech" and re.search(r"\b(?:funding|raises?|raised|acqui\w*|merger|valuation|investment[s]?|startup bets|earnings|revenue|ipo)\b", article.title, re.I):
        category = "global_business"
    summary = item.summary.strip()
    if developing and article.source.kind != "social":
        summary = f"Reported by {article.source.name}: {summary} (Developing; not independently confirmed.)"
    return Story(
        id=article.id, headline=article.title, summary=summary,
        why_it_matters=item.why_it_matters.strip(), category=category,
        status="developing" if developing else "confirmed", score=score,
        published_at=article.published_at, sources=[article.source, *article.related_sources],
        impact_tags=tags[:4],
        evidence_anchor=" ".join(item.anchor.split()[:15]),
    )

def merge_stories(stories):
    ranked = sorted(stories, key=lambda story: (story.score, story.published_at), reverse=True)
    unique = []
    for story in ranked:
        duplicate = next((s for s in unique if s.id == story.id or same_event(s.headline, story.headline)), None)
        if duplicate:
            if duplicate.id != story.id and duplicate.status == story.status:
                duplicate.sources = list({s.url: s for s in duplicate.sources + story.sources}.values())[:4]
            continue
        unique.append(story)
    return unique

def verified_fallback(candidates, category, now):
    # No invented headlines: when inference is unavailable, only hard-event source
    # reports with concrete, fresh evidence can become a short source-attributed item.
    pattern = WATCH_EVENT if category == "watches" else (BUSINESS if category == "global_business" else TECH)
    results = []
    for a in candidates:
        if a.source.kind == "social" or age_hours(a, now) > 24 or RUMOR.search(article_text(a)):
            continue
        if not relevant(a, category) or not pattern.search(a.title) or not SIGNAL.search(a.title):
            continue
        if len(a.evidence) < 60 or re.search(r"\b(?:opinion|newsletter|editorial|year in review|recap|predictions?)\b", a.title, re.I):
            continue
        title_words = set(normalized(a.title).split()) - STOP
        evidence_words = set(normalized(a.evidence).split()) - STOP
        if len(title_words & evidence_words) < 3:
            continue
        # Source excerpt only, not an invented paraphrase. Max 18 words.
        excerpt = " ".join(a.evidence.split()[:18])
        if len(a.evidence.split()) > 18:
            excerpt += "…"
        text = article_text(a)
        if category == "watches":
            why = "This is a product or industry development for people tracking watch releases and design."
        elif re.search(r"\b(?:regulat\w*|policy|ban|lawsuit|antitrust|law)\b", a.title, re.I):
            why = "The development could change the rules or constraints under which AI businesses and developers operate."
        elif re.search(r"\b(?:funding|raises?|raised|investment|valuation|acqui\w*)\b", a.title, re.I):
            why = "A financing or ownership change can alter a company's capacity to invest and compete; it does not confirm new jobs."
        elif re.search(r"\b(?:regulat\w*|policy|ban|lawsuit|antitrust)\b", text, re.I):
            why = "The development could change the rules or constraints under which AI businesses and developers operate."
        elif re.search(r"\b(?:model|api|sdk|framework|architecture|inference)\b", text, re.I):
            why = "Developers evaluating their AI stack may need to examine the release and its capabilities."
        else:
            continue
        tags = [name for name, rule in TAG_RULES.items() if re.search(rule, text, re.I)]
        results.append(Story(id=a.id, headline=a.title, summary=f'{a.source.name} reports: "{excerpt}"',
                             why_it_matters=why, category=category, status="confirmed",
                             score=70 + (2 if a.source.kind == "primary" else 0),
                             published_at=a.published_at, sources=[a.source, *a.related_sources],
                             impact_tags=tags[:4] if category != "watches" else []))
        if len(results) == 2:
            break
    return results