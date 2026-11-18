"""What we have already sent (seen.json) and the application tracker (tracker.csv)."""
import csv
import json
from datetime import date, timedelta
from pathlib import Path

STATE_DIR = Path("state")
SEEN_FILE = STATE_DIR / "seen.json"
TRACKER_FILE = STATE_DIR / "tracker.csv"
TRACKER_FIELDS = ["date_found", "title", "company", "location", "tier", "region",
                  "source", "url", "status", "applied_on", "notes"]
KEEP_DAYS = 120


def load_seen(path=SEEN_FILE):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return dict(data.get("seen", {}))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_seen(seen, today, path=SEEN_FILE):
    cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
    kept = {k: v for k, v in seen.items() if v >= cutoff}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"seen": kept}, indent=0, sort_keys=True), encoding="utf-8")


def read_tracker(path=TRACKER_FILE):
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except FileNotFoundError:
        return []


def append_tracker(jobs, today, path=TRACKER_FILE):
    rows = read_tracker(path)
    for j in jobs:
        rows.append({
            "date_found": today.isoformat(), "title": j.title, "company": j.company,
            "location": j.location, "tier": j.tier, "region": j.region, "source": j.source,
            "url": j.url, "status": "new", "applied_on": "", "notes": "",
        })
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TRACKER_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in TRACKER_FIELDS})


def followups_due(rows, today, days):
    """Rows marked 'applied' whose applied_on date is at least `days` ago."""
    due = []
    for r in rows:
        if (r.get("status") or "").strip().lower() != "applied":
            continue
        try:
            applied = date.fromisoformat((r.get("applied_on") or "").strip())
        except ValueError:
            continue
        if applied + timedelta(days=days) <= today:
            due.append({**r, "days_ago": (today - applied).days})
    return sorted(due, key=lambda r: -r["days_ago"])
