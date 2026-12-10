# Nexteps — www.nexteps.ca

AI search visibility (AEO) service for B2B software companies.

- `src/pages/*.html` page bodies (JSON meta at top) + `src/layout.html` → `python build.py` → `public/`
- `gen_research.py` regenerates the research page from `../aeo-audits/data/analysis.json`
- `api/audit-request.js` Vercel function for the free-audit form (needs `RESEND_API_KEY`, `AUDIT_FROM`; falls back to mailto)
- Checks: `python tests/seo_check.py` and `node --test tests/api.test.js`
- Old sites are kept in `_archive/`.

Always run `python build.py` and commit `public/` before pushing; Vercel serves `public/` as-is.
