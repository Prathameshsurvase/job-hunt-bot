"""One-click search links for platforms we do not read automatically."""
from urllib.parse import quote_plus

from .util import slug


def _fill(template, q, loc):
    return template.format(q=quote_plus(q), loc=quote_plus(loc), slug=slug(q), loc_slug=slug(loc))


def build_search_links(cfg):
    """Return [(platform, [(label, url), ...]), ...]."""
    sl = cfg["search_links"]
    primary = sl.get("primary_location", "India")
    queries, cities = sl.get("queries", []), sl.get("cities", [])
    out = []
    for platform, p in sl["platforms"].items():
        links = []
        no_loc = p.get("no_location", False)
        for q in queries:
            tmpl = p.get("india_url") if primary == "India" and p.get("india_url") else p["url"]
            links.append((q, _fill(tmpl, q, "" if no_loc else primary)))
        if not no_loc and queries:
            for city in cities:
                links.append((city, _fill(p["url"], queries[0], city)))
        out.append((platform, links))
    return out
