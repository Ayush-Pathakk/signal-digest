from dataclasses import dataclass

@dataclass(frozen=True)
class Feed:
    name: str
    url: str
    hosts: tuple[str, ...]
    categories: tuple[str, ...]
    kind: str = "reporting"

TECH = ("global_tech", "india")
BUSINESS = ("global_business", "india")
GLOBAL = ("global_tech", "global_business", "india")
INDIA = ("india",)
WATCH = ("watches",)

FEEDS = (
    Feed("arXiv research papers", "https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.CL&sortBy=submittedDate&sortOrder=descending&max_results=35", ("arxiv.org",), ("global_tech",), "primary"),
    Feed("OpenAI News", "https://openai.com/news/rss.xml", ("openai.com",), GLOBAL, "primary"),
    Feed("Google AI", "https://blog.google/technology/ai/rss/", ("blog.google",), GLOBAL, "primary"),
    Feed("Google DeepMind", "https://deepmind.google/blog/rss.xml", ("deepmind.google", "deepmind.com"), TECH, "primary"),
    Feed("Hugging Face", "https://huggingface.co/blog/feed.xml", ("huggingface.co",), TECH, "primary"),
    Feed("NVIDIA Blog", "https://blogs.nvidia.com/feed/", ("blogs.nvidia.com", "nvidia.com"), GLOBAL, "primary"),
    Feed("Microsoft Blog", "https://blogs.microsoft.com/feed/", ("blogs.microsoft.com", "microsoft.com"), GLOBAL, "primary"),
    Feed("GitHub Blog", "https://blog.github.com/feed/", ("github.blog", "blog.github.com"), TECH, "primary"),
    Feed("MIT Technology Review AI", "https://www.technologyreview.com/topic/artificial-intelligence/feed/", ("technologyreview.com",), TECH),
    Feed("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", ("techcrunch.com",), GLOBAL),
    Feed("TechCrunch Enterprise", "https://techcrunch.com/category/enterprise/feed/", ("techcrunch.com",), GLOBAL),
    Feed("TechCrunch Startups", "https://techcrunch.com/category/startups/feed/", ("techcrunch.com",), GLOBAL),
    Feed("Crunchbase News", "https://news.crunchbase.com/feed/", ("news.crunchbase.com",), BUSINESS),
    Feed("TechCrunch Fundraising", "https://techcrunch.com/category/fundraising/feed/", ("techcrunch.com",), BUSINESS),
    Feed("EU-Startups", "https://www.eu-startups.com/feed/", ("eu-startups.com",), BUSINESS),
    Feed("Tech.eu", "https://tech.eu/feed/", ("tech.eu",), BUSINESS),
    Feed("TechCrunch Venture", "https://techcrunch.com/category/venture/feed/", ("techcrunch.com",), BUSINESS),
    Feed("VentureBeat AI", "https://venturebeat.com/category/ai/feed/", ("venturebeat.com",), GLOBAL),
    Feed("Ars Technica", "https://arstechnica.com/feed/", ("arstechnica.com",), GLOBAL),
    Feed("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", ("theverge.com",), GLOBAL),
    Feed("Wired", "https://www.wired.com/feed/rss", ("wired.com",), GLOBAL),
    Feed("CNBC Technology", "https://www.cnbc.com/id/19854910/device/rss/rss.html", ("cnbc.com",), BUSINESS),
    Feed("Inc42", "https://inc42.com/feed/", ("inc42.com",), INDIA),
    Feed("Entrackr", "https://entrackr.com/rss", ("entrackr.com",), INDIA),
    Feed("MediaNama", "https://www.medianama.com/feed/", ("medianama.com",), INDIA),
    Feed("Economic Times Tech", "https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms", ("economictimes.indiatimes.com",), INDIA),
    Feed("Analytics India Magazine", "https://analyticsindiamag.com/feed/", ("analyticsindiamag.com",), INDIA),
    Feed("Mint Technology", "https://www.livemint.com/rss/technology", ("livemint.com",), INDIA),
    Feed("Business Standard Technology", "https://www.business-standard.com/rss/technology-108.rss", ("business-standard.com",), INDIA),
    Feed("Moneycontrol Technology", "https://www.moneycontrol.com/rss/technology.xml", ("moneycontrol.com",), INDIA),
    Feed("Fratello", "https://www.fratellowatches.com/feed/", ("fratellowatches.com",), WATCH),
    Feed("Hodinkee", "https://www.hodinkee.com/articles/rss", ("hodinkee.com",), WATCH),
    Feed("Time+Tide", "https://timeandtidewatches.com/feed/", ("timeandtidewatches.com",), WATCH),
    Feed("Monochrome Watches", "https://monochrome-watches.com/feed/", ("monochrome-watches.com",), WATCH),
    Feed("aBlogtoWatch", "https://www.ablogtowatch.com/feed/", ("ablogtowatch.com",), WATCH),
    Feed("Worn & Wound", "https://wornandwound.com/feed/", ("wornandwound.com",), WATCH),
    Feed("WatchTime", "https://www.watchtime.com/feed/", ("watchtime.com",), WATCH),
)

# X links are accepted only when actually present in a curated report or
# independently supplied via a verified source. This avoids paid X API calls.
TRUSTED_X_HANDLES = {
    "sama", "openai", "anthropicai", "darioamodei", "demishassabis",
    "googledeepmind", "nvidia", "satyanadella", "sundarpichai", "karpathy",
    "ylecun", "ilyasut", "emollick", "swyx", "simonw", "techmeme",
    "indiabuilds", "indiaai", "sarvamai", "krutrim", "nandan_nilekani",
    "matt_turck", "theinformation", "theverge", "techcrunch", "inc42"
}