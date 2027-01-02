"""Slow-news-day discovery: actual papers, source-backed architectures and funding."""
from datetime import timedelta
from hashlib import sha256
import re
from urllib.parse import urlsplit

from src.models import Story, Source
from src.filter import AI, INDIA, RUMOR, TAG_RULES, age_hours, article_text

ARCH = re.compile(r"\b(?:architectur\w*|model[s]?|open.source|framework|inference engine|agent sdk|training|checkpoint)\b", re.I)
PAPER_TOPICS = {
    "architecture": r"\b(?:architectur\w*|transformer[s]?|language model[s]?|neural network[s]?|model[s]?)\b",
    "agents": r"\b(?:agent[s]?|agentic|tool.use|reasoning|planning)\b",
    "vision": r"\b(?:vision|image[s]?|multimodal|robot\w*|embodied|3d)\b",
    "evaluation": r"\b(?:benchmark[s]?|evaluat\w*|robustness|safety|verification|security)\b",
    "efficiency": r"\b(?:inference|compression|quantization|efficien\w*|training|compute)\b",
}
FUNDING = re.compile(r"\b(?:raises?|raised|secures?|secured|bags?|bagged|lands?|landed|closes?|closed|collects?|collecte[ds])\b", re.I)
ROUND = re.compile(r"\b(?:pre.seed|seed|series\s+[a-h]|funding round|financing round|venture round|investment round)\b", re.I)
AMOUNT = re.compile(r"(?:[$₹€£]\s*\d+(?:[.,]\d+)*(?:\s*(?:billion|million|crore|lakh|bn|mn|m|b))?|(?:Rs\.?|INR|USD)\s*\d+(?:[.,]\d+)*\s*(?:billion|million|crore|lakh|bn|mn|m|b)?|\b\d+(?:[.,]\d+)*\s*(?:million|billion|crore|lakh)\b)", re.I)
BUSINESS_CONTEXT = re.compile(r"\b(?:startup[s]?|funding|financing|seed|series|venture|round|capital|raised)\b", re.I)
INCOMPLETE = re.compile(r"\b(?:plans?|aims?|seeks?|seeking|in talks|reportedly|considering|could raise|may raise|might raise|to raise|targets?|expected)\b", re.I)
INDIAN_PUBLISHERS = {"Inc42","Entrackr","MediaNama","Economic Times Tech","Analytics India Magazine","Moneycontrol Technology","Mint Technology","Business Standard Technology"}
NOT_STARTUP = re.compile(r"\b(?:fund[s]?|fund manager[s]?|venture capital firm|vc firm|investment firm|private equity|government|bank[s]?|startups|sector|industry)\b", re.I)

def is_paper(article):
    return (urlsplit(article.source.url).hostname or "").lower() in {"arxiv.org","www.arxiv.org"} and urlsplit(article.source.url).path.startswith("/abs/")

def paper_key(article):
    return re.sub(r"v\d+$","",urlsplit(article.source.url).path)

def paper_topic(article):
    text=article.title+" "+article.evidence
    return next((name for name, pattern in PAPER_TOPICS.items() if re.search(pattern,text,re.I)), "research")

def extract_contribution(text):
    lines = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    candidates=[s for s in lines if re.search(r"\b(?:we propose|we introduce|we present|we develop|we extend|our method|our approach|this paper|we show)\b",s,re.I)]
    sentence=(candidates or lines or [""])[0]
    snippet=" ".join(sentence.split()[:18]).rstrip(".,;:")
    if len(sentence.split())>18:
        snippet+="…"
    return snippet

def research_features(articles,now,limit=3):
    eligible=[a for a in articles if is_paper(a) and age_hours(a,now)<=14*24 and len(a.evidence)>=60]
    eligible.sort(key=lambda a:(bool(re.search(r"\b(?:we propose|we introduce|we present|we develop|we extend)\b",a.evidence,re.I)),a.published_at),reverse=True)
    picked=[];keys=set();topics=set()
    for diverse in (True,False):
        for a in eligible:
            key=paper_key(a);topic=paper_topic(a)
            if key in keys or (diverse and topic in topics):
                continue
            contribution=extract_contribution(a.evidence)
            if len(contribution)<25:
                continue
            why={
              "architecture":"A paper to read when comparing model architecture and training choices.",
              "agents":"A research lead for engineers designing or evaluating agent systems.",
              "vision":"A research lead for vision, multimodal or embodied-AI engineers.",
              "evaluation":"A paper to inspect for evaluation methodology and reliability claims.",
              "efficiency":"A research lead for people studying AI compute, training and inference efficiency.",
              "research":"A technical research lead to investigate in the linked paper."
            }[topic]
            picked.append(Story(id=sha256(key.encode()).hexdigest()[:16],headline=a.title,
                summary=f'Authors’ contribution (abstract excerpt): "{contribution}" Preprint; results are the authors’ claims, not independently verified.',
                why_it_matters=why,category="global_tech",status="confirmed",score=66,
                published_at=a.published_at,sources=[Source(name="arXiv research paper",url=a.source.url,kind="primary")],
                impact_tags=["developers"],coverage="additional",feature="research_paper"))
            keys.add(key);topics.add(topic)
            if len(picked)>=limit:
                return picked
    return picked

def funding_candidate(a,now):
    if age_hours(a,now)>30*24 or a.source.kind not in {"primary","reporting"}:
        return None
    title=a.title
    hit=FUNDING.search(title)
    if not hit or INCOMPLETE.search(title) or RUMOR.search(title) or is_paper(a) or re.search(r"\b(?:and listen|mega.raise|after its last|for late.stage startups|for early.stage startups|investors raise|founders raise|veterans raise)\b",title,re.I):
        return None
    # A total across a period or several rounds is not a single funding event.
    remainder = title[hit.end():].strip()
    amount_prefix = AMOUNT.match(remainder)
    tail = remainder[amount_prefix.end():].strip(" ,") if amount_prefix else remainder
    if re.match(r"(?:in (?:less than |under |just |the last |the past )?\d+\s*(?:months?|years?|weeks?|days?)|"
                r"in 20\d{2}\b|to date|in total|total raised|total funding|cumulative funding|"
                r"over (?:the |its )?(?:past |last )?\d+\s*(?:months?|years?|weeks?)|"
                r"across (?:multiple|several|two|three|\d+) rounds)\b", tail, re.I):
        return None
    text=article_text(a)
    if not AI.search(title+" "+a.evidence[:180]) or not BUSINESS_CONTEXT.search(text):
        return None
    amount=AMOUNT.search(title); rnd=ROUND.search(title)
    if not amount and not rnd:
        return None
    name=title[:hit.start()].strip(" :–—,-")
    name=re.sub(r"^(?:exclusive|breaking|update|[A-Za-z ]+ startup)\s*:\s*","",name,flags=re.I)
    name=re.sub(r"^Backed by [^,]+,\s*","",name,flags=re.I)
    name=re.sub(r"^(?:[A-Za-z -]+-based|[A-Za-z]+[’\x27]s)\s+","",name,flags=re.I)
    name=re.sub(r"^(?:(?:AI|Indian|robotics|inference|AI search|AI-native)\s+)*startup\s+|^AI company\s+","",name,flags=re.I)
    name=re.sub(r"\s+(?:has|have)$","",name,flags=re.I)
    if name.lower().strip() in {"ai","indian ai","indian artificial intelligence","global ai","startup funding","ai funding","india ai","ai sector","ai ecosystem"} or not 2<=len(name)<=70 or NOT_STARTUP.search(name) or re.search(r"\b(?:how|why|which|what|in 2026|funding in)\b",name,re.I):
        return None
    info=" / ".join(x.group().strip() for x in (amount,rnd) if x) or "funding round"
    return name,info

def funding_watchlist(articles,now,category="global_business",limit=5):
    candidates=[]
    for a in articles:
        result=funding_candidate(a,now)
        if not result:
            continue
        local=bool(INDIA.search(a.title) or a.source.name in INDIAN_PUBLISHERS and INDIA.search(a.evidence[:200]))
        if category=="india" and not local:
            continue
        if category=="global_business" and local:
            continue
        candidates.append((a,*result))
    candidates.sort(key=lambda row:row[0].published_at,reverse=True)
    unique=[];names=set()
    for article,name,info in candidates:
        normalized=re.sub(r"\W+","",name.lower())
        if normalized in names:
            continue
        names.add(normalized);unique.append((article,name,info))
        if len(unique)==limit:
            break
    if not unique:
        return None
    n=len(unique)
    prefix="Indian AI" if category=="india" else "AI"
    summary="; ".join(f"{name}: {info} (reported {a.published_at.date().isoformat()})" for a,name,info in unique)+". Recent published funding announcements (last 30 days)."
    return Story(id=sha256((category+"|"+"|".join(a.id for a,_,_ in unique)).encode()).hexdigest()[:16],
        headline=f"{n} recently funded {prefix} startup{'s' if n!=1 else ''} to explore",
        summary=summary,why_it_matters="Funding is a useful lead for researching companies. Check each startup’s official careers page; funding is not evidence of open jobs.",
        category=category,status="confirmed",score=67,published_at=unique[0][0].published_at,
        sources=[Source(name=f"{name} — {a.source.name}",url=a.source.url,kind=a.source.kind) for a,name,_ in unique],
        impact_tags=["capital","jobs"]+(["india"] if category=="india" else []),
        coverage="additional",feature="funding_watch")

def source_feature(article,category):
    text=article_text(article)
    if article.source.kind=="primary" and ARCH.search(article.title) and AI.search(text):
        return "architecture"
    if re.search(r"\b(?:case stud(?:y|ies)|case report|deployed|deployment|implementation|adoption|rollout)\b",article.title+" "+article.evidence[:140],re.I):
        return "case_study"
    if re.search(r"\b(?:impact|policy|regulation|research|industry|forecast|outlook|trends?|workforce|analysis)\b",article.title,re.I):
        return "industry_insight"
    return "news"
