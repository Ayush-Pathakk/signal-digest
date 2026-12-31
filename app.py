import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import urllib.request

import streamlit as st

st.set_page_config(page_title="Signal Digest", layout="wide")
st.title("Signal Digest")
st.caption("The daily news edition. Drafting is local-only and is not exposed here.")

@st.cache_data(ttl=300)
def load():
    remote = "https://raw.githubusercontent.com/Ayush-Pathakk/signal-digest/main/web/public/digest.json"
    try:
        with urllib.request.urlopen(remote, timeout=8) as response:
            return json.loads(response.read(2_000_000))
    except Exception:
        try:
            return json.loads((Path(__file__).parent / "web/public/digest.json").read_text(encoding="utf-8"))
        except Exception:
            return {}

edition = load()
today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
if edition.get("edition") != today:
    st.info("Today's edition is not available yet.")
else:
    st.caption(f"{edition['edition']} · {len(edition.get('stories', []))} stories")
    for story in edition.get("stories", []):
        st.subheader(story["headline"])
        if story.get("coverage") == "evergreen":
            st.info("Evergreen horology fact — reference, not breaking news")
        elif story.get("coverage") == "additional":
            st.caption("Additional coverage; see original source and publication date")
        if story.get("status") == "developing":
            st.warning("Developing / unconfirmed")
        st.write(story["summary"])
        st.write("Why it matters: " + story["why_it_matters"])
        for source in story.get("sources", []):
            if source["url"].startswith("https://"):
                st.link_button(source["name"], source["url"])
        st.divider()