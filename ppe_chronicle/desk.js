const video = $("clip"),
  canvas = $("overlay"),
  ctx = canvas.getContext("2d");
let data,
  active = 0;
function frame() {
  if (!data) return;
  const idx = Math.min(
    data.frames.length - 1,
    Math.floor(video.currentTime * data.fps + 0.001),
  );
  $("seek").value = idx;
  $("time").textContent =
    (idx / data.fps).toFixed(1) +
    " / " +
    (data.frames.length / data.fps).toFixed(1) +
    "s";
  const [l, t, r, b] = data.policy.zone;
  const w = data.width,
    h = data.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#f8a32631";
  ctx.strokeStyle = "#f9bc52";
  ctx.lineWidth = 2;
  ctx.setLineDash([9, 5]);
  ctx.fillRect(l * w, t * h, (r - l) * w, (b - t) * h);
  ctx.strokeRect(l * w, t * h, (r - l) * w, (b - t) * h);
  ctx.setLineDash([]);
  ctx.font = "bold 13px system-ui";
  ctx.fillStyle = "#352817";
  ctx.fillRect(l * w, b * h - 22, 115, 22);
  ctx.fillStyle = "#ffdd86";
  ctx.fillText("Restricted zone", l * w + 6, b * h - 6);
  for (const p of data.frames[idx]) {
    const [x, y, right, base] = p.box,
      selected = data.events[active]?.track === p.id;
    const label =
      "#" +
      p.id +
      "  " +
      ["helmet", "vest"]
        .map((k) =>
          p[k] === "absent"
            ? "No " + k
            : p[k] === "uncertain"
              ? k + " ?"
              : k + " ✓",
        )
        .join(" · ");
    const bad = [p.helmet, p.vest].includes("absent");
    ctx.strokeStyle = bad ? "#ff7245" : "#56ffbf";
    ctx.lineWidth = selected ? 4 : 2;
    ctx.strokeRect(x, y, right - x, base - y);
    const tw = ctx.measureText(label).width + 14,
      tx = Math.min(x, w - tw),
      ty = Math.max(0, y - 26);
    ctx.fillStyle = "#102330";
    ctx.fillRect(tx, ty, tw, 24);
    ctx.fillStyle = ctx.strokeStyle;
    ctx.fillText(label, tx + 7, ty + 17);
  }
}
function animate() {
  frame();
  if (!video.paused) requestAnimationFrame(animate);
}
video.onplay = () => {
  $("play").textContent = "Pause";
  animate();
};
video.onpause = () => {
  $("play").textContent = "Play";
  frame();
};
video.onseeked = frame;
$("play").onclick = () => (video.paused ? video.play() : video.pause());
$("seek").oninput = (e) => {
  video.pause();
  video.currentTime = e.target.value / data.fps;
};
function select(i, seek = true) {
  active = i;
  $("events").innerHTML =
    data.events
      .map(
        (e, k) =>
          '<button type="button" class="choice ' +
          (i === k ? "active" : "") +
          '" data-i="' +
          k +
          '">' +
          safe(e.rule) +
          " · #" +
          e.track +
          "<small>" +
          (e.start / data.fps).toFixed(1) +
          "s — " +
          ((e.end + 1) / data.fps).toFixed(1) +
          "s · " +
          safe(e.review?.verdict || "Pending") +
          "</small></button>",
      )
      .join("") || "<small>No sustained events at this threshold.</small>";
  const e = data.events[i];
  $("review").hidden = !e;
  if (e) {
    $("context").textContent =
      e.rule + " · Track " + e.track + " · " + e.seconds + "s";
    $("note").value = e.review?.note || "";
    $("verdict").value = e.review?.verdict || "Uncertain";
    if (seek) {
      video.pause();
      video.currentTime = (e.start + e.end) / 2 / data.fps;
    }
  }
  frame();
}
function display(res, i = 0) {
  const changed = data?.id !== res.id;
  data = res;
  localStorage.setItem("clip", data.id);
  localStorage.setItem("policy", JSON.stringify(data.policy));
  $("panel").hidden = false;
  const unseen = data.events.filter((e) => !e.review).length;
  $("pending").textContent = unseen + " pending";
  metrics([
    ["Tracks", new Set(data.frames.flat().map((p) => p.id)).size],
    ["Frames", data.frames.length],
    ["Events", data.events.length],
    ["Reviewed", data.events.length - unseen],
  ]);
  $("title").textContent = data.synthetic
    ? "Yard 01 · Synthetic clip"
    : "Local recording";
  $("engine").textContent = data.model;
  $("speed").textContent =
    data.fps +
    " fps playback · " +
    data.analysis_fps +
    " fps analysis, excluding decode";
  $("seek").max = data.frames.length - 1;
  $("left").value = Math.round(data.policy.zone[0] * 100);
  $("right").value = Math.round(data.policy.zone[2] * 100);
  $("duration").value = data.policy.seconds;
  if (changed) {
    video.onloadedmetadata = () => select(i);
    video.src = "/video/" + data.id;
  } else select(i, false);
}
$("events").onclick = (e) => {
  const el = e.target.closest("[data-i]");
  if (el) select(+el.dataset.i);
};
$("demo").onclick = task(
  "demo",
  async () => display(await request("/demo", {})),
  "Analyzing…",
);
$("policy").onsubmit = task("apply", async () =>
  display(
    await request("/events/" + data.id, {
      zone: [+$("left").value / 100, 0.48, +$("right").value / 100, 0.94],
      seconds: +$("duration").value,
    }),
  ),
);
$("review").onsubmit = task("save", async () => {
  display(
    await request("/decide/" + data.id, {
      ...data.policy,
      event: data.events[active].id,
      note: $("note").value,
      verdict: $("verdict").value,
    }),
    active,
  );
  notify("Recorded locally");
});
$("export").onclick = () => {
  if (data) download("incident-review.json", data);
};
$("still").onclick = () => {
  const image = document.createElement("canvas");
  image.width = 800;
  image.height = 450;
  const g = image.getContext("2d");
  g.drawImage(video, 0, 0, 800, 450);
  g.drawImage(canvas, 0, 0);
  const a = document.createElement("a");
  a.download = "frame-" + $("seek").value + ".png";
  a.href = image.toDataURL();
  a.click();
};
$("open").onclick = () => {
  $("model").textContent = data?.external
    ? "ONNX detector available."
    : "Set PPE_ONNX to compatible local weights and restart the app to enable external analysis.";
  $("run").disabled = !data?.external;
  $("dialog").showModal();
};
$("upload").onsubmit = task("run", async () => {
  const res = await request("/upload", new FormData($("upload")));
  $("dialog").close();
  display(res);
});
$("erase").onclick = async () => {
  if (!confirm("Delete this clip and its review decisions?")) return;
  await request("/clips/" + data.id, undefined, "DELETE");
  localStorage.removeItem("clip");
  localStorage.removeItem("policy");
  video.pause();
  video.removeAttribute("src");
  video.load();
  data = null;
  $("panel").hidden = true;
  $("metrics").textContent = "Clip deleted. Load a sample to continue.";
};
const last = localStorage.getItem("clip");
const savedPolicy = JSON.parse(localStorage.getItem("policy") || "{}");
if (last)
  request("/events/" + last, savedPolicy)
    .then((x) => display(x))
    .catch(() => $("demo").click());
else $("demo").click();
