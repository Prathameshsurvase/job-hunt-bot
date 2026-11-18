"""Decide whether a job is relevant, which tier it belongs to, and how well it matches."""
from .util import find_terms, has_term, norm_title, parse_years

TIER_BASE = {"A": 70, "B": 55, "C": 45}


def _tier_from_title(title, desc, f, flags):
    """Return "A", "B", "C" or None."""
    # Tier C first, so "AI product designer" is stretch rather than best fit.
    if has_term(title, f["tier_c"]):
        if has_term(title, f["needs_ui_cues"]):
            head = desc[:800]
            if has_term(head, f["hardware_cues"]):
                return None
            if not has_term(title + " " + desc, f["ui_cues"]):
                return None
        return "C"
    if has_term(title, f["tier_a"]):
        return "A"
    if has_term(title, f["tier_b"]):
        return "B"
    # Product managers only when the text is clearly design-leaning.
    if has_term(title, ["product manager"]):
        if has_term(desc, ["ux", "design"]) or has_term(desc, f["ai_builder_phrases"]):
            flags.append("PM")
            return "C"
        return None
    # Broad matching: any other "designer" is kept but marked for a quick look.
    if has_term(title, ["designer$"]):
        flags.append("Check")
        return "B"
    return None


def classify(job, cfg):
    """Fill in tier/flags/score on the job. Returns (keep, reason)."""
    f = cfg["filters"]
    title = norm_title(job.title)
    desc = (job.description or "").lower()
    flags = []

    if has_term(title, f["exclude_hard"]):
        return False, "excluded role type"
    if has_term(title, f["junior_terms"]) or has_term(job.job_type.lower(), ["intern"]):
        return False, "junior or internship"
    if has_term(title, f["too_senior_terms"]):
        return False, "too senior"
    if has_term(title, f["exclude_soft"]) and not has_term(title, f["core_terms"]):
        return False, "excluded role type"

    tier = _tier_from_title(title, desc, f, flags)
    if tier is None:
        return False, "title not relevant"

    # Seniority by years required in the description
    mn, mx = parse_years(desc)
    ycfg = f["years"]
    if mn is not None and mn > ycfg["drop_if_min_above"]:
        return False, "too many years required"
    if mx is not None and mx < ycfg["drop_if_max_below"]:
        return False, "too few years required"
    if has_term(title, f["senior_terms"]) and mn is None and mx is None:
        if f.get("senior_without_years", "drop") == "drop":
            return False, "senior title, no years given"
        flags.append("Check seniority")

    if has_term(title, f["check_terms"]):
        flags.append("Check seniority" if has_term(title, ["associate"]) else "Check")

    # Job-type and agency tags
    type_text = f"{job.job_type} {title} {desc[:300]}".lower()
    for tag, words in f["type_tags"].items():
        if has_term(type_text, words):
            flags.append(tag.capitalize())
    if has_term(job.company, f["agency_company_terms"]):
        flags.append("Agency/Staffing")

    job.tier = tier
    job.flags = list(dict.fromkeys(flags))
    job.core_match = has_term(title, f["core_terms"])
    job.ai_builder = has_term(title + " " + desc, f["ai_builder_phrases"])
    job.score = _score(job, cfg, desc, mn, mx)
    return True, "ok"


def _score(job, cfg, desc, mn, mx):
    s = TIER_BASE[job.tier]
    if job.core_match:
        s += 10
    skills = [sk + "$" for sk in cfg["profile"]["skills"]]
    job.matched_skills = [sk[:-1] for sk in find_terms(norm_title(job.title) + " " + desc, skills)]
    s += min(len(job.matched_skills) * 4, 20)
    lo = mn if mn is not None else mx
    if lo is not None and 2 <= lo <= 5:
        s += 5
    if job.ai_builder:
        s += 5
    if any(fl.startswith("Check") for fl in job.flags):
        s -= 10
    if "PM" in job.flags:
        s -= 5
    return max(0, min(100, s))


def detect_region(job, cfg):
    """Set job.region to India, Remote or Abroad (and add region flags)."""
    r = cfg["regions"]
    loc = (job.location or "").lower()
    probe = f"{loc} {job.title.lower()}"
    is_india = has_term(loc, r["india_terms"])
    is_remote = job.remote_hint or has_term(probe, r["remote_terms"])

    if is_india:
        job.region = "India"
        if is_remote and "Remote" not in job.flags:
            job.flags.append("Remote")
    elif is_remote:
        job.region = "Remote"
        if loc and not has_term(loc, r["remote_friendly_terms"]):
            job.flags.append("Check region")
    elif not loc.strip():
        if job.default_region in ("India", "Remote", "Abroad"):
            job.region = job.default_region
        else:
            job.region = "Abroad"
        job.flags.append("Check location")
    else:
        job.region = "Abroad"
    job.flags = list(dict.fromkeys(job.flags))
    return job.region
