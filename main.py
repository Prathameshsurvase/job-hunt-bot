#!/usr/bin/env python3
"""Daily job digest. Usage:

    python main.py                 build and email today's digest
    python main.py --dry-run       build the digest into out/ without emailing or saving state
    python main.py --demo          preview the email with sample jobs (no network)
    python main.py --debug-alerts  show what the Gmail alert parsers find (no email sent)
"""
import argparse
import logging
import os
import sys
from pathlib import Path


def _load_dotenv(path=".env"):
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip("'\"")
        os.environ.setdefault(k, v)

from jobbot import demo, state
from jobbot.emailer import send_email
from jobbot.http import make_session
from jobbot.pipeline import (build_context, build_sections, collect, load_config,
                             now_local, select)
from jobbot.digest import render
from jobbot.sources import gmail_alerts


def main(argv=None):
    _load_dotenv()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--debug-alerts", action="store_true")
    ap.add_argument("--quick", action="store_true", help="Limit API calls to preserve daily quota")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    cfg = load_config(args.config)
    if args.quick and "adzuna" in cfg.get("sources", {}):
        cfg["sources"]["adzuna"]["searches"] = {"in": ["ui ux designer"]}
    today = now_local(cfg).date()

    if args.debug_alerts:
        print("Parsing alert emails (read-only)...")
        jobs = gmail_alerts.fetch(cfg, None, debug=True)
        print(f"Total jobs parsed: {len(jobs)}. Raw emails saved in debug/ (do not commit it).")
        return 0

    session = make_session()
    if args.demo:
        jobs, status = demo.sample_jobs(), ["Demo data"]
        seen = {}
        args.dry_run = True
    else:
        jobs, status = collect(cfg, session)
        seen = state.load_seen()

    candidates, reasons = select(jobs, cfg, seen)
    sections, shown = build_sections(candidates, cfg)
    followups = state.followups_due(state.read_tracker(), today, cfg["digest"]["followup_days"])

    failed = [s for s in status if "FAILED" in s]
    ok_sources = [s for s in status if " OK " in s or s == "Demo data"]
    warning = ""
    if failed:
        warning = "Some sources failed today: " + "; ".join(failed)
    if not ok_sources:
        warning = "No source returned data today. " + (warning or "Check the Actions log.")

    ctx = build_context(cfg, sections, shown, reasons, status, followups, today, warning)
    html, text = render(ctx)
    subject = f"{cfg['digest']['subject_prefix']} - {today.strftime('%d %b')} - {len(shown)} new"
    if warning:
        subject += " (check sources)"

    if args.dry_run:
        out = Path("out")
        out.mkdir(exist_ok=True)
        (out / "digest.html").write_text(html, encoding="utf-8")
        (out / "digest.txt").write_text(text, encoding="utf-8")
        print(f"Dry run: wrote out/digest.html and out/digest.txt ({len(shown)} jobs). Nothing emailed or saved.")
    else:
        send_email(subject, html, text)
        for j in shown:
            for k in j._keys:
                seen[k] = today.isoformat()
        state.save_seen(seen, today)
        state.append_tracker(shown, today)
        print(f"Sent digest with {len(shown)} jobs.")

    return 1 if not ok_sources else 0


if __name__ == "__main__":
    sys.exit(main())
