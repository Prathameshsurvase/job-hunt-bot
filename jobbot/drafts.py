"""Cover-note drafts and the answer bank. Templates only: no AI, no invented facts."""
from pathlib import Path

import yaml

from .util import has_term

TEMPLATE_FILE = Path("templates/cover_note.txt")
ANSWER_BANK_FILE = Path("answer_bank.yaml")

AI_LINE = ("I also build working prototypes with AI tools, which helps me turn an idea "
           "into something people can test quickly.")


def load_answer_bank(path=ANSWER_BANK_FILE):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}
    return {str(k): str(v) for k, v in data.items()}


def build_cover_note(job, cfg, template=None, index=0):
    prof = cfg["profile"]
    template = template or TEMPLATE_FILE.read_text(encoding="utf-8")
    company = job.company if job.company and job.company != "Unknown company" else ""
    highlights = prof.get("highlights") or [""]
    skills = job.matched_skills[:4] or [s for s in prof["skills"] if s[:1].isupper()][:4]
    skills_line = ("Relevant to this role, I work with " + ", ".join(skills) + ". ") if skills else ""
    ai_line = AI_LINE if job.ai_builder or has_term(job.title.lower(), ["ai$", "vibe"]) else ""
    return template.format(
        company_line=f"{company} team" if company else "hiring team",
        at_company=f" at {company}" if company else "",
        name=prof["name"],
        years=prof["years_experience"],
        title=job.title,
        highlight=highlights[index % len(highlights)],
        skills_line=skills_line,
        ai_line=ai_line,
        portfolio=prof["portfolio_url"],
    ).replace("\n\n\n", "\n\n").strip()
