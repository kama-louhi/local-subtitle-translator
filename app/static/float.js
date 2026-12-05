// Subtitles that float: over the enlarged picture (a box that can be dragged around), and in a small
// always-on-top window of their own so that other work can be done while listening.
(() => {
  const $ = (s) => document.querySelector(s);
  const inLive = () => document.body.classList.contains("live-mode");

  /** Whose subtitles to show. Floating ones that were opened on the live screen stay with the stream. */
  const fromLive = () => (floating?.live && window.liveControl.running()) || inLive();
  /** The line being spoken: {html, zh, roma} or null. */
  function current() {
    const l = fromLive() ? window.liveLine?.() : state.segs[findIndex(video.currentTime)];
    if (!l) return null;
    // a live line may have no translation yet (or at all): say so, or asking for it would seem to do nothing
    const zh = l.zh || (fromLive() ? tr(l.pending ? "（翻譯中…）" : "（這句沒有翻譯）") : "");
    return { html: origHTML(l), zh, roma: state.ruby === "roma" };
  }
  const wantsZh = () => (fromLive() ? localStorage.liveAllZh === "1" : state.allZh);
  const playing = () => (fromLive() ? true : !video.paused);

  function paint(el, line, show) {
    const key = JSON.stringify([line, show]);
    if (el.dataset.key === key) return;
    el.dataset.key = key;
    el.className = "line active" + (line?.roma ? " roma-mode" : "") + (show ? " show-zh" : "");
    el.innerHTML = line ? `<div class="orig">${line.html}</div><div class="zh">${esc(line.zh)}</div>` : '<div class="orig">…</div>';
  }

  // ------------------------------------------------------------ over the enlarged picture
  const box = document.createElement("div");
  box.id = "floatSub";
  box.innerHTML = "<div></div>";
  let boxZh = null, boxTimer = 0;
  let spot = JSON.parse(localStorage.floatSpot || "null") || { x: 0.5, y: 0.8 };
  let boxSize = +localStorage.floatSize || 28;

  function place() {
    const host = box.parentElement;
    if (!host) return;
    const x = Math.max(0, Math.min(host.clientWidth - box.offsetWidth, spot.x * host.clientWidth - box.offsetWidth / 2));
    const y = Math.max(0, Math.min(host.clientHeight - box.offsetHeight, spot.y * host.clientHeight - box.offsetHeight / 2));
    Object.assign(box.style, { left: x + "px", top: y + "px", fontSize: boxSize + "px" });
  }
  function refreshBox() {
    paint(box.firstChild, current(), boxZh ?? wantsZh());
    place();
  }
  document.addEventListener("fullscreenchange", () => {
    clearInterval(boxTimer);
    box.remove();
    const full = document.fullscreenElement?.id;
    const host = full === "app" ? $("#videoWrap") : full === "live" ? $("#liveLeft") : null;
    if (!host) return;
    boxZh = null;
    host.appendChild(box);
    refreshBox();
    boxTimer = setInterval(refreshBox, 150);
  });
  ["click", "dblclick", "pointerup"].forEach((name) => box.addEventListener(name, (e) => e.stopPropagation()));
  box.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    e.stopPropagation();
    boxZh = !box.firstChild.classList.contains("show-zh");
    refreshBox();
  });
  box.addEventListener("wheel", (e) => {
    e.preventDefault();
    boxSize = Math.max(14, Math.min(72, boxSize + (e.deltaY < 0 ? 2 : -2)));
    localStorage.floatSize = boxSize;
    refreshBox();
  }, { passive: false });
  box.addEventListener("pointerdown", (e) => {
    e.stopPropagation();
    if (e.button !== 0) return;
    const host = box.parentElement.getBoundingClientRect(), mine = box.getBoundingClientRect();
    const dx = e.clientX - (mine.left + mine.width / 2), dy = e.clientY - (mine.top + mine.height / 2);
    box.setPointerCapture(e.pointerId);
    const move = (ev) => {
      spot = { x: (ev.clientX - dx - host.left) / host.width, y: (ev.clientY - dy - host.top) / host.height };
      place();
    };
    const up = () => {
      localStorage.floatSpot = JSON.stringify(spot);
      box.removeEventListener("pointermove", move);
      box.removeEventListener("pointerup", up);
      box.removeEventListener("pointercancel", up);
    };
    box.addEventListener("pointermove", move);
    box.addEventListener("pointerup", up);
    box.addEventListener("pointercancel", up);
  });

  // ------------------------------------------------------------ a window of its own
  var floating = null;  // {kind: "native", live} or {kind: "page", win, line, live}
  let sending = false, sentAt = 0;
  const buttons = document.querySelectorAll(".btnFloat");
  const mark = () => buttons.forEach((b) => b.classList.toggle("on", !!floating));

  /** The line as [{o: text, r: reading above it}], for the see-through subtitles. */
  function tokensOf(html) {
    const t = document.createElement("template");
    t.innerHTML = html || "";
    return [...t.content.childNodes].map((n) => {
      if (n.nodeName !== "RUBY") return { o: n.textContent, r: "" };
      const reading = [...n.querySelectorAll("rt")].map((x) => x.textContent).join("");
      return { o: [...n.childNodes].filter((x) => x.nodeName !== "RT" && x.nodeName !== "RP").map((x) => x.textContent).join(""), r: reading };
    });
  }

  function stop() {
    if (floating?.kind === "page") floating.win.close();
    floating = null;
    mark();
  }

  function command(name) {
    if (name !== "toggle") return;
    if (fromLive()) window.liveControl.toggle(); else if (video.paused) video.play(); else video.pause();
  }

  async function publish() {
    if (!floating || sending || Date.now() - sentAt < 200) return;
    // "open" is still false while the window is being opened: do not take that as closed
    sentAt = Date.now();
    if (floating.kind === "page") return paint(floating.line, current(), floating.zh ?? wantsZh());
    sending = true;
    try {
      const line = current();
      const fd = new FormData();
      Object.entries({ html: line?.html || "", zh: line?.zh || "", roma: line?.roma ? "1" : "", show: wantsZh() ? "1" : "",
        playing: playing() ? "1" : "", tokens: JSON.stringify(tokensOf(line?.html)), lang: UI_LANG }).forEach(([k, v]) => fd.append(k, v));
      const r = await (await fetch("/api/float/line", { method: "POST", body: fd })).json();
      r.commands.forEach(command);
      if (r.open) floating.seen = true;
      else if (floating?.seen) stop();
    } catch { /* try again at the next tick */ } finally {
      sending = false;
    }
  }
  // media events keep coming while the main window is minimized, where timers slow down
  document.addEventListener("timeupdate", publish, true);
  addEventListener("message", publish);
  setInterval(publish, 250);

  /** In a browser: its own always-on-top window where it has one (Chrome, Edge), else a normal small window. */
  async function openPage() {
    const win = window.documentPictureInPicture
      ? await documentPictureInPicture.requestWindow({ width: 760, height: 200 })
      : window.open("", "floatsub", "popup,width=760,height=200");
    if (!win) { toast("瀏覽器擋住了新視窗，請允許彈出視窗。"); return; }
    win.document.head.innerHTML = `<title>${esc(tr("懸浮字幕"))}</title><link rel="stylesheet" href="${location.origin}/static/style.css">`;
    win.document.body.className = "floatpage";
    win.document.body.innerHTML = "<div></div>";
    floating = { kind: "page", win, line: win.document.body.firstChild, zh: null, live: inLive() };
    win.document.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      floating.zh = !floating.line.classList.contains("show-zh");
      sentAt = 0;
      publish();
    });
    win.addEventListener("pagehide", () => { if (floating?.win === win) { floating = null; mark(); } });
    mark();
    publish();
  }

  // The browser pauses a muted video in a minimized window, at once and again every so often: carry on playing.
  // Such a pause comes without anybody here having called pause(), which is how it is told apart.
  for (const v of [video, $("#liveVideo")]) {
    let asked = 0;
    const pause = v.pause.bind(v);
    v.pause = () => { asked = Date.now(); pause(); };
    v.addEventListener("pause", () => {
      if (!floating || !v.muted || v.ended || Date.now() - asked < 500) return;
      setTimeout(() => { if (floating && document.hidden && v.paused && v.getAttribute("src") && Date.now() - asked > 900) v.play().catch(() => {}); }, 400);
    });
  }

  async function openNative() {
    floating = { kind: "native", live: inLive() };
    sentAt = 0;
    await publish();
    const r = await fetch("/api/float/open", { method: "POST" });
    if (!r.ok) { floating = null; toast("懸浮字幕視窗開不起來。"); }
    mark();
    sentAt = 0;
    publish();
  }
  async function close() {
    if (floating?.kind === "native") await fetch("/api/float/close", { method: "POST" });
    stop();
  }

  let busy = false;
  buttons.forEach((button) => (button.onclick = async () => {
    if (busy) return;
    busy = true;
    try {
      if (floating) return await close();
      const info = await (await fetch("/api/float")).json();
      await (info.native ? openNative() : openPage());
    } finally {
      busy = false;
    }
  }));

  // ------------------------------------------------------------ the live screen's own enlarge button
  const enlarge = () => (document.fullscreenElement ? document.exitFullscreen() : $("#live").requestFullscreen());
  $("#liveFull").onclick = enlarge;
  document.addEventListener("keydown", (e) => {
    if (inLive() && isKey(e, "full") && !e.target.matches("input, select, textarea") && !document.querySelector("dialog[open]")) { e.preventDefault(); enlarge(); }
  });
})();
