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

The public React site uses web/public/digest.json, story-memory.json and startup-radar.json. Landing, Daily Edition, Global AI Tech, Global AI Business, India, AI Impact, Watches, Story Memory, Startup Radar, My Briefing, optional Google login/signup, interests, and privacy. No API key or writing endpoint is in the browser. It refreshes the daily snapshot, keeps the latest edition visible with its actual date until the next run, and labels additional coverage and evergreen facts.

## Deployment

GitHub Pages is configured for a free static prototype. The Pages workflow builds on UI changes and the daily workflow explicitly rebuilds the website after the snapshot changes. No server-side model credentials are deployed to the site.

## Daily run

GitHub Actions runs at 03:30 UTC (09:00 IST). GitHub may start scheduled jobs late. The existing repository secrets GROQ_API_KEY, GMAIL_USER, GMAIL_APP_PASSWORD and RECIPIENT_EMAIL are used. The job validates and stages the public digest, intelligence archives, compact homepage index, run health and SQLite history before reserving and sending the daily email. It never publishes social posts.

## Coverage and limitations

News coverage depends on available RSS feeds, public source links, publisher dates and free API quota. Direct X API requests are paid. The free MVP includes credible X links in curated reports and attempts one bounded Groq browser-search discovery per run. Only public statements whose exact X post and author are checked via the public embed endpoint are considered; they are attributed and labelled developing. Coverage is best effort, not a comprehensive live X firehose. Rumors from untrusted accounts are excluded. If a feed is blocked, invalid or undated it is skipped. The free quota, number of stories, source coverage and latency can vary.

## Tests

    python -m unittest discover -s tests -v

Frontend:

    cd web
    npm test
    npm run build

Only actual source-linked daily editions are published. Tests use clearly synthetic fixtures and never send mail or post externally.
## Production operations

- The daily job runs offline regression checks before fetching sources. The Dec 31 isolated no-email QA run processed 687 source records, produced 40 dated/reference cards (2 editorial selections), handled 1 failed model call out of 6, and passed the publication gate in 149.52 seconds. Three unavailable publisher endpoints (Microsoft, GitHub and Entrackr) were then corrected and individually tested with real dated articles. This is a dry run, not the scheduled production run. Each publisher gets bounded timeouts, at most one retry on transient HTTP/network errors, and publisher-domain redirect validation. Groq quota failures use the established source-attributed fallback; models are not retried indefinitely.
- The factuality gate checks exact evidence anchors, quantities with currency/scale/units, strong named-entity signals, denials and uncertainty. The fixed contrast-pair tests are synthetic guardrail regressions, **not** a measured accuracy score on live news. The publication gate also checks source identity, unique IDs, dates and email eligibility. No dated reporting or invalid output preserves the last known good edition and records failure rather than publishing evergreen filler as news.
- Archives are staged and validated before publication. Git persists the bundle in one commit. The daily news pages fetch a compact index instead of full history; Story Memory and Startup Radar fetch their full archive only on navigation. This is suitable for early usage, not unlimited history; move to indexed storage or date-partitioned assets when archive downloads become material.
- [Newsroom status](https://ayush-pathakk.github.io/signal-digest/#status) displays the latest measured run, feed failures, model calls, publication status and delivery outcome. The initial baseline is explicitly unmeasured. The raw health.json includes stage timings, accepted/rejected scout counts and provider-reported token usage where available; no credentials, prompts or personal email addresses.
- GitHub Actions commits a delivery reservation before SMTP. A subsequent attempt for the same edition cannot reserve again. If a run crashes or SMTP outcome is ambiguous, the state is reserved/attempting/uncertain: do not rerun the email or clear the claim until the recipient and SMTP logs are checked. A `sent` state means SMTP accepted the request, not guaranteed inbox delivery. The local `--email` option is guarded by its local DB only; do not use it against a stale checkout in parallel with the scheduled job.

### Runbook

1. Open Actions and the status page. A partial edition with some unavailable feeds is expected; a failed run leaves the prior edition and displays its date. If source failure persists, identify the feed from health.json and verify its publisher URL rather than allowing untrusted redirects.
2. Check the Quality Checks workflow on every code push. On regression failure, fix or revert the code and rerun offline tests before permitting another daily edition.
3. A Git push failure before reservation persistence means no SMTP send is attempted. Never force-push; reconcile the changed main branch and inspect the delivery table and run logs first. Recover the previous edition via the known-good Git revision if necessary.
4. If a paid API is needed later, first measure model failure rates, tokens, source coverage and publishing delays. No paid service is required or enabled for this MVP.

### Release limitations

A successful dry run does not prove the next GitHub schedule, external RSS availability, real inbox delivery or editorial accuracy. Public hosting and free APIs provide no guaranteed SLA. Review a human-labelled random sample of stories weekly; report factual and coverage errors separately. This project is hardened for free-tier operation, not a guaranteed 10/10 production SLA.


## Reader product and accounts

The landing page introduces the public newsroom. Guests can choose interests and roles, set a reading budget, save stories, mark reading progress, follow terms, and catch up using the public story archive. These controls are deterministic and do not call any language model. Preferences remain in the reader's browser; guest and signed-in account storage are separated. Dark mode is also stored locally.

Google-only login uses Firebase Authentication on the Spark (no-cost) plan. Configure an owner's Firebase web app, enable Google as a sign-in provider and authorize the public website's hostname in Authentication settings. Set the four public web SDK configuration values from web/.env.example as GitHub Actions repository variables (also available to local Vite via web/.env.local). Never use a service account, OAuth client secret, or admin key in frontend config. Both Pages deployment workflows receive these public variables. If any value is missing, the login and signup pages explicitly provide guest access without collecting credentials. Firebase cloud synchronization is intentionally disabled; local reader data never uploads automatically. Optional owner-only Firestore rules are included for a future opt-in sync feature.

Once the owner configures the project, verify Google sign-in and logout with a real consenting test user, correct account-scoped preferences, and public guest access. No billing account is required for Spark; do not switch to a paid plan without separate approval.
