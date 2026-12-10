"""Generate src/pages/05-research.html from the AEO audit scan data (../aeo-audits).

Usage: python gen_research.py   then python build.py
Every number on the page comes from aeo-audits/data/analysis.json, so the page can't drift from the data.
Vendors with a 0% rate are counted but not named, since several are prospects.
"""

import json
import statistics
import sys
from collections import Counter
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AEO = ROOT.parent / "aeo-audits"
sys.path.insert(0, str(AEO / "scripts"))

from analyze import compile_vendor_patterns, mentions_in  # noqa: E402
from extract import domain  # noqa: E402

ENGINES = {"chatgpt": "ChatGPT (search on)", "google-ai-mode": "Google AI Mode", "gemini": "Gemini"}
SKIP = {"google.com", "youtube.com"}


def load() -> tuple[dict, list, list]:
    analysis = json.loads((AEO / "data" / "analysis.json").read_text(encoding="utf-8"))
    vendors = json.loads((AEO / "config" / "vendors.json").read_text(encoding="utf-8"))["vendors"]
    prompts = json.loads((AEO / "config" / "prompts.json").read_text(encoding="utf-8"))["prompts"]
    return analysis, vendors, prompts


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


def leaderboard_rows(board: list, n_by_model: dict) -> str:
    rows = []
    for r in [x for x in board if x["mention_rate"] > 0][:12]:
        cells = "".join(
            f'<td class="num">{pct(int(r["by_model"][m].split("/")[0]) / n_by_model[m])}</td>' for m in ENGINES
        )
        rows.append(f'<tr><td>{escape(r["name"])}</td><td class="num"><b>{pct(r["mention_rate"])}</b></td>'
                    f'<td class="num">{pct(r["first_named_rate"])}</td>{cells}</tr>')
    return "".join(rows)


def prompt_rows(runs: list, prompts: list, pats: dict) -> str:
    rows = []
    for p in prompts:
        rr = [r for r in runs if r["prompt_id"] == p["id"]]
        named = Counter(n for r in rr for n in mentions_in(r["text"], pats))
        cited = Counter(domain(u) for r in rr for u in r["citations"])
        top = ", ".join(f"{escape(n)} {c}/{len(rr)}" for n, c in named.most_common(3))
        src = ", ".join(escape(d) for d, _ in cited.most_common(6) if d not in SKIP)
        rows.append(f"<tr><td>&ldquo;{escape(p['text'])}&rdquo;</td><td>{top}</td><td class=\"small\">{src}</td></tr>")
    return "".join(rows)


def owned_citation_rows(runs: list, vendors: list, board: list) -> str:
    rate = {r["name"]: r["mention_rate"] for r in board}
    counts = Counter()
    for r in runs:
        seen = set()
        for u in r["citations"]:
            d = domain(u)
            for v in vendors:
                if d == v["domain"] or d.endswith("." + v["domain"]):
                    seen.add(v["name"])
        counts.update(seen)
    return "".join(
        f'<tr><td>{escape(n)}</td><td class="num">{c} of {len(runs)}</td><td class="num">{pct(rate[n])}</td></tr>'
        for n, c in counts.most_common(8)
    )


def main() -> None:
    analysis, vendors, prompts = load()
    runs, board, nbm = analysis["runs"], analysis["leaderboard"], analysis["n_by_model"]
    pats = compile_vendor_patterns(vendors)
    small = [r for r in board if r["tier"] == "prospect"]
    zero = sum(1 for r in small if r["mention_rate"] == 0)
    median_small = statistics.median(r["mention_rate"] for r in small)
    leader = board[0]
    independent = [(d, c) for d, c in analysis["top_cited_domains"]
                   if d not in SKIP and not any(d == v["domain"] or d.endswith("." + v["domain"]) for v in vendors)][:12]
    n = analysis["n_answered"]
    facts = {
        "n": n, "n_prompts": len(prompts), "leader": leader["name"], "leader_rate": pct(leader["mention_rate"]),
        "n_small": len(small), "zero": zero, "median_small": pct(median_small),
    }
    meta = {
        "title": "Which Field Service Software Does AI Recommend? 2026 Study",
        "description": f"{n} live answers from ChatGPT, Google AI Mode and Gemini on field service software: {facts['leader']} named in "
                       f"{facts['leader_rate']}, {zero} of {len(small)} smaller vendors never named.",
        "path": "/research/field-service-software-ai-visibility-2026",
        "og_type": "article",
        "updated": "2026-12-10",
        "schema": [
            {"@type": "Article", "headline": "Which field service software does AI recommend? A 2026 AI visibility study",
             "datePublished": "2026-12-10", "dateModified": "2026-12-10",
             "author": {"@type": "Person", "name": "Sujith Sunil", "url": "https://www.nexteps.ca/about"},
             "publisher": {"@id": "https://www.nexteps.ca/#org"},
             "mainEntityOfPage": "https://www.nexteps.ca/research/field-service-software-ai-visibility-2026"},
            {"@type": "Dataset", "name": "AI answer mentions of field service management software vendors, December 2026",
             "description": f"{n} live answers from ChatGPT with search, Google AI Mode and Gemini to {len(prompts)} buyer questions, US location, with vendor mention rates and cited sources.",
             "creator": {"@id": "https://www.nexteps.ca/#org"}, "temporalCoverage": "2026-12-09/2026-12-10",
             "variableMeasured": ["mention rate", "first-named rate", "cited domains"]},
        ],
    }
    body = TEMPLATE.format(
        **facts,
        engines_head="".join(f"<th class=\"num\">{e}</th>" for e in ENGINES.values()),
        engine_n=", ".join(f"{ENGINES[m]} {nbm[m]}" for m in ENGINES),
        leaderboard=leaderboard_rows(board, nbm),
        prompt_rows=prompt_rows(runs, prompts, pats),
        owned_rows=owned_citation_rows(runs, vendors, board),
        independent=", ".join(f"{escape(d)} ({c})" for d, c in independent),
        prompt_list="".join(f"<li>{escape(p['text'])}</li>" for p in prompts),
    )
    out = ROOT / "src" / "pages" / "05-research.html"
    out.write_text(f"<!--meta {json.dumps(meta, ensure_ascii=False)} -->\n{body}", encoding="utf-8")
    print(f"wrote {out}: {facts}")


TEMPLATE = """
<article>
<section class="page-head">
  <div class="narrow">
    <span class="kicker">Research · December 2026</span>
    <h1>Which field service software does AI recommend?</h1>
    <p class="byline">By Sujith Sunil, Nexteps · Measured 9–10 December 2026 · {n} live AI answers</p>
  </div>
</section>
<section class="block" style="padding-top:0">
  <div class="narrow prose">
    <div class="answer-box"><p><b>Key findings.</b> Across {n} live answers from ChatGPT (search on), Google AI Mode and Gemini to {n_prompts} questions contractors ask when choosing field service software, <b>{leader} was named in {leader_rate}</b> of answers. Of {n_small} smaller vendors we tracked, <b>{zero} were never named</b>, and the median smaller vendor was named in <b>{median_small}</b>. ChatGPT typically settled on a shortlist first, then looked up each brand's own pricing page.</p></div>

    <h2>Who gets named</h2>
    <p>Mention rate is the share of answers that name the vendor at least once. First-named is the share where it's the first vendor named. Engine columns are mention rates per engine (answers per engine: {engine_n}).</p>
    <div style="overflow-x:auto"><table class="ledger">
      <thead><tr><th>Vendor</th><th class="num">Mention rate</th><th class="num">First-named</th>{engines_head}</tr></thead>
      <tbody>{leaderboard}</tbody>
    </table></div>
    <p class="muted small">Only vendors named at least once are listed. The {zero} vendors with a 0% rate are counted in the findings but not named here.</p>

    <h2>How ChatGPT builds the shortlist</h2>
    <p>ChatGPT shows the web searches it runs before answering. In this study they usually already contained brand names, for example "best field service management software small HVAC business 2026 ServiceTitan Housecall Pro Jobber FieldEdge pricing features comparison", followed by one lookup per brand such as "Jobber pricing scheduling quotes invoicing official". The shortlist was decided before the vendor's own site was visited. The pages that feed that first search are independent comparison sites and vendors' own buying guides.</p>
    <p>Most-cited independent sites across all answers: {independent}.</p>

    <h3>Vendors whose own site was cited</h3>
    <p>Share of answers that cited at least one page on the vendor's own domain, next to its mention rate. This is a correlation from one study, not proof of cause.</p>
    <table class="ledger"><thead><tr><th>Vendor</th><th class="num">Own site cited in</th><th class="num">Mention rate</th></tr></thead><tbody>{owned_rows}</tbody></table>

    <h2>Every question, who won it, and what was cited</h2>
    <div style="overflow-x:auto"><table class="ledger">
      <thead><tr><th>Buyer question</th><th>Named most (answers)</th><th>Sources cited</th></tr></thead>
      <tbody>{prompt_rows}</tbody>
    </table></div>

    <h2>What this means for a smaller vendor</h2>
    <ul>
      <li><b>Get into the starting shortlist.</b> That means being accurately listed on the independent comparison pages the engines cite for your buyers' questions.</li>
      <li><b>Publish the page the engine is looking for.</b> Honest buying guides, comparisons and pricing pages on your own domain were among the pages cited.</li>
      <li><b>Measure rates, not screenshots.</b> The same question produced different shortlists across runs. A single answer proves nothing either way.</li>
    </ul>

    <h2>Method</h2>
    <p>{n_prompts} unbranded buyer questions, written the way an owner would ask an AI assistant. Each question was asked 3 times on ChatGPT with web search on, twice on Google AI Mode and once on Gemini, from a US location, through live scraped answers between 9 and 10 December 2026. A vendor counts as named when any of its names appears in the answer text. Citations are the links each answer returned. This is a small sample: treat rates as directional, and expect them to shift as models and sources change.</p>
    <details><summary>The {n_prompts} questions</summary><ol>{prompt_list}</ol></details>
    <p>Per-vendor results: <a href="/audits">public audits for 10 vendors</a>. Want this for your category? <a href="/ai-visibility-audit">Get a free AI visibility audit</a>.</p>
  </div>
</section>
</article>
"""

if __name__ == "__main__":
    main()
