let requestVersion = 0;
let issues = [],
  last,
  historyRows = [],
  localMode = true;
function panel(title, html) {
  $("modalTitle").textContent = title;
  $("content").innerHTML = html;
  $("dialog").showModal();
}
async function read(code, rev, ref) {
  const rows = await request("/read/" + code + "/" + rev);
  panel(
    code + " · Revision " + rev + " · " + rows[0].state,
    rows
      .map(
        (r) =>
          '<article class="' +
          (ref === r.ref ? "soft" : "card") +
          '"><small>Page ' +
          r.page +
          " · § " +
          safe(r.ref) +
          "</small><p>" +
          safe(r.body) +
          "</p></article>",
      )
      .join(""),
  );
}
function list(recent = false) {
  $("library").classList.toggle("active", !recent);
  $("recent").classList.toggle("active", recent);
  $("items").innerHTML = recent
    ? historyRows
        .map(
          (r, i) =>
            '<button class="choice" data-q="' +
            i +
            '">' +
            safe(r.question) +
            "<small>Run again · " +
            safe(r.code || "All releases") +
            "</small></button>",
        )
        .join("") || "<small>No questions yet.</small>"
    : issues
        .map(
          (r, i) =>
            '<button class="choice" data-index="' +
            i +
            '"><div class="spread"><b>' +
            safe(r.code) +
            " · R" +
            r.rev +
            "</b>" +
            badge(
              r.active ? "Current" : r.state === "draft" ? "Draft" : "Archived",
              !r.active,
            ) +
            "</div><small>" +
            safe(r.title) +
            " · " +
            r.total +
            " clauses</small></button>",
        )
        .join("");
}
$("items").onclick = (e) => {
  const el = e.target.closest("button");
  if (!el) return;
  if (el.dataset.q !== undefined) {
    const old = historyRows[el.dataset.q];
    $("q").value = old.question;
    $("scope").value = old.code;
    if (localMode) $("query").requestSubmit();
  } else {
    const r = issues[el.dataset.index];
    read(r.code, r.rev);
  }
};
$("recent").onclick = () => list(true);
$("library").onclick = () => list();
function load(data) {
  issues = data.issues;
  const current = issues.filter((i) => i.active);
  const drafts = issues.filter((i) => i.state === "draft").length;
  metrics([
    ["Current releases", current.length],
    ["Indexed clauses", current.reduce((s, i) => s + i.total, 0)],
    ["Archived", issues.length - current.length - drafts],
    ["Drafts excluded", drafts],
  ]);
  $("scope").innerHTML =
    '<option value="">All current releases</option>' +
    current
      .map(
        (i) =>
          '<option value="' +
          safe(i.code) +
          '">' +
          safe(i.code + " · " + i.title) +
          "</option>",
      )
      .join("");
  $("num").textContent = issues.length + " issues";
  $("mode").textContent =
    (data.embeddings === "minilm" ? "Hybrid search" : "Lexical search") +
    " · " +
    data.generator;
  localMode = data.generator !== "azure";
  $("privacy").textContent = localMode
    ? "Local inference · Session history stays in this tab."
    : "Azure enabled. Submitting sends the question and best clause to the configured Azure deployment.";
  list();
}
function show(result) {
  const r = result.hits[0];
  $("response").innerHTML =
    '<div class="spread"><div class="kicker">Answer</div>' +
    badge(result.mode, !r) +
    '</div><p style="font:21px/1.55 Georgia,serif" id="answer">' +
    safe(result.text) +
    "</p>" +
    (r
      ? '<div><button class="plain" data-cite="0">' +
        safe(r.code) +
        " · Rev " +
        r.rev +
        " · Page " +
        r.page +
        " · § " +
        safe(r.ref) +
        ' ↗</button></div><div><button id="follow">Ask another question in ' +
        safe(r.code) +
        "</button></div>"
      : "");
  $("evidence").innerHTML =
    result.hits
      .map(
        (h, i) =>
          '<article class="card stack"><div class="spread"><button class="plain" data-cite="' +
          i +
          '">' +
          safe(h.code + " · " + h.title) +
          " ↗</button>" +
          badge("Rank score " + h.score) +
          "</div><p>" +
          safe(h.body) +
          "</p><small>Rev " +
          h.rev +
          " · Page " +
          h.page +
          " · Clause " +
          safe(h.ref) +
          "</small></article>",
      )
      .join("") ||
    "<small>No matching source. Try a specific document code or keyword.</small>";
}
document.addEventListener("click", (e) => {
  if (e.target.id === "follow") {
    $("scope").value = last.hits[0].code;
    $("q").value = "";
    $("q").focus();
    return;
  }
  const b = e.target.closest("[data-cite]");
  if (!b) return;
  const h = last.hits[b.dataset.cite];
  read(h.code, h.rev, h.ref);
});
$("query").onsubmit = task(
  "ask",
  async () => {
    const params = { question: $("q").value, code: $("scope").value };
    const version = ++requestVersion;
    const result = await request("/ask", params);
    if (version !== requestVersion) return;
    last = { ...params, ...result };
    historyRows.unshift(params);
    historyRows.length = Math.min(15, historyRows.length);
    list($("recent").classList.contains("active"));
    show(last);
  },
  "Searching…",
);
$("queries").onclick = (e) => {
  if (e.target.tagName === "BUTTON") {
    $("q").value = e.target.textContent;
    $("scope").value = "";
    if (localMode) $("query").requestSubmit();
  }
};
$("download").onclick = () => {
  if (last) download("evidence.json", last);
};
$("add").onclick = () => $("upload").showModal();
$("register").onsubmit = task("submit", async () => {
  const data = await request("/issue", new FormData($("register")));
  $("upload").close();
  requestVersion++;
  load(data);
  last = null;
  $("evidence").replaceChildren();
  $("response").textContent =
    "Register updated. Search again to use the latest releases.";
  notify("Issue saved");
});
$("compare").onclick = () => {
  const pairs = [];
  for (const a of issues)
    for (const b of issues)
      if (a.code === b.code && a.rev < b.rev) pairs.push([a, b]);
  pairs.sort((a, b) => b[1].active - a[1].active);
  panel(
    "Revision comparison",
    '<select id="pair" aria-label="Revision pair">' +
      pairs
        .map(
          ([a, b], i) =>
            '<option value="' +
            i +
            '">' +
            safe(a.code) +
            " · R" +
            a.rev +
            " (" +
            a.state +
            ") → R" +
            b.rev +
            " (" +
            b.state +
            ")</option>",
        )
        .join("") +
      '</select><div class="stack" id="diff"></div>',
  );
  $("pair").onchange = async () => {
    const sel = $("pair").value,
      [a, b] = pairs[sel],
      rows = await request("/diff/" + a.code + "/" + a.rev + "/" + b.rev);
    if (!$("pair") || sel !== $("pair").value) return;
    $("diff").innerHTML =
      rows
        .map(
          (x) =>
            '<div class="card stack"><div>' +
            badge(x.change) +
            " &nbsp; § " +
            safe(x.ref) +
            "</div>" +
            (x.before ? "<p><del>" + safe(x.before) + "</del></p>" : "") +
            (x.after ? '<p class="soft">' + safe(x.after) + "</p>" : "") +
            "</div>",
        )
        .join("") || "No clause changes.";
  };
  $("pair").onchange();
};
request("/issues").then((data) => {
  load(data);
  if (localMode) $("query").requestSubmit();
  else
    $("response").textContent =
      "Review the Azure disclosure before submitting.";
});
