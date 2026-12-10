// Progressive enhancement only: every page is fully readable without this file.
(function () {
  "use strict";

  // Reveal-on-scroll for elements marked .reveal
  var items = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && items.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add("in"); });
  }

  // Free-audit form: POST to /api/audit-request; fall back to a pre-filled email if the API is unavailable.
  var form = document.getElementById("audit-form");
  if (!form) return;
  var status = form.querySelector(".form-status");

  function setStatus(text, kind) {
    status.textContent = text;
    status.className = "form-status " + kind;
  }

  function mailtoFallback(data) {
    var body = "Name: " + data.name + "\nWork email: " + data.email + "\nCompany website: " + data.website +
      "\nCompetitors: " + (data.competitors || "") + "\nNotes: " + (data.notes || "");
    window.location.href = "mailto:sujith@nexteps.ca?subject=" + encodeURIComponent("Free AI visibility audit: " + data.website) +
      "&body=" + encodeURIComponent(body);
  }

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var data = Object.fromEntries(new FormData(form).entries());
    if (!data.name || !data.email || !data.website) { setStatus("Please fill in your name, work email and website.", "err"); return; }
    var button = form.querySelector("button[type=submit]");
    button.disabled = true;
    setStatus("Sending…", "");
    fetch("/api/audit-request", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (json) { return { ok: res.ok, json: json }; });
    }).then(function (r) {
      if (r.ok && r.json.success) {
        form.reset();
        setStatus("Got it. Your audit lands in your inbox within 2 business days.", "ok");
      } else if (r.json && r.json.fallback) {
        setStatus("Opening your email app so you can send the request directly…", "ok");
        mailtoFallback(data);
      } else {
        setStatus((r.json && r.json.error) || "Something went wrong. Email sujith@nexteps.ca instead.", "err");
      }
    }).catch(function () {
      setStatus("Opening your email app so you can send the request directly…", "ok");
      mailtoFallback(data);
    }).finally(function () { button.disabled = false; });
  });
})();
