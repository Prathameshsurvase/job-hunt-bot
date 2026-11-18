from dataclasses import dataclass, field


@dataclass
class Job:
    title: str
    company: str
    location: str
    url: str
    source: str
    description: str = ""
    posted: str = ""
    job_type: str = ""
    remote_hint: bool = False
    default_region: str = ""  # used when the location text is empty

    # filled in by the pipeline
    tier: str = ""            # "A", "B" or "C"
    region: str = ""          # "India", "Remote" or "Abroad"
    flags: list = field(default_factory=list)
    score: int = 0
    matched_skills: list = field(default_factory=list)
    ai_builder: bool = False
    core_match: bool = False
