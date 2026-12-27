"""Page policy: every page keeps the site's security rules, credits and working local links.

  python tools/qa/pages.py

Checks every .html page in the site (not the social-card templates):
  - a Content-Security-Policy meta with script-src 'self' and object-src 'none'
  - scripts only from this site or GoatCounter's counter; stylesheets only from this site or Google Fonts
  - a non-empty <title>, a viewport meta, the GoatCounter tag, and the maker credit
  - every local href/src (not under data/, which is built at publish time) points at a real file
Exits 1 and lists every problem if anything fails.
"""
from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", "tools", "docs", "pipelines", "workers", "_site", "node_modules", "tests"}
SCRIPT_HOSTS = set()      # no third-party scripts: the visitor counter is self-hosted
STYLE_HOSTS = set()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.csp = None
        self.viewport = False
        self.title = ""
        self._in_title = False
        self.scripts, self.styles, self.links = [], [], []
        self.goat = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "content-security-policy":
            self.csp = a.get("content", "")
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        if tag == "title":
            self._in_title = True
        if tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
            if a.get("data-goatcounter"):
                self.goat = True
        if tag == "link" and a.get("rel") == "stylesheet":
            self.styles.append(a.get("href", ""))
        for k in ("href", "src"):
            if a.get(k) and tag in ("a", "link", "script", "img"):
                self.links.append(a[k])

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def pages():
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS:
            continue
        yield p


# Built at publish time, so not in the repo: data files, area pages, river feeds.
BUILT = (("data",), ("tiles", "rivers-now", "feeds"))


def check(p: Path):
    text = p.read_text(encoding="utf-8")
    # the area template is published one folder deeper, as area/<id>/index.html
    base = p.parent / "x" if p.name == "_template.html" else p.parent
    pg = Page()
    pg.feed(text)
    rel = p.relative_to(ROOT)
    problems = []
    if not pg.csp:
        problems.append("no Content-Security-Policy meta")
    else:
        if "script-src 'self'" not in pg.csp:
            problems.append("CSP lacks script-src 'self'")
        if "object-src 'none'" not in pg.csp:
            problems.append("CSP lacks object-src 'none'")
    if not pg.viewport:
        problems.append("no viewport meta")
    if not pg.title.strip():
        problems.append("empty <title>")
    if 'rel="icon"' not in text:
        problems.append("no site icon")
    if not pg.goat:
        problems.append("no GoatCounter tag")
    if 'class="maker"' not in text and str(rel) != "about/index.html":     # the About page is the credit
        problems.append("no maker credit (class=\"maker\")")
    for s in pg.scripts:
        u = urlparse(s)
        if u.scheme and u.netloc not in SCRIPT_HOSTS:
            problems.append(f"script from {u.netloc} (only this site and {', '.join(SCRIPT_HOSTS)})")
    for s in pg.styles:
        u = urlparse(s)
        if u.scheme and u.netloc not in STYLE_HOSTS:
            problems.append(f"stylesheet from {u.netloc}")
    for link in pg.links:
        u = urlparse(link)
        if u.scheme or link.startswith(("#", "mailto:", "//")) or "{{" in link or "${" in link:
            continue
        path = u.path
        if not path:
            continue
        target = (ROOT / path.lstrip("/")) if path.startswith("/") else (base / path)
        target = target.resolve()
        try:
            parts = target.relative_to(ROOT).parts
        except ValueError:
            problems.append(f"link outside the site: {link}")
            continue
        if any(parts[:len(b)] == b for b in BUILT):
            continue          # built when the site is published
        if parts and parts[0] == "area" and len(parts) >= 2 and parts[1] not in ("index.html", "area.css", "page.js", "_template.html"):
            continue          # area pages are built when the site is published
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            problems.append(f"broken local link: {link}")
    return rel, problems


def main():
    bad = 0
    n = 0
    for p in pages():
        n += 1
        rel, problems = check(p)
        for x in problems:
            print(f"{rel}: {x}")
            bad += 1
    print(f"{n} pages checked, {bad} problem{'s' if bad != 1 else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
