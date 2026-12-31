from html import escape

LABELS = {
    "global_tech": "Global AI Tech",
    "global_business": "Global AI Business",
    "india": "Indian AI & Tech",
    "watches": "Watches",
}

def generate_newsletter(digest):
    stories = digest.email_stories()
    title = f"Signal Digest | {digest.edition}"
    body = [f"<h1 style='font-family:Georgia;color:#0A4736'>{escape(title)}</h1>",
            f"<p>{len(stories)} selected stories. No social drafts included.</p>"]
    if digest.status != "complete":
        body.append("<p style='color:#9A4121'>Today's edition has fewer than the target or incomplete source coverage. No filler was added.</p>")
    if not stories:
        body.append("<p>No stories passed today's editorial checks.</p>")
    text = [title, f"{len(stories)} selected stories", ""]
    for i, story in enumerate(stories, 1):
        label = " | DEVELOPING / UNCONFIRMED" if story.status == "developing" else ""
        links = " · ".join(
            f'<a style="color:#0A4736" href="{escape(src.url, quote=True)}">{escape(src.name)}</a>'
            for src in story.sources
        )
        body.append(
            f"<div style='border-top:1px solid #C7A353;padding:12px 0'>"
            f"<small style='color:#8C442C'>{escape(LABELS[story.category] + label)}</small>"
            f"<h2 style='font-size:19px;margin:4px 0;color:#3F291E'>{i}. {escape(story.headline)}</h2>"
            f"<p>{escape(story.summary)}</p><p><strong>Why it matters:</strong> {escape(story.why_it_matters)}</p>"
            f"<p>{links}</p></div>"
        )
        text.extend([f"{i}. [{LABELS[story.category]}{label}] {story.headline}", story.summary,
                     "Why it matters: " + story.why_it_matters] +
                    [f"{src.name}: {src.url}" for src in story.sources] + [""])
    html = ("<!doctype html><html><body style='font-family:Arial;color:#3F291E;background:#E9E4DC'>"
            "<main style='max-width:680px;margin:auto;padding:24px'>" + "".join(body) + "</main></body></html>")
    return html, "\n".join(text)