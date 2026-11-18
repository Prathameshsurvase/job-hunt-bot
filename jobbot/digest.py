"""Build the daily email (HTML + plain text)."""
from html import escape

TIER_LABEL = {"A": "Best fit", "B": "Related", "C": "Stretch"}
TIER_COLOR = {"A": "#1b7f4b", "B": "#2563a8", "C": "#8a5a00"}
SECTION_NOTE = {
    "AI Builder": "Roles that mention vibe coding, AI prototyping or AI building tools.",
    "India": "Jobs located in India (remote-from-India roles are tagged Remote).",
    "Remote": "Remote jobs not tied to an Indian city. Check the location text for country limits.",
    "Abroad": "Jobs outside India. Check visa sponsorship in the posting.",
}


def _badge(text, color="#555", bg="#eee"):
    return (f'<span style="display:inline-block;font-size:11px;line-height:1;padding:3px 6px;'
            f'margin:0 4px 4px 0;border-radius:10px;color:{color};background:{bg}">{escape(text)}</span>')


def _job_card(j, show_region=False):
    tier_c = TIER_COLOR.get(j.tier, "#555")
    badges = _badge(f"{TIER_LABEL.get(j.tier, j.tier)} · {j.score}", "#fff", tier_c)
    if j.ai_builder:
        badges += _badge("AI Builder", "#fff", "#6d28d9")
    if show_region:
        badges += _badge(j.region)
    for fl in j.flags:
        warn = fl.startswith("Check")
        badges += _badge(fl, "#7a3e00" if warn else "#444", "#ffe9c7" if warn else "#eee")
    badges += _badge(j.source, "#555", "#f1f1f1")
    meta = " · ".join(x for x in (j.company, j.location) if x)
    skills = ""
    if j.matched_skills:
        skills = (f'<div style="font-size:12px;color:#666;margin-top:3px">Matches: '
                  f'{escape(", ".join(j.matched_skills[:6]))}</div>')
    return (
        '<tr><td style="padding:10px 0;border-bottom:1px solid #e6e6e6">'
        f'<a href="{escape(j.url, quote=True)}" style="font-size:15px;font-weight:600;color:#111;'
        f'text-decoration:none">{escape(j.title)}</a>'
        f'<div style="font-size:13px;color:#444;margin:2px 0 5px">{escape(meta)}</div>'
        f'<div>{badges}</div>{skills}</td></tr>'
    )


def _section(title, jobs, show_region=False):
    if not jobs:
        return ""
    note = SECTION_NOTE.get(title, "")
    cards = "".join(_job_card(j, show_region) for j in jobs)
    return (
        f'<h2 style="font-size:17px;margin:26px 0 2px;color:#111">{escape(title)} '
        f'<span style="color:#888;font-weight:400">({len(jobs)})</span></h2>'
        f'<div style="font-size:12px;color:#777;margin-bottom:4px">{escape(note)}</div>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{cards}</table>'
    )


def render(ctx):
    """ctx keys: date_str, sections [(name, jobs)], stats, status, followups, links,
    drafts [(job, text)], answers [(k, v)], todo_count, warning."""
    parts = []
    if ctx.get("warning"):
        parts.append(f'<div style="background:#fdecea;color:#8a1c12;padding:10px 12px;border-radius:6px;'
                     f'margin-bottom:12px;font-size:13px">{escape(ctx["warning"])}</div>')
    total = sum(len(j) for _, j in ctx["sections"])
    parts.append(f'<div style="font-size:14px;color:#333">{total} new match(es) today. '
                 f'{escape(ctx["stats"])}</div>')
    if total == 0:
        parts.append('<p style="font-size:14px">No new matches today. The search links below are '
                     'worth a quick look.</p>')
    for name, jobs in ctx["sections"]:
        parts.append(_section(name, jobs, show_region=(name == "AI Builder")))

    if ctx["followups"]:
        rows = "".join(
            f'<tr><td style="padding:5px 0;font-size:13px"><a href="{escape(r.get("url", ""), quote=True)}">'
            f'{escape(r.get("title", ""))}</a> · {escape(r.get("company", ""))} '
            f'<span style="color:#888">(applied {r["days_ago"]} days ago)</span></td></tr>'
            for r in ctx["followups"][:10])
        parts.append('<h2 style="font-size:17px;margin:26px 0 4px">Follow-ups due</h2>'
                     f'<table role="presentation" width="100%">{rows}</table>'
                     '<div style="font-size:12px;color:#777">Change the status in state/tracker.csv '
                     'to stop these reminders.</div>')

    if ctx["links"]:
        rows = ""
        for platform, links in ctx["links"]:
            anchors = " · ".join(f'<a href="{escape(u, quote=True)}">{escape(l)}</a>' for l, u in links)
            rows += (f'<tr><td style="padding:6px 0;font-size:13px;border-bottom:1px solid #eee">'
                     f'<b>{escape(platform)}</b><br>{anchors}</td></tr>')
        parts.append('<h2 style="font-size:17px;margin:26px 0 4px">Search now</h2>'
                     '<div style="font-size:12px;color:#777;margin-bottom:4px">Opens each site in your own '
                     f'logged-in browser. Last 24 hours where the site supports it.</div>'
                     f'<table role="presentation" width="100%">{rows}</table>')

    if ctx["drafts"]:
        blocks = "".join(
            f'<div style="margin:10px 0"><div style="font-size:13px;font-weight:600">'
            f'{escape(j.title)} · {escape(j.company)}</div>'
            f'<pre style="white-space:pre-wrap;font-family:inherit;font-size:13px;background:#f6f6f6;'
            f'padding:10px;border-radius:6px;margin:4px 0">{escape(t)}</pre></div>'
            for j, t in ctx["drafts"])
        parts.append('<h2 style="font-size:17px;margin:26px 0 4px">Cover note drafts</h2>'
                     '<div style="font-size:12px;color:#777">Starting points only. Read and edit '
                     f'before sending.</div>{blocks}')

    if ctx["answers"]:
        rows = "".join(f'<tr><td style="padding:3px 8px 3px 0;font-size:12px;color:#666;vertical-align:top">'
                       f'{escape(k.replace("_", " "))}</td><td style="font-size:13px">{escape(v)}</td></tr>'
                       for k, v in ctx["answers"])
        todo = (f'<div style="font-size:12px;color:#8a5a00">{ctx["todo_count"]} answer(s) in '
                f'answer_bank.yaml are still TODO.</div>' if ctx["todo_count"] else "")
        parts.append('<h2 style="font-size:17px;margin:26px 0 4px">Answer bank</h2>'
                     f'{todo}<table role="presentation">{rows}</table>')

    status = " · ".join(escape(s) for s in ctx["status"])
    parts.append('<hr style="border:none;border-top:1px solid #ddd;margin:26px 0 10px">'
                 f'<div style="font-size:11px;color:#888">Sources: {status}<br>'
                 'Remote jobs from <a href="https://remotive.com">Remotive</a>. Listings link to the '
                 'original posting. Apply yourself on each site; nothing is submitted automatically.</div>')

    body = "".join(parts)
    html = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:0;background:#f3f3f3"><div style="max-width:680px;margin:0 auto;'
        'background:#fff;padding:20px 18px;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;'
        'color:#111"><h1 style="font-size:20px;margin:0 0 6px">'
        f'Job digest · {escape(ctx["date_str"])}</h1>{body}</div></body></html>'
    )
    return html, render_text(ctx)


def render_text(ctx):
    lines = [f"Job digest - {ctx['date_str']}", ctx["stats"], ""]
    if ctx.get("warning"):
        lines += [f"WARNING: {ctx['warning']}", ""]
    for name, jobs in ctx["sections"]:
        if not jobs:
            continue
        lines.append(f"== {name} ({len(jobs)}) ==")
        for j in jobs:
            tags = ", ".join([f"{TIER_LABEL.get(j.tier)} {j.score}"] + j.flags + (["AI Builder"] if j.ai_builder else []))
            lines += [f"- {j.title} | {j.company} | {j.location}", f"  [{tags}] {j.source}", f"  {j.url}"]
        lines.append("")
    if ctx["followups"]:
        lines.append("== Follow-ups due ==")
        lines += [f"- {r.get('title')} | {r.get('company')} (applied {r['days_ago']} days ago)" for r in ctx["followups"][:10]]
        lines.append("")
    for j, t in ctx["drafts"]:
        lines += [f"-- Cover note: {j.title} | {j.company} --", t, ""]
    lines.append("Sources: " + " | ".join(ctx["status"]))
    return "\n".join(lines)
