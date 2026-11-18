"""Sample jobs for `python main.py --demo` (no network needed)."""
from .models import Job


def sample_jobs():
    def j(title, company, loc, desc="", src="Demo", **kw):
        slug = (company + title).lower().replace(" ", "-")
        return Job(title=title, company=company, location=loc, url=f"https://example.com/jobs/{slug}",
                   source=src, description=desc, **kw)
    return [
        j("UI/UX Designer", "Northwind Labs", "Ahmedabad, Gujarat, India",
          "3-5 years of experience in Figma, wireframing, prototyping and design systems."),
        j("Product Designer", "Orbit Pay", "Bengaluru, Karnataka, India",
          "We want 3+ years of experience. Figma, user research, usability testing, React basics."),
        j("Senior Product Designer", "Quanta SaaS", "Remote - Worldwide",
          "5+ years of experience designing B2B SaaS. Figma, design systems.", remote_hint=True),
        j("AI Prototyper / Product Designer", "Lumen AI", "Remote (India)",
          "Build prototypes with Lovable, Cursor and Claude Code. 2-4 years of experience. Figma.", remote_hint=True),
        j("Founding Designer", "Sprout Startup", "Mumbai, India",
          "Vibe coding and rapid prototyping in Figma Make. 3 years of experience."),
        j("Design Engineer", "Pixel Forge", "Pune, India",
          "Figma to React, CSS and design systems. 3+ years of experience."),
        j("Design Engineer", "Heavy Works", "Pune, India",
          "Mechanical design engineer. AutoCAD and SolidWorks. 3+ years of experience."),
        j("UX Researcher", "Helio Health", "London, United Kingdom",
          "User research, usability testing. 3-5 years of experience."),
        j("UX Writer", "Fjord Apps", "Berlin, Germany", "UX writing for mobile apps. 3 years of experience."),
        j("Visual Designer", "Brightside Agency", "Vadodara, Gujarat, India", "Social creatives and UI.",
          job_type="contract"),
        j("Graphic Designer", "PrintCo", "Surat, India", "Brochures and flyers."),
        j("Brand & Product Designer", "Maple Co", "Toronto, Canada", "Product design in Figma. 3+ years of experience."),
        j("Motion Graphics Designer", "Reelhouse", "Remote", "After Effects."),
        j("UX Design Intern", "Starter Inc", "Delhi, India", "Internship."),
        j("Head of Design", "BigCorp", "Gurugram, India", "10+ years of experience."),
        j("Design Trainer", "EduDesign", "Pune, India", "Teach UX."),
        j("Product Manager", "Canvas Tools", "Remote - Europe",
          "Product manager for our design tool. UX sense required. 3+ years of experience.", remote_hint=True),
        j("Backend Engineer", "Datastream", "Remote", "Python."),
    ]
