import tempfile
import unittest
from datetime import date
from pathlib import Path

from jobbot import demo, state
from jobbot.digest import render
from jobbot.filters import classify, detect_region
from jobbot.links import build_search_links
from jobbot.models import Job
from jobbot.pipeline import build_context, build_sections, load_config, select
from jobbot.sources import gmail_alerts, weworkremotely
from jobbot.util import has_term, job_keys, norm_title, normalize_url, parse_years

CFG = load_config("config.yaml")


def job(title, desc="", loc="Pune, India", company="Acme", **kw):
    return Job(title=title, company=company, location=loc, url="https://x.test/" + title.replace(" ", "-"),
               source="t", description=desc, **kw)


def keep(title, desc="", **kw):
    j = job(title, desc, **kw)
    ok, why = classify(j, CFG)
    return ok, j, why


class TermTests(unittest.TestCase):
    def test_title_normalising(self):
        self.assertEqual(norm_title("UI/UX Designer (Remote)"), "ui ux designer remote")

    def test_word_boundary(self):
        self.assertTrue(has_term("ux designer", ["ux design"]))
        self.assertFalse(has_term("lux designer", ["ux design"]))
        self.assertTrue(has_term("uses cursor daily", ["cursor$"]))
        self.assertFalse(has_term("cursory glance", ["cursor$"]))

    def test_years(self):
        self.assertEqual(parse_years("we need 3-5 years of experience in design"), (3, 5))
        self.assertEqual(parse_years("8+ years experience required"), (8, None))
        self.assertEqual(parse_years("a company with 10 years in business"), (None, None))


class FilterTests(unittest.TestCase):
    def test_core_titles_are_tier_a(self):
        for t in ["UI/UX Designer", "Product Designer", "UX Designer", "Interaction Designer"]:
            ok, j, _ = keep(t)
            self.assertTrue(ok, t)
            self.assertEqual(j.tier, "A", t)

    def test_related_titles_are_tier_b(self):
        for t in ["UX Researcher", "UX Writer", "Design Systems Designer", "Webflow Designer", "Content Designer"]:
            ok, j, _ = keep(t)
            self.assertTrue(ok, t)
            self.assertEqual(j.tier, "B", t)

    def test_excluded_roles(self):
        for t in ["Graphic Designer", "Brand Designer", "Motion Graphics Designer", "3D Artist Designer",
                  "Interior Designer", "Fashion Designer", "UX Design Trainer", "Industrial Designer",
                  "Mechanical Design Engineer", "Game Designer"]:
            self.assertFalse(keep(t)[0], t)

    def test_mixed_title_with_core_term_is_kept(self):
        self.assertTrue(keep("Brand & Product Designer")[0])
        self.assertTrue(keep("UI/UX Designer (Graphic skills a plus)")[0])

    def test_junior_and_senior_titles(self):
        for t in ["UX Design Intern", "Junior UI Designer", "Head of Design", "Design Director", "Principal Product Designer"]:
            self.assertFalse(keep(t)[0], t)
        self.assertFalse(keep("Senior Product Designer")[0])  # no years given
        self.assertTrue(keep("Senior Product Designer", "4-6 years of experience")[0])
        self.assertFalse(keep("Senior Product Designer", "9+ years of experience")[0])

    def test_years_filter_on_plain_titles(self):
        self.assertFalse(keep("Product Designer", "0-2 years of experience")[0])
        self.assertFalse(keep("Product Designer", "10+ years of experience")[0])
        self.assertTrue(keep("Product Designer", "2-4 years of experience")[0])

    def test_design_engineer_needs_ui_cues(self):
        self.assertTrue(keep("Design Engineer", "Figma to React, CSS, design systems")[0])
        self.assertFalse(keep("Design Engineer", "AutoCAD and SolidWorks mechanical drawings")[0])
        self.assertFalse(keep("Design Engineer", "")[0])
        self.assertEqual(keep("Design Engineer", "Figma and React")[1].tier, "C")

    def test_product_manager_only_when_design_leaning(self):
        self.assertTrue(keep("Product Manager", "You will partner with UX and design")[0])
        self.assertFalse(keep("Product Manager", "Own the payments roadmap")[0])

    def test_ai_builder_detection(self):
        ok, j, _ = keep("Product Designer", "Prototype with Lovable and Claude Code")
        self.assertTrue(ok and j.ai_builder)
        ok, j, _ = keep("Product Designer", "Design mobile apps")
        self.assertFalse(j.ai_builder)

    def test_check_flags(self):
        self.assertIn("Check", keep("Visual Designer")[1].flags)
        self.assertIn("Check", keep("Designer")[1].flags)
        self.assertIn("Contract", keep("UI Designer", "6 month contract role")[1].flags)

    def test_irrelevant_titles_dropped(self):
        self.assertFalse(keep("Backend Engineer")[0])
        self.assertFalse(keep("Sales Executive")[0])


class RegionTests(unittest.TestCase):
    def region(self, loc, **kw):
        j = job("UI Designer", loc=loc, **kw)
        return detect_region(j, CFG), j

    def test_regions(self):
        self.assertEqual(self.region("Vadodara, Gujarat")[0], "India")
        self.assertEqual(self.region("Remote - Worldwide")[0], "Remote")
        self.assertEqual(self.region("Berlin, Germany")[0], "Abroad")
        r, j = self.region("Remote (India)")
        self.assertEqual(r, "India")
        self.assertIn("Remote", j.flags)
        r, j = self.region("USA Only", remote_hint=True)
        self.assertEqual((r, "Check region" in j.flags), ("Remote", True))
        r, j = self.region("", default_region="India")
        self.assertEqual((r, "Check location" in j.flags), ("India", True))


class DedupeTests(unittest.TestCase):
    def test_url_normalising(self):
        self.assertEqual(normalize_url("https://www.Example.com/jobs/1/?utm_source=x#top"),
                         "https://example.com/jobs/1")
        self.assertIn("jk=abc", normalize_url("https://in.indeed.com/viewjob?jk=abc&from=email"))

    def test_linkedin_key(self):
        a = Job("t", "c", "l", "https://www.linkedin.com/comm/jobs/view/3912345678?trk=1", "s")
        b = Job("t", "c", "l", "https://www.linkedin.com/jobs/view/product-designer-at-c-3912345678", "s")
        self.assertEqual(job_keys(a)[0], job_keys(b)[0])

    def test_same_role_from_two_sources(self):
        a = Job("Product Designer", "Acme", "Pune, India", "https://a.test/1", "A")
        b = Job("Product Designer", "Acme", "Pune, India", "https://b.test/9", "B")
        self.assertEqual(job_keys(a)[1], job_keys(b)[1])

    def test_seen_jobs_are_skipped(self):
        jobs = demo.sample_jobs()
        first, _ = select(jobs, CFG, {})
        seen = {k: "2026-11-16" for j in first for k in j._keys}
        again, reasons = select(demo.sample_jobs(), CFG, seen)
        self.assertEqual(again, [])
        self.assertGreater(reasons["already seen"], 0)


class AlertParserTests(unittest.TestCase):
    LINKEDIN = """<html><body><table>
      <tr><td><a href="https://www.linkedin.com/comm/jobs/view/3912345678?trackingId=abc">Product Designer</a>
          <div>Acme Corp · Ahmedabad, Gujarat, India</div><div>2 days ago</div>
          <a href="https://www.linkedin.com/comm/jobs/view/3912345678?x=1">View job</a></td></tr>
      <tr><td><a href="https://www.linkedin.com/comm/jobs/view/3999999999?trackingId=z">UX Designer</a>
          <div>Globex</div><div>Remote</div></td></tr>
      <tr><td><a href="https://www.linkedin.com/comm/unsubscribe?x=1">Unsubscribe</a></td></tr>
    </table></body></html>"""
    NAUKRI = """<html><body><div><a href="https://www.naukri.com/job-listings-ui-ux-designer-acme-vadodara-3-to-5-years-120226001234?src=x">UI UX Designer</a>
      <p>Acme Tech</p><p>Vadodara</p></div></body></html>"""

    def test_linkedin(self):
        jobs = gmail_alerts.parse_alert_html(self.LINKEDIN, "LinkedIn", "India")
        self.assertEqual(len(jobs), 2)
        j = {x.title: x for x in jobs}
        self.assertEqual(j["Product Designer"].company, "Acme Corp")
        self.assertEqual(j["Product Designer"].location, "Ahmedabad, Gujarat, India")
        self.assertEqual(j["Product Designer"].url, "https://www.linkedin.com/jobs/view/3912345678")
        self.assertEqual(j["UX Designer"].company, "Globex")
        self.assertEqual(j["UX Designer"].default_region, "India")

    def test_naukri(self):
        jobs = gmail_alerts.parse_alert_html(self.NAUKRI, "Naukri")
        self.assertEqual(len(jobs), 1)
        self.assertEqual((jobs[0].title, jobs[0].company, jobs[0].location), ("UI UX Designer", "Acme Tech", "Vadodara"))
        self.assertTrue(jobs[0].url.startswith("https://www.naukri.com/job-listings-"))

    def test_rss(self):
        xml = b"""<rss><channel><item><title>Acme: Product Designer</title><link>https://wwr.test/1</link>
                <region>Anywhere in the World</region><description>&lt;p&gt;Design things&lt;/p&gt;</description></item></channel></rss>"""
        jobs = weworkremotely.parse_feed(xml)
        self.assertEqual((jobs[0].company, jobs[0].title, jobs[0].location),
                         ("Acme", "Product Designer", "Anywhere in the World"))
        self.assertEqual(jobs[0].description, "Design things")


class StateAndDigestTests(unittest.TestCase):
    def test_tracker_and_followups(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tracker.csv"
            jobs = [job("UI Designer")]
            jobs[0].tier, jobs[0].region = "A", "India"
            state.append_tracker(jobs, date(2026, 11, 1), path)
            rows = state.read_tracker(path)
            self.assertEqual(rows[0]["status"], "new")
            rows[0]["status"], rows[0]["applied_on"] = "applied", "2026-11-05"
            self.assertEqual(len(state.followups_due(rows, date(2026, 11, 16), 7)), 1)
            self.assertEqual(len(state.followups_due(rows, date(2026, 11, 8), 7)), 0)

    def test_seen_pruning(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "seen.json"
            state.save_seen({"old": "2025-01-01", "new": "2026-11-10"}, date(2026, 11, 16), path)
            self.assertEqual(state.load_seen(path), {"new": "2026-11-10"})

    def test_search_links(self):
        links = dict(build_search_links(CFG))
        self.assertIn("LinkedIn", links)
        self.assertTrue(all(u.startswith("https://") and "{" not in u for _, ls in links.items() for _, u in ls))

    def test_digest_renders_and_escapes(self):
        cands, reasons = select(demo.sample_jobs(), CFG, {})
        cands[0].title = "<script>alert(1)</script> Designer"
        sections, shown = build_sections(cands, CFG)
        ctx = build_context(CFG, sections, shown, reasons, ["Demo OK"], [], date(2026, 11, 16))
        html, text = render(ctx)
        self.assertNotIn("<script>alert", html)
        self.assertIn("Search now", html)
        self.assertIn("Cover note drafts", html)
        self.assertTrue(text.startswith("Job digest"))

    def test_section_cap(self):
        many = [Job(f"Product Designer {i}", f"Co{i}", "Pune, India", f"https://x.test/{i}", "t",
                    description="Figma") for i in range(40)]
        cands, _ = select(many, CFG, {})
        sections, shown = build_sections(cands, CFG)
        self.assertEqual(len(dict(sections)["India"]), CFG["digest"]["max_per_section"])


if __name__ == "__main__":
    unittest.main()
