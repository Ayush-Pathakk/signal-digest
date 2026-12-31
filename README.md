# Signal Digest

An India-first AI and technology newsroom inspired by the editorial judgment of TBPN. It covers meaningful global AI developments, AI business, Indian AI and tech, and the watch industry. There is no automatic social posting or video scripting.

**Public edition:** https://ayush-pathakk.github.io/signal-digest/ (free noncommercial prototype; migrate to commercial-friendly hosting before monetization).

## How it works

1. Curated RSS and official sources are fetched concurrently. Every candidate has an original source, a published date and a bounded evidence excerpt. Untrusted article text cannot instruct the agents.
2. Four specialist CrewAI crews screen their own beats and select **up to 10** stories each. The deterministic gates reject stale, unrelated or promotional stories. The editorial rubric scores impact (30), novelty (20), relevance (20), credibility (20) and timeliness (10).
3. The editor removes repeat events, selects up to 15 across beats for the email, and rejects unsupported stories. Credibly reported developing stories are explicitly labelled; no rumor is presented as confirmed.
4. The public edition targets ten stories per desk: first the selected editorial headlines, then real publisher-attributed coverage from up to seven days earlier for sparse AI desks. Published dates remain visible. If fewer than five editorial stories qualify, the site deliberately includes real recent arXiv preprints (with attributed contribution excerpts), official architecture/model releases, verified funded-startup watchlists (up to five, funding is not a job opening), cases and industry insights. Funding and architecture look back up to 30 days; credible investment rumours are visibly unconfirmed. The watches desk fills quiet days with rotating Wikipedia-linked evergreen horology facts, never labelled breaking news. The email remains the top 15 editorial selections only. SQLite retains 30 days of email story fingerprints.
5. Story Memory archives source-linked reports across daily editions, excluding evergreen facts and composite watchlists. Search by name or topic; related reports are based on shared named entities and are not claims of causation. Startup Radar extracts named, source-backed funding events from fetched articles and the edition, retaining company timelines. Publication dates are not necessarily funding-close dates; funding is not proof of hiring. Neither requires additional LLM calls.
6. The local Streamlit editor lets Ayush choose an available headline before requesting English drafts: five X posts/day; four LinkedIn posts/week (Mon, Tue, Thu, Fri); one Medium deep dive/week (Sun). Nothing is posted automatically.

The system uses a real CrewAI Flow for orchestration, four specialist Crews and an editor Crew, with a separate on-demand writing Crew. Groq supplies inference. Structured Pydantic schemas plus deterministic checks reject invented IDs, citations, unsupported numbers and missing evidence anchors. These checks reduce risk, but they do not guarantee truth; readers should check original sources. Cross-publisher and historical duplicate matching is lexical, not a perfect semantic event matcher.

## Run locally (Windows or Linux)

Use Python 3.11. From the project root:

    python -m venv .venv
    .venv\Scripts\activate
    python -m pip install -r requirements.txt

On Linux/macOS activate with:

    source .venv/bin/activate

Copy .env.example to .env and fill your own free Groq key and existing Gmail credentials. Never commit .env. For local drafting alone, only the Groq key is required.

    python main.py
    python -m streamlit run editor.py --server.address 127.0.0.1

The first command fetches today's edition (no email by default). Use --refresh to rerun it, or --email to explicitly email it once. The editor can read the current local JSON or refresh from GitHub. Generated drafts remain local and appear in the UI.

## Public website

    cd web
    npm ci
    npm run dev

The read-only React site uses web/public/digest.json, story-memory.json and startup-radar.json. Eight pages: Home, Global AI Tech, Global AI Business, India, AI Impact, Watches, Story Memory and Startup Radar. No API key or writing endpoint is in the browser. It refreshes the daily snapshot, keeps the latest edition visible with its actual date until the next run, and labels additional coverage and evergreen facts.

## Deployment

GitHub Pages is configured for a free static prototype. The Pages workflow builds on UI changes and the daily workflow explicitly rebuilds the website after the snapshot changes. No server-side model credentials are deployed to the site.

## Daily run

GitHub Actions runs at 03:30 UTC (09:00 IST). GitHub may start scheduled jobs late. The existing repository secrets GROQ_API_KEY, GMAIL_USER, GMAIL_APP_PASSWORD and RECIPIENT_EMAIL are used. The job commits the public digest, intelligence archives and minimal SQLite history. It never publishes social posts.

## Coverage and limitations

News coverage depends on available RSS feeds, public source links, publisher dates and free API quota. Direct X API requests are paid. The free MVP includes credible X links in curated reports and attempts one bounded Groq browser-search discovery per run. Only public statements whose exact X post and author are checked via the public embed endpoint are considered; they are attributed and labelled developing. Coverage is best effort, not a comprehensive live X firehose. Rumors from untrusted accounts are excluded. If a feed is blocked, invalid or undated it is skipped. The free quota, number of stories, source coverage and latency can vary.

## Tests

    python -m unittest discover -s tests -v

Frontend:

    cd web
    npm test
    npm run build

Only actual source-linked daily editions are published. Tests use clearly synthetic fixtures and never send mail or post externally.