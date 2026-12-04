const ICON_SWAP = '<svg viewBox="0 0 24 24"><path d="M7 4 2 9l5 5v-3.5h9v-3H7V4zm10 6v3.5H8v3h9V20l5-5-5-5z"/></svg>';

// Text captured from the picture: drag a box on the video -> OCR + translation, listed in its own tab.
const shotsEl = $("#shots"), wrap = $("#videoWrap");
const cap = { on: false, start: null, box: null, busy: false };
let shots = [], shotsJob = null, marked = null;
const zhOpen = new Set();  // captures whose translation was opened by right-click

// ------------------------------------------------------------ tabs
function setTab(name) {
  $("#right").classList.toggle("shots-tab", name === "shots");
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  $("#lyrics").hidden = name !== "speech";
  shotsEl.hidden = name !== "shots";
  $("#btnPick").hidden = name !== "speech";
  if (name === "shots") setPicking(false);
}
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => setTab(b.dataset.tab)));

// ------------------------------------------------------------ list
function renderShots() {
  $("#shotCount").textContent = shots.length || "";
  const keep = shotsEl.scrollTop;
  shotsEl.innerHTML = shots.length ? "" : '<div class="hint">按影片右上角「擷取畫面文字」新增</div>';
  for (const s of shots) {
    const d = document.createElement("div");
    d.className = "line shot" + (state.ruby === "roma" ? " roma-mode" : "") + (marked && marked.id === s.id ? " active" : "") + (zhOpen.has(s.id) ? " show-zh" : "");
    d.dataset.id = s.id;
    d.innerHTML = `<button class="ts" title="跳到這個畫面">${fmt(s.t)}</button><div class="orig">${origHTML(s)}</div>` +
      (s.zh ? `<div class="zh">${esc(s.zh)}</div>` : `<div class="zh pending">（沒有翻譯）</div>`) +
      `<span class="tools"><button class="swap" title="取代語音文字">${ICON_SWAP}</button><button class="edit" title="修改">${ICON_EDIT}</button><button class="del" title="刪除">${ICON_DEL}</button></span>`;
    shotsEl.appendChild(d);
  }
  shotsEl.scrollTop = keep;
  updateRubySwitch();
}
window.renderShots = renderShots;
window.shotList = () => shots;

async function loadShots(id) {
  if (id !== shotsJob) { shotsJob = id; shots = []; clearMark(); endCapture(); renderShots(); }
  const r = await fetch(`/api/jobs/${id}/shots`);
  if (r.ok && shotsJob === id) { shots = await r.json(); renderShots(); }
}
window.loadShots = loadShots;

shotsEl.addEventListener("click", async (e) => {
  const el = e.target.closest(".shot");
  if (!el) return;
  const s = shots.find((x) => x.id === el.dataset.id);
  if (e.target.closest(".swap")) { showShot(s); return openReplace(s); }
  if (e.target.closest(".edit")) return openShot(s);
  if (e.target.closest(".del")) {
    if (!confirm(`刪除「${s.text.slice(0, 30)}」？刪掉後無法復原。`)) return;
    await fetch(`/api/jobs/${shotsJob}/shots/${s.id}`, { method: "DELETE" });
    if (marked && marked.id === s.id) clearMark();
    return loadShots(shotsJob);
  }
  showShot(s);
});

shotsEl.addEventListener("contextmenu", (e) => {
  const el = e.target.closest(".shot");
  if (!el) return;
  e.preventDefault();
  if (el.classList.toggle("show-zh")) zhOpen.add(el.dataset.id); else zhOpen.delete(el.dataset.id);
});

// ------------------------------------------------------------ jump to the frame and show the box
function frameRect() {  // where the picture really is inside the video area (object-fit: contain)
  const v = video.getBoundingClientRect(), w = wrap.getBoundingClientRect();
  const scale = Math.min(v.width / video.videoWidth, v.height / video.videoHeight);
  const width = video.videoWidth * scale, height = video.videoHeight * scale;
  return { left: v.left - w.left + (v.width - width) / 2, top: v.top - w.top + (v.height - height) / 2, width, height };
}
function drawMark() {
  const m = $("#shotMark");
  m.hidden = !marked || !video.videoWidth;
  if (m.hidden) return;
  const f = frameRect(), [x, y, w, h] = marked.box;
  Object.assign(m.style, { left: f.left + x * f.width + "px", top: f.top + y * f.height + "px",
    width: w * f.width + "px", height: h * f.height + "px" });
}
function clearMark() {
  marked = null;
  drawMark();
  shotsEl.querySelectorAll(".active").forEach((el) => el.classList.remove("active"));
}
function showShot(s) {
  if (!video.src) return;
  endCapture();
  video.pause();
  state.stopAt = null;
  video.currentTime = s.t;
  marked = s;
  drawMark();
  shotsEl.querySelectorAll(".shot").forEach((el) => el.classList.toggle("active", el.dataset.id === s.id));
}
new ResizeObserver(drawMark).observe(wrap);
video.addEventListener("loadedmetadata", drawMark);
video.addEventListener("play", () => { clearMark(); endCapture(); });
video.addEventListener("seeking", () => { if (marked && Math.abs(video.currentTime - marked.t) > 0.05) clearMark(); });
video.addEventListener("emptied", clearMark);

// ------------------------------------------------------------ capture mode
async function startCapture() {
  if (cap.on) return endCapture();
  if (!state.job || !video.videoWidth) { alert("先開啟一部有畫面的影片。"); return; }
  video.pause();
  state.stopAt = null;
  clearMark();
  cap.on = true;
  $("#capLayer").hidden = false;
  $("#btnCapture").classList.add("on");
  resetBox();
  const s = await (await fetch("/api/settings")).json();
  cap.engine = s.ocr_engine === "gemini" && s.has_key ? "gemini" : "local";
}
function resetBox() {
  cap.box = cap.start = null;
  $("#capRect").hidden = true;
  $("#capBar").hidden = true;
  $("#capHint").textContent = "拖曳框出文字（Esc 取消）";
}
function endCapture() {
  if (cap.busy) return;
  cap.on = false;
  $("#capLayer").hidden = true;
  $("#btnCapture").classList.remove("on");
}
$("#btnCapture").onclick = startCapture;

const layer = $("#capLayer");
const point = (e) => { const r = wrap.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
function dragRect(a, b) {  // rectangle between two points, kept inside the picture
  const f = frameRect();
  const cx = (v) => Math.max(f.left, Math.min(f.left + f.width, v)), cy = (v) => Math.max(f.top, Math.min(f.top + f.height, v));
  const x1 = cx(Math.min(a[0], b[0])), x2 = cx(Math.max(a[0], b[0])), y1 = cy(Math.min(a[1], b[1])), y2 = cy(Math.max(a[1], b[1]));
  return { f, x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
}
function paint(r) {
  const el = $("#capRect");
  el.hidden = false;
  Object.assign(el.style, { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px" });
}
layer.addEventListener("pointerdown", (e) => {
  if (cap.busy || e.target.closest("#capBar")) return;
  resetBox();
  cap.start = point(e);
  layer.setPointerCapture(e.pointerId);
});
layer.addEventListener("pointermove", (e) => { if (cap.start) paint(dragRect(cap.start, point(e))); });
layer.addEventListener("pointerup", (e) => {
  if (!cap.start) return;
  const r = dragRect(cap.start, point(e));
  cap.start = null;
  if (r.w < 12 || r.h < 12) return resetBox();
  paint(r);
  cap.box = [(r.x - r.f.left) / r.f.width, (r.y - r.f.top) / r.f.height, r.w / r.f.width, r.h / r.f.height];
  $("#capBar").hidden = false;
  $("#capHint").textContent = cap.engine === "gemini" ? "使用 Gemini 辨識" : "使用本機辨識";
});

$("#capRedo").onclick = resetBox;
$("#capCancel").onclick = endCapture;
document.addEventListener("keydown", (e) => { if (e.code === "Escape" && cap.on) endCapture(); });
document.querySelectorAll("#capBar [data-action]").forEach((b) => {
  b.onclick = async () => {
    const job = state.job.id, [x, y, w, h] = cap.box;
    const fd = new FormData();
    Object.entries({ t: video.currentTime, x, y, w, h, engine: cap.engine }).forEach(([k, v]) => fd.append(k, v));
    cap.busy = true;
    $("#capBar").hidden = true;
    $("#capHint").textContent = cap.engine === "gemini" ? "辨識中…" : "辨識中…（本機第一次要載入模型，約需 10～30 秒）";
    try {
      const r = await fetch(`/api/jobs/${job}/shots`, { method: "POST", body: fd });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "擷取失敗");
      cap.busy = false;
      endCapture();
      if (state.job.id !== job) return;
      await loadShots(job);
      setTab("shots");
      showShot(j.shot);
      shotsEl.querySelector(`[data-id="${j.shot.id}"]`)?.scrollIntoView({ block: "center" });
      if (j.note) alert(tr(j.note));
      if (b.dataset.action === "replace") openReplace(j.shot);
    } catch (err) {
      cap.busy = false;
      $("#capBar").hidden = false;
      $("#capHint").textContent = "❌ " + tr(err.message);
    }
  };
});

// ------------------------------------------------------------ edit dialog
const dlgShot = $("#dlgShot");
let editingShot = null;
async function openShot(s) {
  showShot(s);
  editingShot = { job: shotsJob, id: s.id };
  $("#shText").value = s.text;
  $("#shZh").value = s.zh || "";
  $("#shTime").value = s.t;
  $("#shMsg").textContent = "按「儲存」才會套用。";
  const set = await (await fetch("/api/settings")).json();
  dlgShot.querySelectorAll('[data-engine="gemini"]').forEach((b) => (b.hidden = !set.has_key));
  dlgShot.showModal();
}
async function postShot(path, fields) {
  const buttons = dlgShot.querySelectorAll("button:not(#shCancel)");
  buttons.forEach((b) => (b.disabled = true));
  const fd = new FormData();
  Object.entries(fields).forEach(([k, v]) => fd.append(k, v));
  try {
    const r = await fetch(`/api/jobs/${editingShot.job}/shots/${editingShot.id}${path}`, { method: "POST", body: fd });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "請確認欄位都有填好");
    return j;
  } catch (err) {
    $("#shMsg").textContent = "❌ " + tr(err.message);
    return null;
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}
dlgShot.querySelectorAll("[data-mode]").forEach((b) => {
  b.onclick = async () => {
    const asked = editingShot;
    $("#shMsg").textContent = "處理中…";
    const j = await postShot("/redo", { mode: b.dataset.mode, engine: b.dataset.engine, text: $("#shText").value });
    if (!j || editingShot !== asked) return;
    $("#shText").value = j.text;
    $("#shZh").value = j.zh;
    $("#shMsg").textContent = tr(j.note || "✔ 已填入結果，確認後按「儲存」。");
  };
});
$("#shCancel").onclick = () => dlgShot.close();
$("#formShot").addEventListener("submit", async (e) => {
  e.preventDefault();
  const j = await postShot("", { t: $("#shTime").value, text: $("#shText").value, zh: $("#shZh").value });
  if (!j) return;
  dlgShot.close();
  await loadShots(editingShot.job);
  showShot(j);
});

// ------------------------------------------------------------ replace speech text
const dlgReplace = $("#dlgReplace");
let swap = null;  // {job, shot} while replacing

const oneLine = (t) => t.split(/\n+/).map((x) => x.trim()).filter(Boolean).join(state.job.lang === "ja" ? "" : " ");
const lineAt = (t) => {  // the speech line spoken at (or nearest to) time t
  let best = -1, gap = Infinity;
  state.segs.forEach((s, i) => {
    const d = t < s.start ? s.start - t : t > s.end ? t - s.end : 0;
    if (d < gap) { gap = d; best = i; }
  });
  return best;
};
const inRange = (a, b) => state.segs.filter((s) => (s.start + s.end) / 2 >= a && (s.start + s.end) / 2 < b);

function openReplace(shot) {
  if (state.job.status !== "done" && state.job.status !== "error") { alert("影片還在處理中，跑完才能取代語音文字。"); return; }
  swap = { job: state.job.id, shot };
  const near = state.segs[lineAt(shot.t)];
  $("#rpText").value = oneLine(shot.text);
  $("#rpZh").value = oneLine(shot.zh || "");
  $("#rpStart").value = near ? near.start : shot.t;
  $("#rpEnd").value = near ? near.end : (shot.t + 2).toFixed(2);
  $("#rpMsg").textContent = "";
  describeRange();
  dlgReplace.showModal();
}
function describeRange() {
  const a = +$("#rpStart").value, b = +$("#rpEnd").value;
  const hit = b > a ? inRange(a, b) : [];
  $("#rpAffect").textContent = b <= a ? "結束時間要大於開始時間。" : !hit.length ? "這段時間沒有語音文字，會新增一句。"
    : tr(`會取代 ${hit.length} 句：`) + "\n" + hit.slice(0, 5).map((s) => `${fmt(s.start)}　${s.text.slice(0, 24)}`).join("\n") + (hit.length > 5 ? "\n…" : "");
}
["rpStart", "rpEnd"].forEach((id) => ($("#" + id).oninput = describeRange));

async function sendReplace(fields) {
  const fd = new FormData();
  Object.entries({ text: $("#rpText").value, zh: $("#rpZh").value, ...fields }).forEach(([k, v]) => fd.append(k, v));
  const r = await fetch(`/api/jobs/${swap.job}/replace`, { method: "POST", body: fd });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "取代失敗，請確認時間欄位");
  const job = await (await fetch(`/api/jobs/${swap.job}`)).json();
  if (state.job.id !== job.id) return;
  state.job = job;
  state.segs = job.segments || [];
  setTab("speech");
  renderAll();
  video.pause();
  video.currentTime = state.segs[j.index].start;
  state.userScrollUntil = 0;
  setTimeout(() => { state.active = -1; setActive(findIndex(video.currentTime)); scrollToLine(j.index, true); }, 150);
}

$("#formReplace").addEventListener("submit", async (e) => {  // by time range
  e.preventDefault();
  try {
    await sendReplace({ start: $("#rpStart").value, end: $("#rpEnd").value });
    dlgReplace.close();
  } catch (err) { $("#rpMsg").textContent = "❌ " + tr(err.message); }
});
$("#rpCancel").onclick = () => dlgReplace.close();

function stopChoosing() {
  if (!swap) return;
  swap.choosing = false;
  $("#chooseBar").hidden = true;
  lyrics.classList.remove("choosing");
  lyrics.querySelectorAll(".suggest").forEach((el) => el.classList.remove("suggest"));
}
$("#rpPick").onclick = () => {  // by clicking the line
  if (!$("#rpText").value.trim()) { $("#rpMsg").textContent = "❌ 原文不能空白。"; return; }
  dlgReplace.close();
  setTab("speech");
  setPicking(false);
  swap.choosing = true;
  $("#chooseBar").hidden = false;
  lyrics.classList.add("choosing");
  const i = lineAt(swap.shot.t), el = lyrics.children[i];
  if (el) { el.classList.add("suggest"); state.userScrollUntil = Date.now() + 60000; el.scrollIntoView({ block: "center" }); }
};
$("#chooseCancel").onclick = () => { stopChoosing(); state.userScrollUntil = 0; };
lyrics.addEventListener("click", async (e) => {  // capture phase: runs instead of the normal jump
  if (!swap || !swap.choosing) return;
  e.stopImmediatePropagation();
  const el = e.target.closest(".line");
  if (!el) return;
  const i = +el.dataset.i, seg = state.segs[i];
  if (!confirm(`用「${$("#rpText").value.slice(0, 30)}」\n取代「${seg.text.slice(0, 30)}」？`)) return;
  try {
    stopChoosing();
    await sendReplace({ index: i, orig_start: seg.start });
  } catch (err) { alert(tr(err.message)); }
}, true);
document.addEventListener("keydown", (e) => { if (e.code === "Escape") stopChoosing(); });
video.addEventListener("emptied", stopChoosing);

setTab("speech");
