"use strict";
const $ = (s) => document.querySelector(s);
const video = $("#video"), lyrics = $("#lyrics");

const state = {
  job: null,          // current job json
  segs: [],           // segments
  rendered: 0,        // number of lines in DOM
  active: -1,
  stopAt: null,       // single-line playback end time
  single: localStorage.single !== "0",
  ruby: localStorage.ruby || "hira",
  allZh: localStorage.allZh === "1",
  userScrollUntil: 0,
  pollTimer: null,
};

const ICON_EDIT = '<svg viewBox="0 0 24 24"><path d="M3 17.2V21h3.8L17.9 9.9l-3.8-3.8L3 17.2zM20.7 7a1 1 0 0 0 0-1.4l-2.3-2.3a1 1 0 0 0-1.4 0l-1.8 1.8 3.8 3.8L20.7 7z"/></svg>';
const ICON_DEL = '<svg viewBox="0 0 24 24"><path d="M9 3h6l1 2h4v2H4V5h4l1-2zM6 9h12l-.9 11.1a1 1 0 0 1-1 .9H7.9a1 1 0 0 1-1-.9L6 9zm4 2v8h1.5v-8H10zm2.5 0v8H14v-8h-1.5z"/></svg>';

// ------------------------------------------------------------ helpers
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = (t) => {  // m:ss.ss (h:mm:ss.ss for long streams)
  if (!isFinite(t)) t = 0;
  const cs = Math.round(t * 100);
  const h = Math.floor(cs / 360000), m = Math.floor(cs / 6000) % 60, s = ((cs % 6000) / 100).toFixed(2).padStart(5, "0");
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + s;
};
const kata2hira = (s) => s.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
const isKanji = (c) => /[一-鿿㐀-䶿々〆ヶ]/.test(c);

// furigana only over the kanji part: 食べる -> <ruby>食<rt>た</rt></ruby>べる
function furigana(o, h) {
  const oh = kata2hira(o);
  let p = 0, s = 0;
  while (p < o.length && p < h.length && !isKanji(o[p]) && oh[p] === h[p]) p++;
  while (s < o.length - p && s < h.length - p && !isKanji(o[o.length - 1 - s]) && oh[o.length - 1 - s] === h[h.length - 1 - s]) s++;
  const core = o.slice(p, o.length - s), coreH = h.slice(p, h.length - s);
  if (!core || !coreH) return esc(o);
  return esc(o.slice(0, p)) + `<ruby>${esc(core)}<rt>${esc(coreH)}</rt></ruby>` + esc(o.slice(o.length - s));
}

function origHTML(seg) {
  if (!seg.words || state.ruby === "none") return esc(seg.text);
  return seg.words.map((w) => {
    if (!w.h) return esc(w.o);
    if (state.ruby === "roma") return `<ruby>${esc(w.o)}<rt class="roma">${esc(w.r)}</rt></ruby>`;
    return w.k ? furigana(w.o, w.h) : esc(w.o);
  }).join("");
}

function zhHTML(seg) {
  if (seg.zh) return `<div class="zh">${esc(seg.zh)}</div>`;
  if (seg.edited || state.job?.status === "done") return `<div class="zh pending">（沒有翻譯）</div>`;
  return `<div class="zh pending">（翻譯中…）</div>`;
}

// ------------------------------------------------------------ rendering
function lineEl(seg, i) {
  const d = document.createElement("div");
  d.className = "line" + (state.ruby === "roma" ? " roma-mode" : "");
  d.dataset.i = i;
  d.innerHTML = `<button class="ts" title="編輯時間軸">${fmt(seg.start)}~${fmt(seg.end)}</button><div class="orig">${origHTML(seg)}</div>${zhHTML(seg)}<span class="tools"><button class="edit" title="修改／重新辨識這句">${ICON_EDIT}</button><button class="del" title="刪除這句">${ICON_DEL}</button></span>`;
  return d;
}

function renderAll() {
  window.renderShots?.();
  lyrics.innerHTML = "";
  state.rendered = 0;
  state.active = -1;
  updateRubySwitch();
  if (!state.segs.length) {
    lyrics.innerHTML = `<div class="hint">${state.job ? "辨識中，字幕會陸續出現…" : ""}</div>`;
    return;
  }
  appendNew();
}

// the kana / romaji switch is only shown when there is Japanese to annotate (hidden for English videos)
const hasReadings = (list) => list.some((s) => s.words?.some((w) => w.r));
function updateRubySwitch() {
  $("#rubyMode").hidden = !(hasReadings(state.segs) || hasReadings(window.shotList?.() || []));
}

// hour-long streams need a wider time column
const markLong = () => lyrics.classList.toggle("long", (state.segs[state.segs.length - 1]?.end || 0) >= 3600);

function appendNew() {
  if (state.rendered === 0) lyrics.innerHTML = "";
  const frag = document.createDocumentFragment();
  for (let i = state.rendered; i < state.segs.length; i++) frag.appendChild(lineEl(state.segs[i], i));
  lyrics.appendChild(frag);
  state.rendered = state.segs.length;
  markLong();
  updateRubySwitch();
}

function updateTranslations(newSegs) {
  for (let i = 0; i < Math.min(newSegs.length, state.rendered); i++) {
    const el = lyrics.children[i];
    if (!el) continue;
    if (newSegs[i].text !== state.segs[i].text) el.querySelector(".orig").innerHTML = origHTML(newSegs[i]);
    if (newSegs[i].zh !== state.segs[i].zh) el.querySelector(".zh").outerHTML = zhHTML(newSegs[i]);
  }
}

// ------------------------------------------------------------ active line tracking
function findIndex(t) {
  const a = state.segs;
  let lo = 0, hi = a.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (a[mid].start <= t + 0.05) { ans = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return ans;
}

function setActive(i) {
  if (i === state.active) return;
  const prev = state.active;
  state.active = i;
  const kids = lyrics.children;
  // update classes only in the changed range
  const lo = Math.max(0, Math.min(prev, i)), hi = Math.min(kids.length - 1, Math.max(prev, i));
  if (Math.abs(i - prev) > 200 || prev < 0) {
    for (let k = 0; k < kids.length; k++) {
      kids[k].classList.toggle("past", k < i);
      kids[k].classList.toggle("active", k === i);
    }
  } else {
    for (let k = lo; k <= hi; k++) {
      kids[k].classList.toggle("past", k < i);
      kids[k].classList.toggle("active", k === i);
    }
  }
  if (i >= 0 && kids[i]) scrollToLine(i, false);
}

function scrollToLine(i, force) {
  if (!force && Date.now() < state.userScrollUntil) { $("#btnSync").hidden = false; return; }
  const el = lyrics.children[i];
  if (!el) return;
  const target = el.offsetTop - lyrics.clientHeight * 0.38;
  lyrics.scrollTo({ top: target, behavior: "smooth" });
  $("#btnSync").hidden = true;
}

function tick() {
  const t = video.currentTime;
  if (state.stopAt != null && t >= state.stopAt) {
    video.pause();
    state.stopAt = null;
  }
  if (state.segs.length) setActive(findIndex(t));
  updateSeekUI();
  requestAnimationFrame(tick);
}

// user scrolling pauses auto-follow for a few seconds
["wheel", "touchmove"].forEach((ev) => lyrics.addEventListener(ev, () => { state.userScrollUntil = Date.now() + 4000; }, { passive: true }));
$("#btnSync").onclick = () => { state.userScrollUntil = 0; scrollToLine(state.active, true); };

// ------------------------------------------------------------ line click / right-click
lyrics.addEventListener("click", (e) => {
  const el = e.target.closest(".line");
  if (!el) return;
  const i = +el.dataset.i;
  if (picking) { togglePick(el, i); return; }
  if (e.target.closest(".edit")) { openLine(i); return; }
  if (e.target.closest(".ts")) { openLine(i, true); return; }
  if (e.target.closest(".del")) { deleteLines([i]); return; }
  const seg = state.segs[+el.dataset.i];
  video.currentTime = seg.start;
  state.stopAt = state.single ? seg.end : null;
  state.userScrollUntil = 0;
  video.play();
});
lyrics.addEventListener("contextmenu", (e) => {
  const el = e.target.closest(".line");
  if (!el) return;
  e.preventDefault();
  el.classList.toggle("show-zh");
});

// ------------------------------------------------------------ player controls
// both shapes use the same commands, so the browser can morph one into the other
const SHAPE = {
  play: "M8 5 L13.5 8.5 L13.5 15.5 L8 19 Z M13.5 8.5 L19 12 L19 12 L13.5 15.5 Z",
  pause: "M6 5 L10 5 L10 19 L6 19 Z M14 5 L18 5 L18 19 L14 19 Z",
};
function drawPlayButton() {
  $("#playPath").style.d = `path("${video.paused ? SHAPE.play : SHAPE.pause}")`;
}
function flashBezel(shape) {  // YouTube-like pop in the middle of the video
  const b = $("#bezel");
  $("#bezelPath").setAttribute("d", SHAPE[shape]);
  b.classList.remove("go");
  void b.offsetWidth;  // restart the animation
  b.classList.add("go");
}
const playPause = () => {
  if (!video.src) return;
  state.stopAt = null;
  const start = video.paused;
  if (start) video.play(); else video.pause();
  flashBezel(start ? "play" : "pause");
};
$("#btnPlay").onclick = playPause;
video.onclick = playPause;
let skipSec = [1, 2, 5, 10].includes(+localStorage.skipSec) ? +localStorage.skipSec : 5;
function skip(direction) {  // -1 back, 1 forward
  if (!video.duration) return;
  state.stopAt = null;
  video.currentTime = Math.max(0, Math.min(video.duration, video.currentTime + direction * skipSec));
}
$("#btnBack").onclick = () => skip(-1);
$("#btnFwd").onclick = () => skip(1);
const skipBox = $("#skipBox");
function showSkip() {
  document.querySelectorAll(".skipNum").forEach((el) => (el.textContent = skipSec));
  $("#skipMenu").querySelectorAll("button").forEach((b) => b.classList.toggle("on", +b.dataset.sec === skipSec));
  $("#btnBack").title = tr(`回放 ${skipSec} 秒`);
  $("#btnFwd").title = tr(`快進 ${skipSec} 秒`);
}
$("#btnSkipSet").onclick = () => skipBox.classList.toggle("open");
$("#skipMenu").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  skipSec = +b.dataset.sec;
  localStorage.skipSec = skipSec;
  showSkip();
  skipBox.classList.remove("open");
});
document.addEventListener("pointerdown", (e) => { if (!skipBox.contains(e.target)) skipBox.classList.remove("open"); });
document.addEventListener("keydown", (e) => { if (e.code === "Escape") skipBox.classList.remove("open"); });
showSkip();
video.onplay = video.onpause = video.onemptied = drawPlayButton;
drawPlayButton();

// defaultPlaybackRate too: loading another video would otherwise put the speed back to 1
const setRate = (r) => { video.defaultPlaybackRate = video.playbackRate = r; localStorage.rate = r; };
const toggle2x = () => setRate(video.playbackRate === 2 ? 1 : 2);
function showRate() {
  const r = video.playbackRate, label = $("#speedLabel"), btn = $("#btnSpeed");
  $("#speedMenu").querySelectorAll("button").forEach((b) => b.classList.toggle("on", +b.dataset.rate === r));
  if (label.textContent === r + "×") return;
  label.textContent = r + "×";
  btn.classList.toggle("on", r !== 1);
  btn.classList.remove("changed");
  void btn.offsetWidth;
  btn.classList.add("changed");
}
const speedBox = $("#speedBox");
$("#btnSpeed").onclick = () => speedBox.classList.toggle("open");
$("#speedMenu").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  setRate(+b.dataset.rate);
  speedBox.classList.remove("open");
});
document.addEventListener("pointerdown", (e) => { if (!speedBox.contains(e.target)) speedBox.classList.remove("open"); });
document.addEventListener("keydown", (e) => { if (e.code === "Escape") speedBox.classList.remove("open"); });
video.onratechange = showRate;
if (+localStorage.rate >= 0.25 && +localStorage.rate <= 4) video.defaultPlaybackRate = video.playbackRate = +localStorage.rate;
showRate();

function setSingle(on) {
  state.single = on;
  localStorage.single = on ? "1" : "0";
  $("#btnSingle").classList.toggle("on", on);
  $("#btnSingle").textContent = on ? "只播該句" : "點句後繼續播";
  if (!on) state.stopAt = null;
}
$("#btnSingle").onclick = () => setSingle(!state.single);

const vol = $("#vol");
vol.oninput = () => { video.volume = +vol.value; video.muted = video.volume === 0; };
$("#btnMute").onclick = () => { video.muted = !video.muted; };
video.onvolumechange = () => {
  vol.value = video.muted ? 0 : video.volume;
  $("#btnMute").style.opacity = video.muted ? 0.4 : 0.9;
  localStorage.volume = video.volume;
  localStorage.muted = video.muted ? "1" : "0";
};
if (localStorage.volume !== undefined) video.volume = Math.min(1, Math.max(0, +localStorage.volume || 0));
video.muted = localStorage.muted === "1";
$("#btnFull").onclick = () => {
  if (document.fullscreenElement) document.exitFullscreen(); else $("#app").requestFullscreen();  // the picture with the bar underneath
};

// seek bar
const seek = $("#seek");
function updateSeekUI() {
  const d = video.duration || 0, t = video.currentTime;
  const pct = d ? (t / d) * 100 : 0;
  $("#seekFill").style.width = pct + "%";
  $("#seekKnob").style.left = pct + "%";
  if (video.buffered.length && d) $("#seekBuf").style.width = (video.buffered.end(video.buffered.length - 1) / d) * 100 + "%";
  $("#time").textContent = `${fmt(t)} / ${fmt(d)}`;
}
function seekFromEvent(e) {
  const r = seek.getBoundingClientRect();
  const x = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
  if (video.duration) { state.stopAt = null; video.currentTime = x * video.duration; }
}
seek.addEventListener("pointerdown", (e) => {
  seek.setPointerCapture(e.pointerId);
  seek.classList.add("drag");
  seekFromEvent(e);
  const move = (ev) => seekFromEvent(ev);
  const up = () => { seek.classList.remove("drag"); seek.removeEventListener("pointermove", move); seek.removeEventListener("pointerup", up); };
  seek.addEventListener("pointermove", move);
  seek.addEventListener("pointerup", up);
});

// keyboard
document.addEventListener("keydown", (e) => {
  if (document.body.classList.contains("live-mode")) return;  // the hidden video must not start playing
  if (e.target.matches("input, select, textarea") || document.querySelector("dialog[open]")) return;
  if (isKey(e, "play")) { e.preventDefault(); playPause(); }
  else if (isKey(e, "back")) { e.preventDefault(); skip(-1); }
  else if (isKey(e, "forward")) { e.preventDefault(); skip(1); }
  else if (isKey(e, "speed")) toggle2x();
  else if (isKey(e, "mute")) video.muted = !video.muted;
  else if (isKey(e, "full")) { e.preventDefault(); $("#btnFull").click(); }
});

// remember playback position per video
setInterval(() => {
  if (state.job && video.currentTime > 1) localStorage["pos_" + state.job.id] = video.currentTime;
}, 3000);

// ------------------------------------------------------------ display settings
function setRuby(v) {
  state.ruby = v;
  localStorage.ruby = v;
  document.querySelectorAll("#rubyMode button, #liveRuby button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
  window.redrawLive?.();  // one choice for the video, the live stream and the floating subtitles
  // re-render keeping per-line translation toggles
  const shown = new Set([...lyrics.querySelectorAll(".line.show-zh")].map((el) => el.dataset.i));
  const keepScroll = lyrics.scrollTop;
  renderAll();
  shown.forEach((i) => lyrics.children[i] && lyrics.children[i].classList.add("show-zh"));
  lyrics.scrollTop = keepScroll;
  setActive(findIndex(video.currentTime));
}
document.querySelectorAll("#rubyMode button, #liveRuby button").forEach((b) => (b.onclick = () => setRuby(b.dataset.v)));

function setAllZh(on) {
  state.allZh = on;
  localStorage.allZh = on ? "1" : "0";
  lyrics.classList.toggle("all-zh", on);
  $("#shots").classList.toggle("all-zh", on);
  $("#btnAllZh").classList.toggle("on", on);
}
$("#btnAllZh").onclick = () => setAllZh(!state.allZh);

// ------------------------------------------------------------ jobs
const STAGE = { queued: "排隊中", subs: "字幕", download: "下載中", remux: "轉檔中", model: "下載模型", transcribe: "語音辨識", refine: "Gemini", translate: "翻譯", done: "完成" };

// One bar for the whole job. It glides to each reported position and, between reports, drifts slowly
// towards the "ceiling" so long silent steps (model loading, a Gemini request) don't look frozen.
const bar = { job: null, shown: 0, target: 0, ceiling: 0, label: "" };

// ------------------------------------------------------------ notices
let toastTimer = 0, toldQuota = "";
function toast(message) {
  const el = $("#toast");
  el.textContent = tr(message);
  (document.querySelector("dialog[open]") || document.body).appendChild(el);  // an open dialog covers the rest of the page
  el.hidden = false;
  el.classList.remove("in");
  void el.offsetWidth;  // restart the animation
  el.classList.add("in");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 10000);
}
$("#toast").onclick = () => ($("#toast").hidden = true);
const outOfQuota = (message) => typeof message === "string" && message.includes("Gemini 用量已經用完");
const plainFetch = window.fetch.bind(window);
window.fetch = async (...args) => {  // whichever button ran out of Gemini quota, say so where it can't be missed
  const r = await plainFetch(...args);
  if (!r.ok) r.clone().json().then((j) => outOfQuota(j.detail) && toast(j.detail)).catch(() => {});
  else if (args[1]?.method === "POST") r.clone().json().then((j) => outOfQuota(j.note) && toast(j.note)).catch(() => {});
  return r;
};

function showStatus(job) {
  if (job.notice && localStorage["notice_" + job.id] !== job.notice) {  // said once per video
    localStorage["notice_" + job.id] = job.notice;
    toast(job.notice);
  }
  if (job.status === "error" && outOfQuota(job.message) && toldQuota !== job.id + job.message) {
    toldQuota = job.id + job.message;
    toast(job.message.replace(/^錯誤：/, ""));
  }
  const st = $("#status"), txt = $("#statusText");
  const again = $("#btnRetry");
  if (job.status === "done") {  // finished, but say so if lines were left without a translation, and offer them
    const left = (job.segments || []).filter((s) => !s.zh && !s.edited).length;
    bar.job = null;
    st.hidden = !left;
    if (!left) return;
    txt.classList.remove("err");
    txt.textContent = tr(`有 ${left} 句沒有翻譯`);
    $("#statusBar").hidden = true;
    again.hidden = false;
    again.textContent = "補翻";
    return;
  }
  again.textContent = "重試";
  st.hidden = false;
  const err = job.status === "error";
  const target = job.overall ?? job.progress ?? 0;
  if (bar.job !== job.id || job.status === "queued") Object.assign(bar, { job: job.id, shown: target });
  Object.assign(bar, { target, ceiling: Math.min(job.ceiling ?? target, 0.99) });
  bar.label = err ? tr(job.message) : `${tr(STAGE[job.stage] || job.stage)}　${tr(job.message || "")}`;
  txt.classList.toggle("err", err);
  $("#statusBar").hidden = err;
  $("#btnRetry").hidden = !err;
  if (err) { bar.job = null; txt.textContent = bar.label; } else drawBar();
}
function drawBar() {
  $("#statusBar div").style.width = bar.shown * 100 + "%";
  $("#statusText").textContent = `${bar.label}　${Math.floor(bar.shown * 100)}%`;
}
setInterval(() => {
  if (!bar.job || $("#status").hidden) return;
  if (bar.shown < bar.target) bar.shown += Math.max((bar.target - bar.shown) * 0.15, 0.001);
  else bar.shown += Math.max(bar.ceiling - bar.shown, 0) * 0.008;
  bar.shown = Math.min(bar.shown, Math.max(bar.ceiling, bar.target));
  drawBar();
}, 150);

async function openJob(id) {
  setPicking(false);
  clearTimeout(state.pollTimer);
  const r = await fetch(`/api/jobs/${id}`);
  if (!r.ok) { delete localStorage.lastJob; return; }  // that video was deleted
  const job = await r.json();
  state.job = job;
  state.segs = job.segments || [];
  localStorage.lastJob = id;
  $("#btnCloseVideo").hidden = false;
  window.loadShots?.(id);
  $("#title").textContent = job.title || "";
  document.title = (job.title || "") + " — Subtitle Translator";
  video.removeAttribute("src");
  video.load();
  $("#videoEmpty").hidden = false;
  $("#videoEmpty").textContent = "準備影片中…";
  renderAll();
  applyJob(job, true);
}

// done with this video: back to the empty screen (it stays in the library)
$("#btnCloseVideo").onclick = () => {
  if (state.job && video.currentTime > 1) localStorage["pos_" + state.job.id] = video.currentTime;
  clearTimeout(state.pollTimer);
  setPicking(false);
  window.closeShots();
  video.pause();
  video.removeAttribute("src");
  video.load();
  Object.assign(state, { job: null, segs: [], stopAt: null });
  bar.job = null;
  delete localStorage.lastJob;
  $("#title").textContent = "尚未開啟影片";
  document.title = "Subtitle Translator";
  $("#videoEmpty").hidden = false;
  $("#videoEmpty").textContent = "按「＋ 新增」開始";
  $("#status").hidden = $("#btnCloseVideo").hidden = true;
  showTarget(null);
  showQuality(null);
  renderAll();
  updateSeekUI();
};

// the word list has changed: put what is new on screen, and keep looking while translations are being redone
let following = 0;
async function refreshLines() {
  const id = state.job?.id;
  if (!id || state.job.status !== "done") return;  // a video being processed is polled anyway
  const job = await (await fetch(`/api/jobs/${id}`)).json();
  if (state.job?.id !== id) return;
  const segs = job.segments || [];
  segs.slice(0, state.rendered).forEach((s, i) => {
    const old = state.segs[i], el = lyrics.children[i];
    if (!old || !el || JSON.stringify([old.words, old.zh]) === JSON.stringify([s.words, s.zh])) return;
    const next = lineEl(s, i);
    next.className = el.className;  // what is lit, opened or picked stays so
    el.replaceWith(next);
  });
  state.job = job;
  state.segs = segs;
  updateRubySwitch();
}
window.wordsChanged = async (pending) => {
  const mine = ++following;
  if (state.job) window.loadShots(state.job.id);
  for (;;) {
    await refreshLines();
    if (!pending || mine !== following) return;
    await new Promise((ok) => setTimeout(ok, 1500));
    pending = (await (await fetch("/api/words")).json()).pending;
  }
};

// translation language of the open video
function showTarget(job) {
  $("#trLang").hidden = !job;
  const now = job?.target === "en" ? "en" : "zh";
  document.querySelectorAll("#trLang button").forEach((b) => b.classList.toggle("on", b.dataset.v === now));
}
document.querySelectorAll("#trLang button").forEach((b) => (b.onclick = async () => {
  const id = state.job.id, fd = new FormData();
  if (b.classList.contains("on")) return;
  fd.append("target", b.dataset.v);
  const r = await fetch(`/api/jobs/${id}/target`, { method: "POST", body: fd });
  if (!r.ok) { alert((await r.json().catch(() => ({}))).detail || "切換失敗"); return; }
  const job = await (await fetch(`/api/jobs/${id}`)).json();
  if (state.job?.id !== id) return;
  setPicking(false);
  clearTimeout(state.pollTimer);
  const keep = lyrics.scrollTop;
  state.job = job;
  state.segs = job.segments || [];
  renderAll();
  lyrics.scrollTop = keep;
  window.loadShots?.(id);
  setAllZh(true);  // switching language means the user wants to read it
  applyJob(job, false);
}));

// picture quality of a video that came from a web address
const qualBox = $("#qualBox");
function showQuality(job) {
  qualBox.hidden = !(job && /^https?:/.test(job.source.replace(/^"/, "")) && job.has_media);
  if (qualBox.hidden) return;
  const asked = job.requality || job.height || 1080;
  $("#btnQual").textContent = job.requality ? `換成 ${job.requality}p…` : `${job.real_height || asked}p`;
  $("#btnQual").disabled = job.status !== "done";
  qualBox.querySelectorAll("[data-h]").forEach((b) => b.classList.toggle("on", +b.dataset.h === asked));
}
$("#btnQual").onclick = () => qualBox.classList.toggle("open");
$("#qualMenu").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-h]");
  if (!b) return;
  qualBox.classList.remove("open");
  const id = state.job.id, fd = new FormData();
  fd.append("height", b.dataset.h);
  const r = await fetch(`/api/jobs/${id}/quality`, { method: "POST", body: fd });
  if (!r.ok) { alert(tr((await r.json().catch(() => ({}))).detail || "切換失敗")); return; }
  if (state.job?.id === id) { clearTimeout(state.pollTimer); delete localStorage["notice_" + id]; poll(); }
});
document.addEventListener("pointerdown", (e) => { if (!qualBox.contains(e.target)) qualBox.classList.remove("open"); });

function applyJob(job, first) {
  if (!first) {
    const newSegs = job.segments || [];
    // Gemini may split / insert lines → if timing changed, rebuild the list
    const changed = newSegs.length < state.rendered ||
      state.segs.slice(0, state.rendered).some((s, i) => !newSegs[i] || s.start !== newSegs[i].start || s.end !== newSegs[i].end);
    if (changed) {
      const keepScroll = lyrics.scrollTop;
      state.segs = newSegs;
      renderAll();
      lyrics.scrollTop = keepScroll;
    } else {
      updateTranslations(newSegs);
      state.segs = newSegs;
      if (newSegs.length > state.rendered) appendNew();
    }
  }
  if (!first && job.status === "done" && state.job?.status !== "done") window.loadShots?.(job.id);
  state.job = job;
  if (job.status === "done") state.segs.forEach((s, i) => {  // nothing is being translated any more
    const el = !s.zh && lyrics.children[i]?.querySelector(".zh");
    if (el) el.outerHTML = zhHTML(s);
  });
  showTarget(job);
  if (job.title) $("#title").textContent = (job.subs ? "［原生字幕］" : job.cc_rejected ? "［CC 太亂，改用辨識］" : "") + job.title;
  const src = `/api/jobs/${job.id}/media${job.media_v ? `?v=${job.media_v}` : ""}`;
  if (job.has_media && video.getAttribute("src") !== src) {
    const swapped = !!video.getAttribute("src") && !first;  // the same video in another quality: carry on where it was
    const pos = swapped ? video.currentTime : +localStorage["pos_" + job.id] || 0, playing = swapped && !video.paused;
    video.src = src;
    $("#videoEmpty").hidden = true;
    video.addEventListener("loadedmetadata", () => { if (pos) video.currentTime = pos; if (playing) video.play(); }, { once: true });
  }
  showQuality(job);
  showStatus(job);
  if (job.status !== "done" && job.status !== "error") {
    state.pollTimer = setTimeout(poll, 800);
  }
}

async function poll() {
  if (!state.job) return;
  const id = state.job.id;
  try {
    const job = await (await fetch(`/api/jobs/${id}`)).json();
    if (state.job && state.job.id === id) applyJob(job, false);
  } catch {
    state.pollTimer = setTimeout(poll, 3000);
  }
}

$("#btnRetry").onclick = async () => {
  const id = state.job.id;
  await fetch(`/api/jobs/${id}/retry`, { method: "POST" });
  openJob(id);
};

// edit / redo a single line
const dlgLine = $("#dlgLine");

// "local or Gemini" for the redo buttons in both edit dialogs; the choice is remembered
function showEngine(dlg, hasKey) {
  dlg.dataset.engine = hasKey && localStorage.redoEngine === "gemini" ? "gemini" : "local";
  const seg = dlg.querySelector(".engineSeg");
  seg.hidden = !hasKey;
  seg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === dlg.dataset.engine));
}
document.querySelectorAll(".engineSeg button").forEach((b) => (b.onclick = () => {
  localStorage.redoEngine = b.dataset.v;
  showEngine(b.closest("dialog"), true);
}));
let editing = null;  // {job, index, origStart, hasKey}

async function openLine(i, focusTime) {
  const job = state.job;
  if (job.status !== "done" && job.status !== "error") { alert("影片還在處理中，跑完才能修改。"); return; }
  const seg = state.segs[i];
  video.pause();
  state.stopAt = null;
  const set = await (await fetch("/api/settings")).json();
  editing = { job: job.id, index: i, origStart: seg.start };
  $("#edText").value = seg.text;
  $("#edZh").value = seg.zh || "";
  $("#edStart").value = seg.start;
  $("#edEnd").value = seg.end;
  $("#edMsg").textContent = "";
  $("#edTitle").textContent = "修改這一句";
  $("#edDelete").hidden = false;
  showEngine(dlgLine, set.has_key);
  dlgLine.showModal();
  if (focusTime) $("#edStart").select();
}

// type in a line the recognition missed, starting where the video is now
async function openNewLine() {
  const job = state.job;
  if (!job) { alert("先開啟一部影片。"); return; }
  if (job.status !== "done" && job.status !== "error") { alert("影片還在處理中，跑完才能修改。"); return; }
  video.pause();
  state.stopAt = null;
  const set = await (await fetch("/api/settings")).json();
  const inside = state.segs.find((s) => s.start <= video.currentTime && video.currentTime < s.end);
  const start = inside ? inside.end : video.currentTime;  // don't start on top of an existing line
  const next = state.segs.find((s) => s !== inside && s.start >= start);
  const end = next && next.start - start >= 0.5 ? Math.min(start + 3, next.start) : start + 2;
  editing = { job: job.id, index: -1, origStart: 0, isNew: true };
  $("#edText").value = "";
  $("#edZh").value = "";
  $("#edStart").value = start.toFixed(2);
  $("#edEnd").value = end.toFixed(2);
  $("#edTitle").textContent = "新增一句";
  $("#edDelete").hidden = true;
  $("#edMsg").textContent = "譯文留白的話，儲存時會自動翻譯。";
  showEngine(dlgLine, set.has_key);
  dlgLine.showModal();
  $("#edText").focus();
}
$("#btnAddLine").onclick = openNewLine;

async function saveNewLine() {
  const asked = editing;
  let zh = $("#edZh").value;
  if (!$("#edText").value.trim()) { $("#edMsg").textContent = "請先輸入原文。"; $("#edText").focus(); return; }
  if (!zh.trim() && !asked.noAuto) {
    $("#edMsg").textContent = "翻譯中…";
    const j = await postLine("line/redo", { mode: "translate", engine: dlgLine.dataset.engine });
    if (editing !== asked || !dlgLine.open) return;
    if (!j) { asked.noAuto = true; $("#edMsg").textContent = "翻譯失敗。再按一次「儲存」會先不含翻譯存入。"; return; }
    zh = j.zh;
  }
  const saved = await postLine("lines/add", { zh });
  if (!saved) return;
  await reloadLines();
  dlgLine.close();
  lyrics.children[saved.index]?.scrollIntoView({ block: "center" });
}

function lineForm(extra) {
  const fd = new FormData();
  fd.append("index", editing.index);
  fd.append("orig_start", editing.origStart);
  fd.append("start", $("#edStart").value);
  fd.append("end", $("#edEnd").value);
  fd.append("text", $("#edText").value);
  for (const [k, v] of Object.entries(extra)) fd.append(k, v);
  return fd;
}

async function postLine(path, extra) {
  const buttons = dlgLine.querySelectorAll(".redo button, .actions button:not(#edCancel)");
  buttons.forEach((b) => (b.disabled = true));
  try {
    const r = await fetch(`/api/jobs/${editing.job}/${path}`, { method: "POST", body: lineForm(extra) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "請確認時間欄位有填好");
    return j;
  } catch (err) {
    $("#edMsg").textContent = "❌ " + tr(err.message);
    return null;
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}

async function reloadLines() {
  const job = await (await fetch(`/api/jobs/${editing.job}`)).json();
  if (!state.job || state.job.id !== job.id) return;
  const keep = lyrics.scrollTop;
  state.job = job;
  state.segs = job.segments || [];
  renderAll();
  lyrics.scrollTop = keep;
  state.userScrollUntil = Date.now() + 4000;
}

dlgLine.querySelectorAll(".redo [data-mode]").forEach((b) => {
  b.onclick = async () => {
    const asked = editing;
    $("#edMsg").textContent = b.dataset.mode === "asr" ? "處理中…（重新辨識要一點時間）" : "翻譯中…";
    const j = await postLine("line/redo", { mode: b.dataset.mode, engine: dlgLine.dataset.engine });
    if (!j || editing !== asked || !dlgLine.open) return;
    $("#edText").value = j.text;
    $("#edZh").value = j.zh;
    $("#edMsg").textContent = "✔ 已填入結果，確認後按「儲存」。";
  };
});
dlgLine.querySelectorAll(".nudge button").forEach((b) => {
  b.onclick = () => {
    const input = $("#" + b.parentElement.dataset.for);
    const v = b.hasAttribute("data-now") ? video.currentTime : +input.value + +b.dataset.d;
    input.value = Math.max(0, v).toFixed(2);
  };
});
$("#edPlay").onclick = () => {
  video.currentTime = +$("#edStart").value;
  state.stopAt = +$("#edEnd").value;
  video.play();
};
$("#edCancel").onclick = () => dlgLine.close();
dlgLine.addEventListener("close", () => { video.pause(); state.stopAt = null; });
$("#formLine").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (editing.isNew) return saveNewLine();
  if (await postLine("line", { zh: $("#edZh").value })) { await reloadLines(); dlgLine.close(); }
});
$("#edDelete").onclick = async () => {
  if (await deleteLines([editing.index])) dlgLine.close();
};

// deleting: one line (🗑 / dialog) or several ticked lines
let picking = null;  // Set of line indexes while in select mode

async function deleteLines(indexes) {
  const job = state.job;
  if (!job || !indexes.length) return false;
  if (job.status !== "done" && job.status !== "error") { alert("影片還在處理中，跑完才能修改。"); return false; }
  const what = indexes.length === 1 ? `「${state.segs[indexes[0]].text.slice(0, 30)}」` : `所選的 ${indexes.length} 句`;
  if (!confirm(`刪除${what}？刪掉後無法復原。`)) return false;
  const fd = new FormData();
  fd.append("items", JSON.stringify(indexes.map((i) => [i, state.segs[i].start])));
  const r = await fetch(`/api/jobs/${job.id}/lines/delete`, { method: "POST", body: fd });
  if (!r.ok) { alert((await r.json().catch(() => ({}))).detail || "刪除失敗"); return false; }
  setPicking(false);
  editing = { job: job.id };
  await reloadLines();
  return true;
}

function setPicking(on) {
  picking = on ? new Set() : null;
  lyrics.classList.toggle("picking", on);
  lyrics.querySelectorAll(".line.picked").forEach((el) => el.classList.remove("picked"));
  $("#btnPick").classList.toggle("on", on);
  $("#pickBar").hidden = !on;
  updatePickBar();
}
function updatePickBar() {
  const n = picking ? picking.size : 0;
  $("#pickCount").textContent = n ? `已選 ${n} 句` : "點字幕來勾選";
  $("#pickDelete").disabled = !n;
}
function togglePick(el, i) {
  if (!picking.delete(i)) picking.add(i);
  el.classList.toggle("picked", picking.has(i));
  updatePickBar();
}
$("#btnPick").onclick = () => setPicking(!picking && state.segs.length > 0);
$("#pickCancel").onclick = () => setPicking(false);
$("#pickDelete").onclick = () => deleteLines([...picking]);

// interface language
document.querySelectorAll("#uiLang button").forEach((b) => {
  b.classList.toggle("on", b.dataset.v === UI_LANG);
  b.onclick = () => { if (b.dataset.v !== UI_LANG) { localStorage.uiLang = b.dataset.v; location.reload(); } };
});

// settings dialog
let dirs = { data: "", model: "" };  // folders as shown when the dialog opened
document.querySelectorAll("[data-pick]").forEach((b) => (b.onclick = async () => {
  const input = $("#" + b.dataset.pick), fd = new FormData();
  fd.append("initial", input.value);
  b.disabled = true;
  try {
    const r = await fetch("/api/pick-folder", { method: "POST", body: fd });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail || r.statusText);
    if (j.path) input.value = j.path;
  } catch (err) {
    alert(err.message);
  } finally {
    b.disabled = false;
  }
}));
async function saveFolders() {
  const data = $("#inDataDir").value.trim(), model = $("#inModelDir").value.trim();
  if (data === dirs.data && model === dirs.model) return true;
  const moved = data !== dirs.data, fd = new FormData();
  fd.append("data_dir", data);
  fd.append("model_dir", model);
  if (moved && $("#inMove").checked) fd.append("move", "1");
  if (moved) {  // let go of the video file so it can be moved
    $("#btnSaveSet").textContent = $("#inMove").checked ? "搬移影片中…" : "切換資料夾中…";
    $("#video").pause();
  }
  const src = $("#video").getAttribute("src");
  if (moved && src) { $("#video").removeAttribute("src"); $("#video").load(); }
  const r = await fetch("/api/storage", { method: "POST", body: fd });
  const j = await r.json();
  if (!r.ok) {
    if (moved && src) $("#video").src = src;
    $("#dirState").textContent = "❌ " + tr(j.detail || r.statusText);  // shown next to the folder fields
    $("#dirState").hidden = false;
    $("#dirState").scrollIntoView({ block: "nearest" });
    return false;
  }
  if (j.left_behind) alert(`已搬到新資料夾。舊資料夾有 ${j.left_behind} 個影片資料夾刪不掉（可能正在被使用），可以稍後手動刪除。`);
  if (moved) location.reload();
  return true;
}
const dlgSet = $("#dlgSet");
window.dlgSet = dlgSet;
async function refreshSettings() {
  const s = await (await fetch("/api/settings")).json();
  $("#inEngine").value = s.engine;
  $("#inOcr").value = s.ocr_engine;
  $("#inKey").value = "";
  dirs = { data: s.data_dir === s.default_data_dir ? "" : s.data_dir, model: s.model_dir };
  $("#inDataDir").value = dirs.data;
  $("#inDataDir").placeholder = tr("預設：") + s.default_data_dir;
  $("#inModelDir").value = dirs.model;
  $("#inMove").checked = true;
  $("#dirState").textContent = s.data_warning;
  $("#dirState").hidden = !s.data_warning;
  $("#dirBox").open = !!s.data_warning;
  $("#keyState").textContent = s.has_key ? `已設定 ${s.key_hint}（留空 = 不變更）` : "尚未設定";
  $("#inAutoLocal").checked = s.auto_local;
  keys.fill(s.keys);
  $("#keyBox").open = false;
  return s;
}
$("#btnSet").onclick = async () => { await refreshSettings(); dlgSet.showModal(); };
$("#formSet").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData();
  fd.append("engine", $("#inEngine").value);
  fd.append("ocr_engine", $("#inOcr").value);
  fd.append("auto_local", $("#inAutoLocal").checked ? "1" : "0");
  fd.append("keys", keys.value());
  const key = $("#inKey").value.trim();
  if (key) fd.append("gemini_key", key);
  $("#btnSaveSet").disabled = true;
  $("#btnSaveSet").textContent = key ? "測試 key 中…" : "儲存中…";
  try {
    const r = await fetch("/api/settings", { method: "POST", body: fd });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail || r.statusText);
    keys.fill(j.keys);
    if (j.model) alert(`Key 可以用！模型：${j.model}`);
    if (await saveFolders()) dlgSet.close();
  } catch (err) {
    $("#keyState").textContent = "❌ " + tr(err.message);
  } finally {
    $("#btnSaveSet").disabled = false;
    $("#btnSaveSet").textContent = "儲存";
  }
});

function upload(url, body, onProgress) {  // fetch() cannot report upload progress
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", url);
    if (onProgress) x.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    x.onload = () => {
      let j = {};
      try { j = JSON.parse(x.responseText); } catch { /* not json */ }
      if (x.status < 300) resolve(j); else reject(new Error(j.detail || x.statusText));
    };
    x.onerror = () => reject(new Error("連不到本機程式"));
    x.send(body);
  });
}

// new job dialog
const dlgNew = $("#dlgNew");
$("#btnNew").onclick = async () => {
  $("#inSource").value = ""; $("#inFile").value = "";
  $("#inTarget").value = localStorage.target || UI_LANG;
  $("#inSubs").checked = localStorage.useSubs !== "0";
  $("#inHeight").value = localStorage.height || "1080";
  dlgNew.showModal(); $("#inSource").focus();
  try {
    const s = await (await fetch("/api/settings")).json();
    $("#noKeyWarn").hidden = s.has_key || s.engine === "local";
  } catch { /* ignore */ }
};
$("#goSettings").onclick = async (e) => { e.preventDefault(); dlgNew.close(); await refreshSettings(); dlgSet.showModal(); };
$("#formNew").addEventListener("submit", async (e) => {
  if (e.submitter && e.submitter.value === "cancel") return;
  e.preventDefault();
  const fd = new FormData();
  fd.append("source", $("#inSource").value.trim());
  fd.append("lang", $("#inLang").value);
  fd.append("use_subs", $("#inSubs").checked ? "1" : "0");
  fd.append("target", $("#inTarget").value);
  fd.append("height", $("#inHeight").value);
  localStorage.height = $("#inHeight").value;
  fd.append("sound", $("#inSound").value);
  localStorage.target = $("#inTarget").value;
  localStorage.useSubs = $("#inSubs").checked ? "1" : "0";
  const f = $("#inFile").files[0];
  if (f) fd.append("file", f);
  if (!fd.get("source") && !f) { $("#inSource").focus(); return; }
  $("#btnCreate").disabled = true;
  $("#btnCreate").textContent = f ? "上傳中…" : "建立中…";
  try {
    const { id } = await upload("/api/jobs", fd, f && ((part) => ($("#btnCreate").textContent = `${tr("上傳中…")} ${Math.floor(part * 100)}%`)));
    dlgNew.close();
    openJob(id);
  } catch (err) {
    alert("建立失敗：" + tr(err.message));
  } finally {
    $("#btnCreate").disabled = false;
    $("#btnCreate").textContent = "開始";
  }
});

// library dialog
const dlgLib = $("#dlgLib");
window.dlgLib = dlgLib;
$("#btnLib").onclick = async () => {
  const list = await (await fetch("/api/jobs")).json();
  const box = $("#libList");
  box.innerHTML = list.length ? "" : `<div class="empty">還沒有任何影片</div>`;
  for (const j of list) {
    const row = document.createElement("div");
    row.className = "libItem";
    const st = j.status === "done" ? "完成" : j.status === "error" ? "錯誤" : `${tr(STAGE[j.stage] || j.stage)} ${Math.floor((j.overall ?? j.progress ?? 0) * 100)}%`;
    row.innerHTML = `<div class="t">${esc(j.title || j.id)}</div><div class="s">${esc(st)}</div><button class="del" title="刪除">✕</button>`;
    row.onclick = () => { dlgLib.close(); openJob(j.id); };
    row.querySelector(".del").onclick = async (ev) => {
      ev.stopPropagation();
      if (!confirm(`刪除「${j.title}」？\n（正在處理的會停止；下載的影片和字幕會從電腦刪除，無法復原。你原本的檔案不會動）`)) return;
      const open = state.job && state.job.id === j.id;
      if (open) {  // let go of the video file first
        clearTimeout(state.pollTimer);
        video.removeAttribute("src");
        video.load();
      }
      const r = await fetch(`/api/jobs/${j.id}`, { method: "DELETE" });
      if (!r.ok) { alert("刪除失敗"); return; }
      row.remove();
      localStorage.removeItem("pos_" + j.id);
      if (open) { localStorage.removeItem("lastJob"); location.reload(); }
    };
    box.appendChild(row);
  }
  dlgLib.showModal();
};

// ------------------------------------------------------------ init
setSingle(state.single);
setAllZh(state.allZh);
document.querySelectorAll("#rubyMode button, #liveRuby button").forEach((b) => b.classList.toggle("on", b.dataset.v === state.ruby));
requestAnimationFrame(tick);
if (localStorage.lastJob) setTimeout(() => openJob(localStorage.lastJob).catch(() => localStorage.removeItem("lastJob")));

// ------------------------------------------------------------ switches: a white pill that slides to the choice
document.querySelectorAll(".seg").forEach((seg) => {
  const place = () => {
    const on = seg.querySelector("button.on");
    const width = on ? on.offsetWidth : 0;
    seg.style.setProperty("--x", (on ? on.offsetLeft : 0) + "px");
    seg.style.setProperty("--w", width + "px");
    if (width && !seg.classList.contains("ready")) requestAnimationFrame(() => seg.classList.add("ready"));  // no slide on first show
    if (!width) seg.classList.remove("ready");
  };
  new MutationObserver((changes) => { if (changes.some((c) => c.target !== seg)) place(); })
    .observe(seg, { subtree: true, attributes: true, attributeFilter: ["class"] });
  const sizes = new ResizeObserver(place);
  [seg, ...seg.querySelectorAll("button")].forEach((el) => sizes.observe(el));
});
