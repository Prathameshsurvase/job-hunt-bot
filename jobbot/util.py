"""Small helpers: text cleaning, term matching, URL normalising, dedupe keys."""
import hashlib
import html
import re
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup

# Query parameters that identify a job and must survive URL normalising.
KEEP_PARAMS = {"jk", "id", "jid", "gh_jid", "jobid", "job_id", "vjk"}


def strip_html(text, limit=6000):
    """Turn HTML (possibly escaped HTML) into plain text, truncated."""
    if not text:
        return ""
    text = html.unescape(str(text))
    if "<" in text:
        text = BeautifulSoup(text, "html.parser").get_text(" ")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def norm_title(title):
    """Lower-case a title and replace separators so 'UI/UX' becomes 'ui ux'."""
    t = (title or "").lower()
    t = re.sub(r"[/\\|&,()\[\]:;.–—_\-+·•]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@lru_cache(maxsize=256)
def _compile(terms):
    parts = []
    for term in terms:
        term = term.lower().strip()
        if not term:
            continue
        whole = term.endswith("$")
        if whole:
            term = term[:-1]
        pat = re.escape(term)
        if term[0].isalnum() or term[0] == "_":
            pat = r"\b" + pat
        if whole:
            pat += r"\b"
        parts.append(pat)
    return re.compile("|".join(parts)) if parts else None


def has_term(text, terms):
    """True if any term appears in text.

    A term matches from a word boundary ('ux design' matches 'ux designer' but
    not 'lux design'). A trailing '$' on a term also forces a word boundary at
    the end ('cursor$' will not match 'cursory').
    """
    rx = _compile(tuple(terms))
    return bool(rx and text and rx.search(text.lower()))


def find_terms(text, terms):
    """Return the subset of terms found in text (keeps the given spelling)."""
    return [t for t in terms if has_term(text, [t])]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def normalize_url(url):
    if not url:
        return ""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    query = [(k, v) for k, v in parse_qsl(parts.query) if k.lower() in KEEP_PARAMS]
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower() or "https", host, path, urlencode(query), ""))


_LINKEDIN_ID = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?#]*-)?(\d{6,})")


def job_keys(job):
    """Keys used to recognise a job we have already seen.

    The URL key catches the same posting; the fingerprint catches the same
    role arriving from two different sources.
    """
    keys = []
    m = _LINKEDIN_ID.search(job.url or "")
    if m:
        keys.append("linkedin:" + m.group(1))
    else:
        keys.append("url:" + normalize_url(job.url))
    company, title = slug(job.company), slug(job.title)
    if company and title and company != "unknown-company":
        loc = slug((job.location or "").split(",")[0])
        raw = f"{company}|{title}|{loc}"
        keys.append("fp:" + hashlib.sha1(raw.encode()).hexdigest()[:16])
    return keys


_YEARS_RANGE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years|yrs|yr|year)")
_YEARS_SINGLE = re.compile(r"(\d{1,2})\s*\+?\s*(?:years|yrs|yr|year)")


def parse_years(text):
    """Find required years of experience. Returns (min, max) or (None, None).

    Only numbers that sit close to the word 'experience' are trusted, so
    sentences like '10 years in business' are ignored.
    """
    text = (text or "").lower()
    for rx in (_YEARS_RANGE, _YEARS_SINGLE):
        for m in rx.finditer(text):
            window = text[max(0, m.start() - 70): m.end() + 70]
            if "experience" in window or "exp" in window.split():
                if rx is _YEARS_RANGE:
                    lo, hi = int(m.group(1)), int(m.group(2))
                    return min(lo, hi), max(lo, hi)
                return int(m.group(1)), None
    return None, None
