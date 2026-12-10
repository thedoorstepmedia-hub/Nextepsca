"""Build the static Nexteps site: src/pages/*.html bodies + shared layout -> public/.

Usage: python build.py

Each page body file starts with a JSON front-matter block between <!--meta and -->, e.g.
<!--meta {"title": "...", "description": "...", "path": "/pricing", "schema": [...]} -->
The build wraps it in the layout, writes public/<path>/index.html (clean URLs),
and regenerates sitemap.xml with every page.
"""

import hashlib
import json
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "public"
SITE = "https://www.nexteps.ca"
META_RE = re.compile(r"<!--meta\s*(\{.*?\})\s*-->", re.S)

ORG = {
    "@type": "Organization",
    "@id": f"{SITE}/#org",
    "name": "Nexteps",
    "url": SITE,
    "logo": f"{SITE}/assets/logo.svg",
    "email": "sujith@nexteps.ca",
    "description": "Nexteps is an AI search visibility (AEO) service that measures how often ChatGPT, Google AI Mode and "
                   "Gemini recommend a B2B software company, then fixes the sources those answers rely on.",
    "founder": {"@type": "Person", "name": "Sujith Sunil", "url": f"{SITE}/about"},
    "areaServed": ["US", "CA"],
    "address": {"@type": "PostalAddress", "addressLocality": "Vancouver", "addressRegion": "BC", "addressCountry": "CA"},
    "knowsAbout": ["Answer engine optimization", "Generative engine optimization", "AI search visibility",
                   "LLM SEO", "ChatGPT recommendations", "Google AI Mode", "B2B SaaS marketing"],
}

NAV = [("/ai-visibility-audit", "Free audit"), ("/how-it-works", "How it works"), ("/research/field-service-software-ai-visibility-2026", "Research"),
       ("/pricing", "Pricing"), ("/guides", "Guides")]


def page_meta(raw: str) -> tuple[dict, str]:
    m = META_RE.search(raw)
    if not m:
        raise ValueError("page is missing its <!--meta {...} --> block")
    return json.loads(m.group(1)), raw[m.end():].strip()


def nav_html(path: str) -> str:
    links = "".join(
        f'<a href="{href}"{" aria-current=page" if path == href else ""}>{label}</a>' for href, label in NAV
    )
    return links


def schema_block(meta: dict) -> str:
    graph = [ORG] + meta.get("schema", [])
    return f'<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)}</script>'


def render(meta: dict, body: str, layout: str) -> str:
    url = SITE + (meta["path"] if meta["path"] != "/" else "/")
    replacements = {
        "{{title}}": escape(meta["title"]),
        "{{description}}": escape(meta["description"]),
        "{{canonical}}": url,
        "{{og_type}}": meta.get("og_type", "website"),
        "{{nav}}": nav_html(meta["path"]),
        "{{schema}}": schema_block(meta),
        "{{body}}": body,
        "{{year}}": str(date.today().year),
        "{{v}}": asset_version(),
        "{{robots}}": meta.get("robots", "index, follow, max-snippet:-1, max-image-preview:large"),
    }
    html = layout
    for key, value in replacements.items():
        html = html.replace(key, value)
    return html


def asset_version() -> str:
    digest = hashlib.sha256()
    for name in ("site.css", "site.js"):
        digest.update((SRC / "static" / "assets" / name).read_bytes())
    return digest.hexdigest()[:10]


def out_path(path: str) -> Path:
    if path == "/":
        return OUT / "index.html"
    if path == "/404":
        return OUT / "404.html"
    return OUT / path.strip("/") / "index.html"


def build() -> list[dict]:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC / "static", OUT)
    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    pages = []
    for file in sorted((SRC / "pages").glob("*.html")):
        meta, body = page_meta(file.read_text(encoding="utf-8"))
        target = out_path(meta["path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(meta, body, layout), encoding="utf-8")
        pages.append(meta)
    write_sitemap(pages)
    return pages


def write_sitemap(pages: list[dict]) -> None:
    today = date.today().isoformat()
    urls = "".join(
        f"<url><loc>{SITE}{p['path'] if p['path'] != '/' else '/'}</loc><lastmod>{p.get('updated', today)}</lastmod></url>"
        for p in pages if p["path"] != "/404" and "noindex" not in p.get("robots", "")
    ) + "".join(
        f"<url><loc>{SITE}/audits/{d.name}</loc><lastmod>{today}</lastmod></url>"
        for d in sorted((OUT / "audits").glob("*/")) if (d / "index.html").exists()
    )
    (OUT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
        encoding="utf-8",
    )


if __name__ == "__main__":
    built = build()
    for p in built:
        print(f"{p['path']:60} {p['title'][:70]}")
