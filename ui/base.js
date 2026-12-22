"use strict";
const $ = (id) => document.getElementById(id);
const safe = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
function notify(text) {
  $("message").textContent = text;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => ($("message").textContent = ""), 4900);
}
async function request(
  url,
  body,
  method = body === undefined ? "GET" : "POST",
) {
  const headers = { "X-Local": "review" };
  if (body !== undefined && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const res = await fetch(url, { method, headers, body });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : err.detail?.[0]?.msg || "Check your input and try again.",
    );
  }
  return res.json();
}
function task(button, fn, wait = "Working…") {
  return async (ev) => {
    ev?.preventDefault();
    const el = $(button),
      label = el.textContent;
    el.disabled = true;
    el.textContent = wait;
    try {
      await fn(ev);
    } catch (e) {
      const dialog = document.querySelector("dialog[open]");
      if (dialog) dialog.close();
      notify(e.message);
    } finally {
      el.disabled = false;
      el.textContent = label;
    }
  };
}
function metrics(items) {
  $("metrics").innerHTML = items
    .map(
      ([key, value]) =>
        "<div><small>" +
        safe(key) +
        "</small><strong>" +
        safe(value) +
        "</strong></div>",
    )
    .join("");
}
function badge(text, warn = false) {
  return (
    '<span class="' + (warn ? "warn" : "pill") + '">' + safe(text) + "</span>"
  );
}
function download(name, data) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
window.addEventListener("unhandledrejection", (ev) =>
  notify(ev.reason.message),
);
document
  .querySelectorAll("[data-close]")
  .forEach((b) => (b.onclick = () => b.closest("dialog").close()));
