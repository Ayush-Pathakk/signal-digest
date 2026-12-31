"""Fill public desks independently of the top-15 email, without inventing news."""
import re
from src.config import CATEGORIES
from src.models import Digest, Story
from src.filter import (
    AI, BUSINESS, TECH, INDIA, WATCH, WATCH_EVENT, BIG_TECH, BIG_EVENT, NOISE, RUMOR,
    SIGNAL, TAG_RULES, age_hours, article_text, relevant, same_event,
)
from src.db import was_covered

TARGET = 10
MIN_FRESH = 5
HARD_NOISE = re.compile(r"\b(?:sponsored|advertorial|affiliate|coupon|gift guide|top \d+ ai tools|how to buy|buying guide|shopping guide|discount code|daily deals|unboxing|how to|how-to|tutorial)\b", re.I)
TECH_WORD = re.compile(r"\b(?:tech\w*|startup[s]?|software|digital|semiconductor[s]?|chip[s]?|data cent[er]+)\b", re.I)
BUSINESS_DESK = re.compile(r"\b(?:funding|fundraise|raises?|raised|acqui\w*|merger|ipo|invest\w*|valuation|revenue|earnings|profits?|stocks?|markets?|capital|venture|strateg\w*|pricing|price|costs?|deals?|contracts?|lawsuit|antitrust|regulat\w*|data cent[er]+|companies|company|business|startup bets)\b", re.I)
INDIA_CONTEXT = re.compile(r"\b(?:in india|indian|india[’\x27]s|across india|for india|india-based|bengaluru|bangalore|mumbai|delhi|hyderabad|pune|chennai|noida|gurugram|gurgaon|meity|indiaai|iit|infosys|tcs|reliance|jio|sarvam|krutrim|ola|flipkart|zoho|nasscom)\b",re.I)
LOCAL_INDIAN_SOURCES = {"Inc42","Entrackr","MediaNama","Economic Times Tech","Analytics India Magazine","Moneycontrol Technology","Mint Technology","Business Standard Technology"}
UNCERTAIN = re.compile(r"\b(?:could reach|could hit|may|might|expected|projected|forecast|in talks|reportedly|unconfirmed)\b", re.I)

def broader_relevant(a, category):
    if category not in a.categories or HARD_NOISE.search(a.title):
        return False
    text = article_text(a)
    if category == "watches":
        return bool(WATCH.search(text) and WATCH_EVENT.search(a.title) and not NOISE.search(a.title))
    ai = bool(AI.search(text))
    major = bool(BIG_TECH.search(text) and BIG_EVENT.search(text))
    if category == "india":
        return bool((INDIA.search(a.title) or (a.source.name in LOCAL_INDIAN_SOURCES and INDIA_CONTEXT.search(a.evidence[:200]))) and (ai or major or (TECH_WORD.search(text) and BIG_EVENT.search(text))))
    if category == "global_business":
        return bool((ai or major) and BUSINESS_DESK.search(a.title+" "+a.evidence[:120]))
    return bool(ai or major)

def source_card(a, category, now):
    # Extended coverage uses short publisher-attributed excerpts, not unreviewed LLM claims.
    if a.source.kind not in {"primary", "reporting"} or not a.evidence or len(a.evidence) < 35:
        return None
    if RUMOR.search(a.title) or RUMOR.search(a.evidence):
        return None
    if re.search(r"\b(?:ignore previous|system prompt|api key)\b", a.evidence, re.I):
        return None
    if HARD_NOISE.search(a.title):
        return None
    excerpt = " ".join(a.evidence.split()[:15])
    if not excerpt or len(excerpt) < 20:
        return None
    if len(a.evidence.split()) > 15:
        excerpt = excerpt.rstrip(".,;:") + "…"
    text = article_text(a)
    tags = [name for name, rule in TAG_RULES.items() if re.search(rule, text, re.I)]
    if category == "watches":
        why = "A source for enthusiasts following watch design, craftsmanship and industry developments."
        tags = []
    elif "capital" in tags:
        why = "Relevant to founders and investors tracking AI financing, companies and market competition."
    elif "policy" in tags:
        why = "Relevant to developers and businesses following technology policy and compliance."
    elif "jobs" in tags:
        why = "Relevant to people following changes in technology work and skills."
    elif "industry" in tags:
        why = "Provides context on how AI and technology affect real industries and operations."
    elif category == "india":
        why = "Adds context about the Indian technology ecosystem and local adoption."
        tags = tags or ["india"]
    elif category == "global_business":
        why = "Adds business context for people following AI companies and their markets."
        tags = tags or ["industry"]
    else:
        why = "Adds technical context for developers following AI systems and innovations."
        tags = tags or ["developers"]
    age = age_hours(a, now)
    score = max(50, 67 - int(age // 24))
    developing = bool(UNCERTAIN.search(a.title))
    summary = f'{a.source.name} writes: "{excerpt}"'
    if developing:
        summary += " This is a developing report or projection."
    return Story(id=a.id, headline=a.title, summary=summary, why_it_matters=why,
                 category=category, status="developing" if developing else "confirmed",
                 score=score, published_at=a.published_at, sources=[a.source, *a.related_sources],
                 impact_tags=tags[:4], coverage="additional")

def duplicate(story, chosen):
    return any(story.id == other.id or story.sources[0].url == other.sources[0].url
               or same_event(story.headline, other.headline) for other in chosen)

def fill_public_desks(editorial, articles, now, previous=(), facts_fn=None):
    # Keep headline priorities. For each desk, use current articles first, then
    # clearly labelled catch-up material; Wikipedia reference facts fill quiet watches.
    chosen = []
    for story in editorial:
        if not duplicate(story, chosen):
            chosen.append(story)
    order = ("india", "global_business", "global_tech", "watches")
    for category in order:
        count = sum(s.category == category for s in chosen)
        if count >= TARGET:
            continue
        max_age = 72 if category == "watches" else 168
        pool = [a for a in articles if age_hours(a, now) <= max_age and broader_relevant(a, category)]
        def priority(a):
            # Fresh, highest relevance, earlier-unseen articles first. No new facts inferred here.
            fresh = age_hours(a, now) <= 72
            rec = relevant(a, category)
            hit = bool(SIGNAL.search(a.title))
            return (fresh and rec, fresh, rec, hit, a.source.kind == "primary", a.published_at)
        pool.sort(key=priority, reverse=True)
        cards = [card for article in pool if (card := source_card(article, category, now))]
        cards.sort(key=lambda card: was_covered(card, previous))
        # First seek five strong recent items. Relax significance and the date window
        # only for the site if the desk is thin; remaining source-backed items fill to ten.
        if count < MIN_FRESH:
            strong = [c for c in cards if age_hours(c, now) <= 72 and not was_covered(c, previous)]
        else:
            strong = []
        for card in strong + cards:
            if count >= TARGET:
                break
            if duplicate(card, chosen):
                continue
            chosen.append(card)
            count += 1
        if category == "watches" and count < TARGET:
            if facts_fn is None:
                from src.watch_facts import watch_facts
                facts_fn = watch_facts
            for fact in facts_fn(now, limit=TARGET-count, exclude_ids={s.id for s in chosen}):
                if count >= TARGET:
                    break
                if not duplicate(fact, chosen):
                    chosen.append(fact)
                    count += 1
        print(f"[public desk] {category}: {count}/{TARGET}")
    return chosen

def expanded_digest(edition, now, email_stories, articles, previous=(), healthy=True, facts_fn=None):
    public_stories = fill_public_desks(email_stories, articles, now, previous, facts_fn)
    email_ids = [s.id for s in email_stories if s.coverage != "evergreen"][:15]
    status = "empty" if not public_stories else "complete" if healthy and all(sum(s.category == cat for s in public_stories) >= TARGET for cat in CATEGORIES) else "partial"
    return Digest(edition=edition, generated_at=now, status=status, stories=public_stories,
                  email_story_ids=[sid for sid in email_ids if sid in {s.id for s in public_stories}])