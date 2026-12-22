let report,
  index = 0,
  showLinks = true,
  filtered = false;
const img = new Image();
const canvas = $("sheet"),
  ctx = canvas.getContext("2d");
function draw() {
  if (!img.naturalWidth || !report) return;
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  ctx.drawImage(img, 0, 0);
  if (showLinks)
    for (const [a, b] of report.edges) {
      const [, , x, y] = report.items[a].box;
      const end = report.items[b].box;
      ctx.lineWidth = 5;
      ctx.strokeStyle = [a, b].includes(index) ? "#2d77c2" : "#39ab99";
      ctx.beginPath();
      ctx.moveTo(x, (y + report.items[a].box[1]) / 2);
      ctx.lineTo(end[0], (end[1] + end[3]) / 2);
      ctx.stroke();
    }
  report.items.forEach((it, i) => {
    const [l, t, r, b] = it.box,
      color = it.status === "Matched" ? "#007967" : "#ca630f";
    ctx.fillStyle = color + "14";
    ctx.fillRect(l - 9, t - 9, r - l + 18, b - t + 18);
    ctx.strokeStyle = index === i ? "#1756bf" : color;
    ctx.lineWidth = index === i ? 5 : 2;
    ctx.strokeRect(l - 9, t - 9, r - l + 18, b - t + 18);
    ctx.font = "bold 17px system-ui";
    ctx.textAlign = "center";
    ctx.fillStyle = color;
    ctx.fillText(it.kind, (l + r) / 2, b + 39);
  });
}
function choose(i) {
  index = i;
  const it = report.items[i];
  $("kind").value = it.kind;
  $("tag").value = it.tag;
  $("reason").value = "";
  $("expected").innerHTML =
    badge(it.status, it.status !== "Matched") +
    "<p>Register · " +
    safe(it.expected || "No matching entry") +
    "</p>" +
    (it.edited ? "<small>" + safe(it.reason) + "</small>" : "");
  const adj = report.edges
    .filter((e) => e.includes(i))
    .map((e) => report.items[e.find((v) => v !== i)].tag || "?");
  $("adjacent").textContent =
    "Connected to " + (adj.join(" and ") || "no detected neighbors");
  $("rows").innerHTML = report.items
    .map((it, j) =>
      filtered && it.status === "Matched"
        ? ""
        : '<tr data-i="' +
          j +
          '" class="' +
          (i === j ? "active" : "") +
          '"><td><button class="plain">' +
          safe(it.tag || "Unknown") +
          "</button></td><td>" +
          safe(it.kind) +
          "</td><td>" +
          Math.round(it.score * 100) +
          "%</td><td>" +
          badge(it.status, it.status !== "Matched") +
          "</td></tr>",
    )
    .join("");
  draw();
}
function display(data, i) {
  if (report?.id !== data.id) {
    filtered = false;
    $("filter").textContent = "Show exceptions";
  }
  report = data;
  localStorage.setItem("inspection", data.id);
  $("panel").hidden = false;
  $("model").textContent = data.method;
  $("xlsx").href = "/report/" + data.id;
  $("kind").innerHTML = data.kinds
    .map((k) => "<option>" + safe(k) + "</option>")
    .join("");
  $("rev").textContent = "Rev " + data.rev;
  const exceptions = data.items.filter((it) => it.status !== "Matched");
  metrics([
    ["Symbols", data.items.length],
    ["Connections", data.edges.length],
    ["Check required", exceptions.length],
    ["Missing from sheet", data.missing.length],
  ]);
  $("counts").innerHTML = Object.entries(data.counts)
    .map(
      ([k, n]) => '<div class="spread">' + safe(k) + "<b>" + n + "</b></div>",
    )
    .join("");
  $("missing").hidden = !data.missing.length;
  $("missing").textContent = "Missing tags · " + data.missing.join(", ");
  img.onload = draw;
  img.src = "/sheet/" + data.id;
  choose(i ?? Math.max(0, data.items.indexOf(exceptions[0])));
}
$("rows").onclick = (e) => {
  const row = e.target.closest("tr");
  if (row) choose(+row.dataset.i);
};
canvas.onclick = (e) => {
  const x = (e.offsetX * canvas.width) / canvas.clientWidth,
    y = (e.offsetY * canvas.height) / canvas.clientHeight;
  const i = report.items.findIndex(
    ({ box: [l, t, r, b] }) =>
      x > l - 14 && x < r + 14 && y > t - 16 && y < b + 16,
  );
  if (i >= 0) choose(i);
};
$("filter").onclick = () => {
  filtered = !filtered;
  $("filter").textContent = filtered ? "Show all" : "Show exceptions";
  choose(index);
};
$("lines").onclick = () => {
  showLinks = !showLinks;
  $("lines").textContent = showLinks ? "Hide links" : "Show links";
  draw();
};
$("edit").onsubmit = task("save", async () => {
  const data = await request("/review/" + report.id, {
    rev: report.rev,
    index,
    tag: $("tag").value,
    kind: $("kind").value,
    reason: $("reason").value,
  });
  display(data, index);
  notify("Correction saved");
});
$("json").onclick = () => download("inspection.json", report);
$("new").onclick = () => $("dialog").showModal();
$("import").onsubmit = task(
  "analyze",
  async () => {
    const form = new FormData($("import"));
    if (!form.get("register_file").size) form.delete("register_file");
    const data = await request("/inspect", form);
    $("dialog").close();
    display(data);
  },
  "Reading…",
);
$("sample").onclick = task("sample", async () =>
  display(await request("/sample", {})),
);
const saved = localStorage.getItem("inspection");
if (saved)
  request("/result/" + saved)
    .then((data) => display(data))
    .catch(() => $("sample").click());
else $("sample").click();
