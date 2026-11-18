"""Read job-alert emails (LinkedIn, Naukri, Indeed, ...) from one Gmail label.

Read-only: the mailbox is opened with readonly=True and messages are fetched with
BODY.PEEK, so nothing is marked as read, moved or deleted. Only job links, titles
and the text around them are kept; email bodies are never logged.

These parsers are best-effort. Alert email layouts change without notice. Run
`python main.py --debug-alerts` to see what was parsed and to save sample emails
under debug/ if a platform stops working.
"""
import email
import hashlib
import imaplib
import logging
import os
import re
from datetime import date, timedelta
from email import policy
from pathlib import Path

from bs4 import BeautifulSoup

from ..models import Job
from ..util import normalize_url
from . import SourceSkipped

NAME = "Gmail alerts"
log = logging.getLogger(__name__)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
GENERIC_TEXT = {
    "view job", "view jobs", "apply", "apply now", "easy apply", "view", "see all jobs",
    "see more jobs", "see all", "unsubscribe", "view all jobs", "manage alerts",
    "edit alert", "job alert", "see job", "view details", "learn more", "click here",
}
NOISE_LINES = re.compile(
    r"^(view job|apply( now)?|easy apply|new|promoted|actively recruiting|be an early applicant|"
    r"\d+\s*(applicants?|hours?|days?|mins?|minutes?)\b.*|ago|save|see more|·|•|-)$", re.I)


# ------------------------------------------------------------------ fetching
def fetch(cfg, session=None, debug=False):
    gcfg = cfg["sources"]["gmail_alerts"]
    user, pwd = os.environ.get("GMAIL_ADDRESS"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pwd):
        raise SourceSkipped("GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set")

    since = date.today() - timedelta(days=gcfg.get("lookback_days", 3))
    since_str = f"{since.day:02d}-{MONTHS[since.month - 1]}-{since.year}"
    jobs = []
    imap = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        imap.login(user, pwd.replace(" ", ""))
        status, _ = imap.select(f'"{gcfg["label"]}"', readonly=True)
        if status != "OK":
            raise RuntimeError(f"Gmail label '{gcfg['label']}' not found (create it and add a filter)")
        status, data = imap.search(None, "SINCE", since_str)
        ids = data[0].split() if status == "OK" and data and data[0] else []
        for num in ids:
            status, msg_data = imap.fetch(num, "(BODY.PEEK[])")
            if status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1], policy=policy.default)
            found, html_body = parse_message(msg, gcfg)
            if debug:
                _debug_dump(msg, html_body, found)
            jobs.extend(found)
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    return jobs


def parse_message(msg, gcfg):
    """Return (jobs, html) for one email message."""
    from_addr = str(msg.get("From", "")).lower()
    body = msg.get_body(preferencelist=("html", "plain"))
    if body is None:
        return [], ""
    content = body.get_content()
    if body.get_content_type() != "text/html":
        return [], content
    platform = _platform_for(from_addr, content, gcfg["platforms"])
    jobs = parse_alert_html(content, platform, gcfg.get("default_region", ""))
    posted = str(msg.get("Date", ""))[:16]
    for j in jobs:
        j.posted = posted
    return jobs, content


def _platform_for(from_addr, html, platforms):
    for domain, name in platforms.items():
        if domain in from_addr:
            return name
    for domain, name in platforms.items():
        if domain in html.lower():
            return name
    return "Job alert"


# ------------------------------------------------------------------- parsing
def _recognise(href, platform):
    """Return (canonical_url, job_id) if href looks like a job link, else None."""
    if platform == "LinkedIn":
        m = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?#]*-)?(\d{6,})", href)
        if m:
            return f"https://www.linkedin.com/jobs/view/{m.group(1)}", m.group(1)
    elif platform == "Naukri":
        m = re.search(r"naukri\.com/(job-listings-[^\s\"'?#]+)", href)
        if m:
            u = "https://www.naukri.com/" + m.group(1)
            return u, u
    elif platform == "Indeed":
        m = re.search(r"[?&](?:jk|vjk)=([0-9a-f]{8,})", href)
        if m and "indeed" in href:
            return f"https://in.indeed.com/viewjob?jk={m.group(1)}", m.group(1)
        if "indeed.com" in href and re.search(r"/(rc/clk|viewjob|pagead/clk)", href):
            return href, hashlib.sha1(href.encode()).hexdigest()[:12]
    else:
        if href.startswith("http") and re.search(r"/(jobs?|job-listings|viewjob|opportunity|careers?)[/\-_]", href):
            return href, normalize_url(href)
    return None


def _clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _container_lines(anchor, platform):
    """Text lines around a job link: widest ancestor that still holds only this job."""
    best = [_clean(s) for s in anchor.stripped_strings]
    node = anchor
    this = _recognise(anchor["href"], platform)
    for _ in range(8):
        node = node.parent
        if node is None or node.name in ("body", "html"):
            break
        ids = set()
        for a in node.find_all("a", href=True):
            rec = _recognise(a["href"], platform)
            if rec:
                ids.add(rec[1])
        if len(ids) > 1 or (this and ids and this[1] not in ids):
            break
        best = [_clean(s) for s in node.stripped_strings]
    return [ln for ln in best if ln and not NOISE_LINES.match(ln)]


def parse_alert_html(html, platform, default_region=""):
    soup = BeautifulSoup(html, "html.parser")
    best = {}  # job id -> (title, anchor)
    for a in soup.find_all("a", href=True):
        rec = _recognise(a["href"], platform)
        if not rec:
            continue
        url, jid = rec
        text = _clean(a.get_text(" "))
        if not (6 <= len(text) <= 140) or text.lower() in GENERIC_TEXT:
            if jid not in best:
                best[jid] = (None, a, url)
            continue
        if jid not in best or best[jid][0] is None:
            best[jid] = (text, a, url)

    jobs = []
    for jid, (title, a, url) in best.items():
        if not title:
            continue
        lines = _container_lines(a, platform)
        company, location = "Unknown company", ""
        if title in lines:
            i = lines.index(title)
            rest = [ln for ln in lines[i + 1:] if ln != title]
            if rest:
                first = rest[0]
                if " · " in first:
                    company, _, location = first.partition(" · ")
                else:
                    company = first
                    if len(rest) > 1:
                        location = rest[1]
        jobs.append(Job(
            title=title, company=company[:80], location=location[:80], url=url,
            source=platform, description=" ".join(lines)[:1200],
            default_region=default_region,
        ))
    return jobs


# --------------------------------------------------------------------- debug
def _debug_dump(msg, html_body, jobs):
    outdir = Path("debug")
    outdir.mkdir(exist_ok=True)
    safe = re.sub(r"[^a-z0-9]+", "_", str(msg.get("Subject", "email")).lower())[:40]
    (outdir / f"{safe}.html").write_text(html_body, encoding="utf-8")
    print(f"- From: {msg.get('From')} | Subject: {msg.get('Subject')} -> {len(jobs)} job(s)")
    for j in jobs[:5]:
        print(f"    {j.title!r} | {j.company!r} | {j.location!r} | {j.url}")
