# AI News Agent

> An autonomous news curation agent that reads 100+ articles daily, ranks them with an LLM, and delivers a curated digest to your inbox — before you wake up.

**Built with Python · Groq · SQLite · GitHub Actions · Streamlit**

---

## The Problem

Staying current in AI/tech requires scanning dozens of sources daily. Most of what you find is noise — listicles, tutorials, promotional fluff. The signal — funding rounds, exec drama, policy shifts, model releases — gets buried.

This agent does that filtering for you. Autonomously. Every morning.

---

## What It Does

```
RSS Feeds (12 sources)
        ↓
   Fetch & Dedup
        ↓
  Keyword Gate (cheap)
        ↓
   LLM Scoring (1–10)
        ↓
   Top 10 Articles
        ↓
  HTML Newsletter
        ↓
    Email @ 9 AM IST
```

1. **Fetches** 100+ articles from curated RSS feeds (Techmeme, Stratechery, TechCrunch, Hacker News, Ars Technica, and more)
2. **Deduplicates** by URL at insert time — no article enters the DB twice
3. **Gates** with a keyword filter to eliminate ~70% of candidates before touching the LLM
4. **Scores** each remaining article 1–10 using Groq's `gpt-oss-120b` — ranking insider drama, big-money moves, and policy shifts above generic tech news
5. **Generates** a styled HTML newsletter with clickable sources
6. **Emails** it via Gmail SMTP
7. **Persists** its state by committing the SQLite database back to the repo after each run
8. **Runs** on GitHub Actions daily at 3:30 UTC (9:00 AM IST)

---

## Architecture Decisions

### Why RSS, not scraping
Legally clean, structurally stable, and never breaks when a site redesigns. Feeds are the contract; HTML is a moving target.

### Why SQLite, not Postgres
The dataset is bounded (<10K rows), single-writer, and needs zero infrastructure. SQLite is a file, not a service. The right tool for this scale.

### Why Groq, not OpenAI
Free tier: 1,000 requests/day. Latency: ~200 tokens/sec. For a project running 26 requests per day, this is more than sufficient. Paying for GPT-4 would add cost without adding quality at this task.

### Why two-stage filtering
An LLM call costs ~$0.0001 and ~800ms. A keyword match costs nothing and ~1ms. Running 100 articles through the LLM is wasteful when 70% can be eliminated by simple string matching. The gate runs first; the LLM runs on survivors.

### Why GitHub Actions, not a VPS
The workload is 90 seconds/day. Renting a server for that is absurd. GitHub Actions provides free compute, native cron, and secret management. Zero ops.

### Why the DB commits itself back
GitHub Actions runners are ephemeral — fresh machine every run. Without persistence, the agent would re-send the same articles daily. After each run, the workflow commits the updated SQLite file back to the repo. Simple, effective, no external database needed.

---

## Stack

| Layer | Technology | Why |
|-------|------------|-----|
| Runtime | Python 3.11 | Fast to write, rich ecosystem |
| Fetching | `feedparser` | Battle-tested RSS parsing |
| Storage | SQLite | Zero-config, ACID, file-based |
| LLM | Groq (`gpt-oss-120b`) | Free tier, fastest inference available |
| Email | Gmail SMTP + `smtplib` | Built into Python stdlib |
| Scheduling | GitHub Actions | Free cron, free compute, zero ops |
| UI | Streamlit | 80 lines for a full dashboard |
| Secrets | GitHub Secrets + `.env` | Standard, secure, free |

---

## Failure Modes We Handle

| Failure | Mitigation |
|---------|------------|
| RSS feed returns 0 entries | Per-source try/except; other feeds continue |
| Groq rate limit or network error | Exponential backoff, 3 retries per article |
| LLM returns malformed JSON | `response_format={"type": "json_object"}` + parse guard |
| Fewer than 10 articles score high | Backfill with score ≥ 4 to guarantee full digest |
| Gmail auth failure | Sanitize App Password (strip whitespace), fail loudly |
| SQLite file missing on fresh runner | `os.makedirs()` in `init_db()` |
| Duplicate articles across feeds | `UNIQUE` constraint on URL |
| Same article emailed twice | Two pruning windows: articles expire in 2 days, sent-history in 3 |
| Workflow silently succeeds with 0 articles | `sys.exit(1)` forces the run to show red |

---

## Project Structure

```
ai-news-agent/
├── .github/
│   └── workflows/
│       └── daily.yml          # GitHub Actions cron
├── src/
│   ├── config.py              # Feeds, models, env vars
│   ├── db.py                  # SQLite init + queries
│   ├── fetch.py               # RSS fetching + dedup
│   ├── filter.py              # Keyword gate + LLM scoring
│   ├── generate.py            # Newsletter HTML generation
│   └── mailer.py              # SMTP delivery
├── data/
│   └── news.db                # SQLite (committed back each run)
├── app.py                     # Streamlit dashboard
├── main.py                    # Pipeline entrypoint
├── requirements.txt
└── .env                       # Local secrets (never committed)
```

---

## Setup

### Local development

```bash
git clone https://github.com/Ayush-Pathakk/signal-digest.git
cd ai-news-agent
python -m venv info
info\Scripts\activate  # Windows
pip install -r requirements.txt
```

Create `.env`:

```env
GROQ_API_KEY=your_key
GMAIL_USER=you@gmail.com
GMAIL_APP_PASSWORD=your_16_char_app_password
RECIPIENT_EMAIL=you@gmail.com
```

Run:

```bash
python main.py
```

Dashboard:

```bash
streamlit run app.py
```

### Deployment

1. Push repo to GitHub
2. Add the same four values as **Repository Secrets** (Settings → Secrets and variables → Actions)
3. Ensure the workflow has `permissions: contents: write` (so the bot can commit the DB back)
4. Trigger manually: **Actions → Daily Newsletter → Run workflow**

Cron fires daily at `30 3 * * *` (UTC).

---

## Metrics

| Metric | Value |
|--------|-------|
| Sources | 12 RSS feeds |
| Articles fetched per run | 100+ |
| Articles scored per run | ~25 (post-gate) |
| Articles delivered | 10 |
| End-to-end runtime | ~90 seconds |
| Infrastructure cost | **$0/month** |
| Manual intervention | **None** |

---

## What I'd Build Next

- **Feedback loop** — track email opens and link clicks via UTM parameters, feed back into the scoring prompt as few-shot examples
- **Multi-platform output** — same pipeline, different generation prompts for LinkedIn, X threads, and Reel scripts
- **Turso migration** — replace the commit-back-DB hack with a hosted SQLite for true multi-writer support
- **Per-user digests** — let subscribers pick topic weights (funding-heavy, research-heavy, policy-heavy)
- **Embedding-based dedup** — catch the same story with different headlines using `sentence-transformers`

---

## License

MIT

---

## Author

**Ayush Pathak**
[GitHub](https://github.com/Ayush-Pathakk) · [Email](mailto:ayush.teva@gmail.com)

*Built as a college project. Running in production ever since.*
