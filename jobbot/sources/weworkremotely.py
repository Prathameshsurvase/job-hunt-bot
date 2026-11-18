"""We Work Remotely category RSS feeds."""
import xml.etree.ElementTree as ET

from ..http import TIMEOUT
from ..models import Job
from ..util import strip_html

NAME = "We Work Remotely"


def fetch(cfg, session):
    jobs = []
    for feed in cfg["sources"]["weworkremotely"].get("feeds", []):
        r = session.get(feed, timeout=TIMEOUT)
        r.raise_for_status()
        jobs.extend(parse_feed(r.content))
    return jobs


def parse_feed(xml_bytes):
    root = ET.fromstring(xml_bytes)
    jobs = []
    for item in root.iter("item"):
        raw_title = (item.findtext("title") or "").strip()
        company, _, title = raw_title.partition(": ")
        if not title:
            company, title = "Unknown company", raw_title
        jobs.append(Job(
            title=title.strip(),
            company=company.strip(),
            location=(item.findtext("region") or "Remote").strip(),
            url=(item.findtext("link") or "").strip(),
            source=NAME,
            description=strip_html(item.findtext("description") or "", 3000),
            posted=(item.findtext("pubDate") or "")[:16],
            remote_hint=True,
            default_region="Remote",
        ))
    return jobs
