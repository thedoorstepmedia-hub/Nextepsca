// Vercel serverless function: receives the free-audit form and emails it to the owner via Resend.
// Env: RESEND_API_KEY (required to send), AUDIT_TO (default sujith@nexteps.ca),
//      AUDIT_FROM (a sender on a domain verified in Resend, e.g. "Nexteps <audits@nexteps.ca>").
// Without RESEND_API_KEY it answers { fallback: true } and the page opens a pre-filled email instead.

const MAX = { name: 120, email: 200, website: 300, competitors: 500, notes: 2000 };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const FREE_MAIL = /@(gmail|yahoo|hotmail|outlook|icloud|aol|proton(mail)?)\./i;
const recent = new Map(); // ip -> [timestamps]; per-instance, light abuse brake only
const WINDOW_MS = 10 * 60 * 1000;
const LIMIT = 5;

/** @param {unknown} v @param {number} max @returns {string} */
function clean(v, max) {
  return typeof v === "string" ? v.trim().slice(0, max) : "";
}

/** @param {string} ip @returns {boolean} */
function rateLimited(ip) {
  const now = Date.now();
  const hits = (recent.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  recent.set(ip, [...hits, now]);
  return hits.length >= LIMIT;
}

/** @param {string} s @returns {string} */
function esc(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

/** @param {Record<string, unknown>} body @returns {{ data?: Record<string,string>, error?: string }} */
function validate(body) {
  const data = Object.fromEntries(Object.entries(MAX).map(([k, max]) => [k, clean(body[k], max)]));
  if (clean(body.company_url, 50)) return { error: "spam" }; // honeypot
  if (!data.name || !data.email || !data.website) return { error: "Please fill in your name, work email and website." };
  if (!EMAIL_RE.test(data.email)) return { error: "That email address doesn't look right." };
  if (!/\.[a-z]{2,}/i.test(data.website)) return { error: "Please enter your company website, e.g. yourcompany.com." };
  return { data: { ...data, freeMail: FREE_MAIL.test(data.email) ? "yes" : "no" } };
}

module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ success: false, error: "Method not allowed" });
  }
  const ip = String(req.headers["x-forwarded-for"] || "").split(",")[0].trim() || "unknown";
  if (rateLimited(ip)) return res.status(429).json({ success: false, error: "Too many requests. Please email sujith@nexteps.ca." });

  const { data, error } = validate(req.body || {});
  if (error === "spam") return res.status(200).json({ success: true });
  if (error) return res.status(400).json({ success: false, error });

  const key = process.env.RESEND_API_KEY;
  if (!key) return res.status(503).json({ success: false, fallback: true });

  const rows = Object.entries(data).map(([k, v]) => `<tr><td><b>${esc(k)}</b></td><td>${esc(v)}</td></tr>`).join("");
  try {
    const r = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        from: process.env.AUDIT_FROM || "Nexteps <onboarding@resend.dev>",
        to: [process.env.AUDIT_TO || "sujith@nexteps.ca"],
        reply_to: data.email,
        subject: `Free audit request: ${data.website}`,
        html: `<table>${rows}</table>`,
      }),
    });
    if (!r.ok) {
      console.error("resend failed", r.status, (await r.text()).slice(0, 300));
      return res.status(502).json({ success: false, fallback: true });
    }
    return res.status(200).json({ success: true });
  } catch (err) {
    console.error("resend error", err instanceof Error ? err.message : err);
    return res.status(502).json({ success: false, fallback: true });
  }
};

module.exports.validate = validate;
