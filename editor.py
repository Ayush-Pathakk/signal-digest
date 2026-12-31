"""Local-only, manually triggered editorial workspace for Signal Digest."""
import streamlit as st

from src.writer import (
    CATEGORY_LABELS, DAY_PLANS, PLATFORMS, PURPOSES, Digest, DraftError,
    fetch_digest, generate_draft, local_only, newest_digest, read_digest, today_ist,
)

st.set_page_config(page_title="Signal Digest | Local Editorial Desk", layout="wide")

st.markdown("""
<style>
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {background:#e9e4dc;color:#38271f;}
.stMain, .stMarkdown, .stText {color:#38271f;}
h1,h2,h3,h4,[data-testid="stHeading"] {color:#0a4736!important;}
[data-testid="stCaptionContainer"],small {color:#735346!important;}
[data-testid="stTextArea"] textarea, [data-testid="stTextInput"] input {background:#f7f1e7;color:#38271f;border:1px solid #c7a353;}
[data-baseweb="select"] > div, [data-baseweb="popover"], [role="listbox"], [role="option"] {background:#f7f1e7;color:#38271f;}
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {color:#0a4736!important;font-weight:600;}
.stButton button, .stLinkButton a {color:#0a4736!important;background:#f7f1e7!important;border:1px solid #b2512a!important;}
.stButton button[kind="primary"] {color:#fff6e9!important;background:#0a4736!important;border:1px solid #0a4736!important;}
.stButton button:hover,.stLinkButton a:hover {border-color:#0a4736!important;background:#e6d4ae!important;color:#38271f!important;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#c7a353!important;}
[data-baseweb="tag"] {background:#b2512a!important;color:#fff6e9!important;}
[data-testid="stAlertContainer"],[data-baseweb="notification"] {background:#e8d6b3!important;color:#38271f!important;}
a {color:#0a4736!important;text-decoration-thickness:2px;}
*:focus-visible {outline:2px solid #b2512a!important;}
hr {border-color:#b2512a!important;}
.eyebrow {letter-spacing:.18em;text-transform:uppercase;color:#b2512a;font-size:.77rem;font-weight:bold;}
</style>
<div class="eyebrow">Signal Digest · Editorial Desk</div>
""", unsafe_allow_html=True)

st.title("Compose with intent.")
st.caption("Local workspace · select today's stories manually · draft only when you choose · never posts automatically")

# Explicit loopback binding is required; this app must not run on a public hosting service.
if not local_only(
    st.get_option("server.address"),
    st.context.url,
    st.context.headers.get("Host"),
):
    st.warning("The editorial desk is local only. Start it on your computer with:")
    st.code("streamlit run editor.py --server.address 127.0.0.1", language="bash")
    st.stop()

if "editor_digest" not in st.session_state:
    try:
        local = read_digest()
        st.session_state.editor_digest = local.model_dump() if local else None
    except DraftError as exc:
        st.session_state.editor_digest = None
        st.warning(str(exc))

top, actions = st.columns([3, 1], vertical_alignment="center")
with top:
    st.subheader("Today's briefing")
with actions:
    refresh = st.button("Fetch latest public edition", use_container_width=True)

if refresh:
    with st.spinner("Refreshing public edition..."):
        try:
            previous = Digest.model_validate(st.session_state.editor_digest) if st.session_state.editor_digest else None
            try:
                local = read_digest()
            except DraftError:
                local = None
            latest = newest_digest(local, previous)
            if latest:
                st.session_state.editor_digest = latest.model_dump()
            latest = newest_digest(latest, fetch_digest())
            st.session_state.editor_digest = latest.model_dump() if latest else None
            st.success("Edition refreshed. No repository files changed.")
        except DraftError as exc:
            st.warning(str(exc))

digest = Digest.model_validate(st.session_state.editor_digest) if st.session_state.editor_digest else None
if not digest:
    st.info("No daily edition available. Fetch the latest public edition when the scheduled briefing has run.")
    st.stop()

edition_col, stories_col, status_col = st.columns(3)
edition_col.metric("Edition (IST)", digest.edition)
stories_col.metric("Selected stories", len(digest.stories))
status_col.metric("Feed status", digest.status.title())
if digest.edition != today_ist():
    st.warning("This edition is not today's news. Refresh before drafting time-sensitive coverage.")
if digest.status != "complete":
    st.caption("Partial or empty edition: only verified available stories are shown; no filler.")
if not digest.stories:
    st.info("No stories are available to draft. Wait for a new daily edition.")
    st.stop()

st.divider()
left, right = st.columns([1, 1], gap="large")
story_map = {story.id: story for story in digest.stories}
with left:
    st.subheader("01 / Choose stories")
    platform = st.radio("Platform", PLATFORMS, horizontal=True)
    st.caption(DAY_PLANS[platform])
    categories = st.multiselect("Filter by desk (optional)", list(CATEGORY_LABELS), format_func=CATEGORY_LABELS.get)
    candidates = [s.id for s in digest.stories if not categories or s.category in categories]
    select_key = "story_ids_" + platform
    # A refreshed edition or filter may remove selected ids.
    if select_key in st.session_state:
        st.session_state[select_key] = [i for i in st.session_state[select_key] if i in candidates]
    selected_ids = st.multiselect(
        "Select one story" if platform == "X" else "Select related stories (up to 4)",
        candidates,
        format_func=lambda sid: f"[{CATEGORY_LABELS[story_map[sid].category]}] {story_map[sid].headline}",
        max_selections=1 if platform == "X" else 4,
        key=select_key,
    )
    chosen = [story_map[sid] for sid in selected_ids]
    if chosen:
        for story in chosen:
            with st.container(border=True):
                st.caption(CATEGORY_LABELS[story.category] + " · " + str(round(story.score)) + "/100")
                if story.coverage == "evergreen":
                    st.info("Evergreen horology fact, not recent news")
                elif story.coverage == "additional":
                    st.caption("Additional coverage — check original publication date")
                if story.status == "developing":
                    st.warning("Developing — unconfirmed")
                st.text(story.headline)
                st.text(story.summary)
                st.caption("Why it matters")
                st.text(story.why_it_matters)
                for source in story.sources:
                    st.link_button(f"{source.name} · {source.kind}", source.url)
    else:
        st.info("Pick a headline first. Nothing is generated automatically.")

with right:
    st.subheader("02 / Editorial angle")
    purpose = st.selectbox("Purpose / format", PURPOSES[platform], key=f"purpose_{platform}")
    notes = st.text_area(
        "Your angle or notes (optional)",
        placeholder="E.g. explain the upside for small Indian startups; don't exaggerate the claim.",
        max_chars=1000,
    )
    current_selection = (digest.edition, platform, tuple(selected_ids), purpose, notes)
    generate = st.button(
        "Generate one draft", type="primary", use_container_width=True, disabled=not chosen
    )
    if generate:
        with st.spinner("Drafting and checking links, claims, and length..."):
            # Never display an old draft as if it were the current selection.
            st.session_state.pop("editor_draft", None)
            st.session_state.pop("editor_draft_selection", None)
            st.session_state.pop("editor_copy", None)
            try:
                draft = generate_draft(chosen, platform, purpose, notes)
                st.session_state.editor_draft = draft.model_dump()
                st.session_state.editor_draft_selection = current_selection
                st.session_state.editor_copy = draft.text
            except DraftError as exc:
                st.error(str(exc))

    st.divider()
    st.subheader("03 / Review & copy")
    if st.session_state.get("editor_draft_selection") == current_selection:
        draft_payload = st.session_state.editor_draft
        st.caption("Review the draft before publishing. You own every publishing decision.")
        st.text_area(
            "Copy or edit your draft",
            height=380 if platform != "Medium" else 640,
            key="editor_copy",
        )
        if draft_payload.get("visual_idea"):
            st.caption("Optional visual direction")
            st.text(draft_payload["visual_idea"])
        st.caption("Sources used")
        for source_url in draft_payload["source_urls"]:
            source = next(s for story in chosen for s in story.sources if s.url == source_url)
            st.link_button(source.name, source.url)
    else:
        st.info("The draft appears here after you click Generate. Select and copy it when you're ready.")
