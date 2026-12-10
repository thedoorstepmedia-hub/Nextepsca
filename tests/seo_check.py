"""SEO / AI-readiness lint over the built site. Run after build: python tests/seo_check.py

Checks every built page for: unique title (<= 70 chars), meta description (70-165 chars), exactly one <h1>,
canonical, valid JSON-LD, internal links that resolve to built pages, and sitemap coverage.
Exits non-zero on any failure.
"""

import json
import re
import sys
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"
ASSET_OR_API = re.compile(r"^/(assets|api)/|\.(xml|txt|png|svg|css|js)$")


def pages() -> dict:
    out = {}
    for f in PUBLIC.rglob("*.html"):
        rel = "/" + f.relative_to(PUBLIC).as_posix()
        path = "/" if rel == "/index.html" else rel.removesuffix("/index.html").removesuffix(".html")
        if path.startswith("/r/"):
            continue  # unlisted, noindex prospect reports
        out[path] = f.read_text(encoding="utf-8")
    return out


def check_page(path: str, html: str, known: set) -> list:
    errs = []
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    desc = re.search(r'<meta name="description" content="([^"]*)"', html)
    if not title or len(title.group(1)) > 70:
        errs.append(f"title missing or > 70 chars ({len(title.group(1)) if title else 0})")
    if not desc or not 70 <= len(desc.group(1)) <= 165:
        errs.append(f"description missing or outside 70-165 chars ({len(desc.group(1)) if desc else 0})")
    if path != "/404" and len(re.findall(r"<h1[\s>]", html)) != 1:
        errs.append("needs exactly one <h1>")
    if 'rel="canonical"' not in html:
        errs.append("no canonical")
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            json.loads(block)
        except json.JSONDecodeError as e:
            errs.append(f"bad JSON-LD: {e}")
    for href in re.findall(r'href="(/[^"#?]*)', html):
        target = href.rstrip("/") or "/"
        if not ASSET_OR_API.search(href) and target not in known:
            errs.append(f"broken internal link {href}")
    return errs


def main() -> int:
    built = pages()
    known = set(built)
    failures = 0
    titles = {}
    for path, html in sorted(built.items()):
        errs = check_page(path, html, known)
        t = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
        if t in titles:
            errs.append(f"duplicate title with {titles[t]}")
        titles[t] = path
        for e in errs:
            print(f"FAIL {path}: {e}")
        failures += len(errs)
    sitemap = (PUBLIC / "sitemap.xml").read_text(encoding="utf-8")
    for path in known - {"/404"}:
        if f"https://www.nexteps.ca{path}<" not in sitemap and not (path == "/" and "nexteps.ca/<" in sitemap):
            print(f"FAIL sitemap missing {path}")
            failures += 1
    print(f"{len(built)} pages checked, {failures} problems")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
