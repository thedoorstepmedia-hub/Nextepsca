// Run: node --test tests/
const test = require("node:test");
const assert = require("node:assert");
const handler = require("../api/audit-request.js");
const { validate } = handler;

function fakeRes() {
  const res = { code: 0, body: null, headers: {} };
  res.status = (c) => { res.code = c; return res; };
  res.json = (b) => { res.body = b; return res; };
  res.setHeader = (k, v) => { res.headers[k] = v; };
  return res;
}

test("validate accepts a complete request and flags free-mail", () => {
  const { data, error } = validate({ name: "Ann", email: "ann@gmail.com", website: "acme.io" });
  assert.equal(error, undefined);
  assert.equal(data.freeMail, "yes");
});

test("validate rejects missing fields, bad email and bad website", () => {
  assert.match(validate({ name: "", email: "a@b.co", website: "x.com" }).error, /fill in/);
  assert.match(validate({ name: "A", email: "nope", website: "x.com" }).error, /email/);
  assert.match(validate({ name: "A", email: "a@b.co", website: "localhost" }).error, /website/);
});

test("validate trims and caps field length", () => {
  const { data } = validate({ name: "  A  ", email: "a@b.co", website: "x.com", notes: "n".repeat(5000) });
  assert.equal(data.name, "A");
  assert.equal(data.notes.length, 2000);
});

test("honeypot submissions are silently accepted and not sent", async () => {
  const res = fakeRes();
  await handler({ method: "POST", headers: {}, body: { name: "A", email: "a@b.co", website: "x.com", company_url: "spam" } }, res);
  assert.equal(res.code, 200);
  assert.equal(res.body.success, true);
});

test("without RESEND_API_KEY the API asks the page to fall back to email", async () => {
  delete process.env.RESEND_API_KEY;
  const res = fakeRes();
  await handler({ method: "POST", headers: { "x-forwarded-for": "1.1.1.1" }, body: { name: "A", email: "a@b.co", website: "x.com" } }, res);
  assert.equal(res.code, 503);
  assert.equal(res.body.fallback, true);
});

test("non-POST is rejected", async () => {
  const res = fakeRes();
  await handler({ method: "GET", headers: {} }, res);
  assert.equal(res.code, 405);
});

test("rate limit kicks in after 5 requests from one IP", async () => {
  let last;
  for (let i = 0; i < 6; i++) {
    last = fakeRes();
    await handler({ method: "POST", headers: { "x-forwarded-for": "9.9.9.9" }, body: {} }, last);
  }
  assert.equal(last.code, 429);
});
