// Live mode: a separate screen, switched from the top bar. Left the stream itself, right the running subtitles.
(() => {
  const $ = (s) => document.querySelector(s);
  const list = $("#liveList"), frame = $("#liveFrame"), own = $("#liveVideo"), startBtn = $("#liveStart");
  const cover = $("#liveCap"), shotImg = $("#liveShotImg"), capBox = $("#liveCapRect");
  let timer = null, running = false, status = { state: "idle", lines: [], relay: {} };
  let view = localStorage.liveView === "sync" ? "sync" : "now";
  let videoId = "", token = "", retried = 0;
  let quality = +localStorage.liveQual || 0;   // 0 = automatic
  let allZh = localStorage.liveAllZh === "1";  // off unless switched on
  const opened = new Set();                    // lines whose translation was opened by right-click
  let engine = localStorage.liveEngine || "", hasKey = false, warned = "", autoLocal = true, localZh = false;
  let yt = {}, told = 0;                       // what the YouTube player reports; when we last told it something

  function setMode(mode) {
    const live = mode === "live";
    document.body.classList.toggle("live-mode", live);
    $("#app").hidden = live;
    $("#live").hidden = !live;
    document.querySelectorAll("#modeBar [data-mode]").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
    localStorage.mode = mode;
    if (live) { video.pause(); poll(); } else endShot();  // a stream being followed carries on while the video screen is used
  }

  // ------------------------------------------------------------ the YouTube player (picture at the live edge)
  const player = (func, ...args) => frame.contentWindow?.postMessage(JSON.stringify({ event: "command", func, args }), "*");
  const listen = () => frame.contentWindow?.postMessage(JSON.stringify({ event: "listening", id: "live", channel: "widget" }), "*");

  function embed(id) {
    if (id === videoId) return;
    videoId = id;
    yt = {};
    frame.hidden = !id;
    frame.src = id ? `https://www.youtube.com/embed/${encodeURIComponent(id)}?autoplay=1&enablejsapi=1&fs=0&controls=0&origin=${encodeURIComponent(location.origin)}` : "about:blank";
  }
  // YouTube's own captions would lie over ours. It loads them only once playback starts (or after a seek), so ask again then.
  const noCaptions = () => [0, 800, 2500].forEach((ms) => setTimeout(() => player("unloadModule", "captions"), ms));
  frame.addEventListener("load", () => { if (videoId) [300, 1500, 4000].forEach((ms) => setTimeout(() => { listen(); sound(); noCaptions(); }, ms)); });
  addEventListener("message", (e) => {
    if (e.source !== frame.contentWindow || !videoId) return;
    let d;
    try { d = JSON.parse(e.data); } catch { return; }
    if (d.event === "onReady") sound();
    if (!d.info || typeof d.info !== "object") return;
    const changed = ("volume" in d.info && d.info.volume !== yt.volume) || ("muted" in d.info && d.info.muted !== yt.muted);
    const known = yt.volume !== undefined;
    Object.assign(yt, d.info);
    if (d.info.playerState === 1) noCaptions();
    if (changed && known && Date.now() - told > 1500) {  // changed with the player's own control: remember it
      video.volume = Math.min(1, Math.max(0, yt.volume / 100));
      video.muted = !!yt.muted;
    }
  });

  // ------------------------------------------------------------ the app's own player (picture held back to match the subtitles)
  function startOwn() {
    token = String(Date.now());
    own.hidden = false;
    own.src = `/api/live/video?sync=${view === "sync" ? 1 : 0}&height=${quality}&token=${token}`;
    sound();
    own.play().catch(() => {});
  }
  function stopOwn() {
    if (!token) return;
    token = "";
    own.hidden = true;
    own.removeAttribute("src");
    own.load();
    fetch("/api/live/video/stop", { method: "POST" });
  }
  own.addEventListener("error", () => { if (token && running && retried++ < 3) setTimeout(() => token && startOwn(), 1500); });
  own.addEventListener("ended", () => { if (token && running && retried++ < 3) startOwn(); });
  own.addEventListener("playing", () => { retried = 0; });

  // ------------------------------------------------------------ the picture in a small window of its own
  // Only a <video> of ours can go there. While YouTube's player is showing a stream, ours takes over for as long.
  let pip = false;
  const pipButtons = document.querySelectorAll(".btnPip");
  const intoPip = (v) => v.requestPictureInPicture().then(() => true, () => false);
  function markPip() {
    pipButtons.forEach((b) => {
      if (desktop) b.hidden = false;
      b.classList.toggle("on", !!(document.pictureInPictureElement || window.pipWindow.source()));
    });
    // the picture that is in the small window is not shown here as well (it still plays: sound and subtitles come from it)
    const inPip = document.pictureInPictureElement;
    const away = window.pipWindow.source() || (inPip === mirror ? own : inPip);
    [own, video].forEach((v) => v.classList.toggle("away", v === away));
  }
  // A stream shown there as it is would get a timeline and skip buttons, as a file does. A live copy of our player's
  // picture has neither; the sound and the timing of the subtitles stay with our player.
  const mirror = document.createElement("video");
  mirror.id = "pipMirror";
  mirror.muted = mirror.playsInline = true;
  // The copy has no sound of its own: its speaker button is a switch for the stream's, and shows how that stands.
  const likeMuted = () => { mirror.dataset.muted = String(video.muted); mirror.muted = video.muted; };
  mirror.addEventListener("volumechange", () => {
    if (String(mirror.muted) === mirror.dataset.muted) return;  // set by us
    mirror.dataset.muted = String(mirror.muted);
    video.muted = mirror.muted;
  });
  video.addEventListener("volumechange", () => { if (mirrored()) likeMuted(); });
  document.body.append(mirror);
  const mirrored = () => document.pictureInPictureElement === mirror;
  function reflect() {
    const picture = own.captureStream().getVideoTracks();
    if (!picture.length) return false;
    mirror.srcObject = new MediaStream(picture);
    likeMuted();
    mirror.play().catch(() => { mirror.dataset.muted = "true"; mirror.muted = true; mirror.play().catch(() => {}); });
    return true;
  }
  async function mirrorIntoPip() {
    if (!reflect()) return false;
    if (!mirror.readyState) await new Promise((ok) => mirror.addEventListener("loadedmetadata", ok, { once: true }));
    return intoPip(mirror);
  }
  own.addEventListener("playing", () => { if (mirrored()) reflect(); });  // our player may have started afresh
  // its play / pause button works on the stream (a pause of our own doing, as the copy is renewed, is not a wish)
  mirror.addEventListener("pause", () => setTimeout(() => { if (mirrored() && mirror.paused && !own.paused) togglePlay(); }, 200));
  mirror.addEventListener("play", () => { if (mirrored() && token && own.paused && own.readyState > 2) togglePlay(); });
  // In the desktop program it is a window of our own instead (pipwin.js).
  let desktop = false;
  fetch("/api/float").then((r) => r.json()).then((j) => { desktop = !!j.native; if (desktop) markPip(); }).catch(() => {});
  const windowed = (source, live) => window.pipWindow.open(source, {
    live,
    paused: () => source.paused,
    muted: () => video.muted,
    toggle: () => (live ? togglePlay() : source.paused ? source.play() : source.pause()),
    mute: () => (video.muted = !video.muted),
    skip: (s) => { if (!live) video.currentTime += s; },
    closed: () => { markPip(); if (live && pip) { pip = false; if (running) showPicture(); } },
  }).then((ok) => { markPip(); if (!ok) toast("子母畫面開不起來。"); return ok; });
  const intoLivePip = () => (desktop ? windowed(own, true) : mirrorIntoPip());
  async function livePip() {
    if (token && own.videoWidth) { if (!(await intoLivePip()) && !desktop) toast("子母畫面開不起來。"); return; }
    if (status.archive) return toast("直播存檔用的是 YouTube 播放器，不能開子母畫面。");
    if (!(running && status.state === "live" && status.picture)) return toast("現在沒有可以縮小的畫面。");
    pip = true;
    toast("準備畫面中…");
    own.addEventListener("loadedmetadata", async () => {
      if (!pip || document.pictureInPictureElement) return;
      if (!(await intoLivePip()) && !desktop) toast("畫面準備好了，再按一次子母畫面。");
    }, { once: true });
    showPicture();
  }
  pipButtons.forEach((b) => {
    b.hidden = !document.pictureInPictureEnabled;
    b.onclick = async () => {
      if (window.pipWindow.source()) return window.pipWindow.close();
      if (document.pictureInPictureElement) return document.exitPictureInPicture();
      if (b.closest("#liveControls")) return livePip();
      if (!video.videoWidth) return toast("現在沒有可以縮小的畫面。");
      if (desktop) return windowed(video, false);
      if (!(await intoPip(video))) toast("子母畫面開不起來。");
    };
  });
  for (const v of [video, mirror]) {
    v.addEventListener("enterpictureinpicture", markPip);
    v.addEventListener("leavepictureinpicture", () => {
      markPip();
      if (v !== mirror) return;
      mirror.srcObject = null;
      if (pip) { pip = false; if (running) showPicture(); }
    });
  }

  // ------------------------------------------------------------ how the width is shared: picture | subtitles
  const stage = $("#live"), split = $("#liveSplit");
  const share = (percent) => stage.style.setProperty("--split", percent + "%");
  if (+localStorage.liveSplit) share(+localStorage.liveSplit);
  split.addEventListener("pointerdown", (e) => { split.setPointerCapture(e.pointerId); stage.classList.add("splitting"); });
  split.addEventListener("pointermove", (e) => {
    if (!stage.classList.contains("splitting")) return;
    const r = stage.getBoundingClientRect();
    const at = Math.max(300, Math.min(r.width - 340, e.clientX - r.left));
    localStorage.liveSplit = (at / r.width * 100).toFixed(2);
    share(localStorage.liveSplit);
  });
  split.addEventListener("lostpointercapture", () => stage.classList.remove("splitting"));
  split.addEventListener("dblclick", () => { localStorage.removeItem("liveSplit"); stage.style.removeProperty("--split"); });

  // ------------------------------------------------------------ play / pause, from the bar underneath
  let pausedAt = 0;
  const playing = () => (token ? !own.paused : !!videoId && yt.playerState !== 2);
  function showPlay() {
    if (yt.playerState === 0) yt.playerState = 2;  // reached the end: the button offers to play again
    const path = playing() ? "M6 5h4v14H6zM14 5h4v14h-4z" : "M8 5v14l11-7z";
    if ($("#livePlayPath").getAttribute("d") !== path) $("#livePlayPath").setAttribute("d", path);
    $("#live").classList.toggle("on-air", running && playing());
    $("#livePlay").disabled = !(token || videoId);
    showBar();
  }
  function togglePlay() {
    if (token) {
      if (!own.paused) { own.pause(); pausedAt = Date.now(); }
      else if (running && Date.now() - pausedAt > 5000) { stopOwn(); startOwn(); }  // after a real pause: back to the live edge
      else own.play().catch(() => {});
    } else if (videoId) {
      const start = yt.playerState === 2;
      player(start ? "playVideo" : "pauseVideo");
      yt.playerState = start ? 1 : 2;
    }
    showPlay();
  }
  // ------------------------------------------------------------ the bar underneath: there while the mouse is at it
  const bar = $("#liveControls");
  let atBar = false, held = false, leaving = 0;
  function showBar() {
    const stopped = token ? own.paused && own.currentTime > 0 : !!videoId && (yt.playerState === 2 || yt.playerState === 0);
    const choosing = document.activeElement === $("#liveQual");
    $("#live").style.setProperty("--barh", $("#liveControls").offsetHeight + "px");  // the list makes room for the bar
    $("#live").classList.toggle("bar-on", atBar || held || stopped || choosing);
    $("#live").classList.toggle("bar-near", atBar);
  }
  for (const el of [bar, $("#barHot")]) {
    el.addEventListener("pointerenter", () => { clearTimeout(leaving); leaving = 0; atBar = true; showBar(); });
    el.addEventListener("pointerleave", () => { clearTimeout(leaving); leaving = setTimeout(() => { leaving = 0; atBar = false; showBar(); }, 700); });
  }
  bar.addEventListener("pointerdown", () => (held = true));  // dragging the volume or the timeline may leave the bar
  ["pointerup", "pointercancel"].forEach((n) => addEventListener(n, () => { if (held) { held = false; showBar(); } }));
  $("#liveQual").addEventListener("change", () => $("#liveQual").blur());
  // a button clicked with the mouse keeps the focus; a shortcut key pressed later would then hold the bar open
  bar.addEventListener("click", (e) => { if (e.detail) e.target.closest("button")?.blur(); });
  // over the subtitles: no strip there, which would keep clicks from the lines under it
  const right = $("#liveRight");
  right.addEventListener("pointermove", (e) => {
    const near = e.clientY > right.getBoundingClientRect().bottom - 96;
    if (near) { clearTimeout(leaving); leaving = 0; atBar = true; showBar(); }
    else if (atBar && !leaving) leaving = setTimeout(() => { leaving = 0; atBar = false; showBar(); }, 700);
  });
  right.addEventListener("pointerleave", () => { if (atBar) { clearTimeout(leaving); leaving = setTimeout(() => { leaving = 0; atBar = false; showBar(); }, 700); } });
  $("#barHot").onclick = () => togglePlay();
  $("#barHot").ondblclick = () => $("#liveFull").click();
  $("#liveLeft").addEventListener("click", (e) => { if (e.target.id === "liveLeft" && videoId) togglePlay(); });

  $("#livePlay").onclick = togglePlay;
  own.onclick = togglePlay;
  own.ondblclick = () => $("#liveFull").click();
  ["play", "pause", "emptied"].forEach((name) => own.addEventListener(name, showPlay));
  setInterval(showPlay, 500);
  window.liveControl = { running: () => running, toggle: togglePlay };  // for the floating subtitles

  // The synchronized picture starts a guess behind. Once it is known how long the sentences take, start it again
  // if that is clearly more (subtitles come late) or less (waiting for nothing) than it is held back now.
  let fitted = 0;
  function fitDelay() {
    const r = status.relay, is = behind();
    if (!token || view !== "sync" || status.archive || !status.need || r.token !== token || !is || own.currentTime < 8) return;
    const off = status.need > is + 1.5 || is - status.need >= r.step + 4;  // readier to wait longer than to cut it fine
    if (!off || own.paused || Date.now() - fitted < 120000) return;
    fitted = Date.now();
    stopOwn();
    startOwn();
  }

  /** Which picture to show: YouTube's player for "now" in automatic quality; otherwise (synchronized, a chosen
      quality, or a site without such a player) ours. */
  function showPicture() {
    const ours = !status.archive && running && status.state === "live" && status.picture && (pip || (view === "sync" ? status.timed : !status.video || quality));
    if (ours) {
      embed("");
      if (!token) startOwn(); else fitDelay();
    } else {
      stopOwn();
      if (running) embed(status.video || "");
    }
    $("#liveEmpty").hidden = !!(videoId || token);
    emptyPicture(running);
    $("#liveClose").hidden = !(running || videoId || token || status.title || status.lines.length);
    $("#liveCapture").hidden = !(status.state === "live" && status.picture) || !cover.hidden;
    document.querySelectorAll("#liveView button").forEach((b) => {
      b.classList.toggle("on", b.dataset.v === view);
      b.disabled = b.dataset.v === "sync" && status.state === "live" && !(status.picture && status.timed);
    });
  }
  function showQualities() {
    const heights = [...new Set([...(status.heights || []), ...(quality ? [quality] : [])])].sort((a, b) => b - a);
    const sel = $("#liveQual"), key = heights.join();
    if (sel.dataset.key !== key) {
      sel.dataset.key = key;
      sel.innerHTML = `<option value="0">畫質：自動</option>` + heights.map((h) => `<option value="${h}">${h}p</option>`).join("");
    }
    sel.value = String(quality);
  }
  $("#liveQual").onchange = () => {
    quality = +$("#liveQual").value;
    localStorage.liveQual = quality;
    stopOwn();
    videoId = null;
    showPicture();
  };
  document.querySelectorAll("#liveView button").forEach((b) => (b.onclick = () => {
    if (view === b.dataset.v) return;
    view = localStorage.liveView = b.dataset.v;
    stopOwn();
    videoId = null;
    showPicture();
    draw();
  }));

  // ------------------------------------------------------------ archives: a timeline, and the subtitles follow it
  const seekBar = $("#liveSeek");
  const archive = () => running && !!status.archive;
  const place = () => Math.max(0, yt.currentTime || 0);
  const clock = (t) => {
    const s = Math.floor(t), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    return (h ? `${h}:${String(m).padStart(2, "0")}` : m) + ":" + String(s % 60).padStart(2, "0");
  };
  function seekTo(t) {
    t = Math.max(0, Math.min(status.duration - 1, t));
    player("seekTo", t, true);
    yt.currentTime = t;
    scrolledAt = 0;
    showTime();
    draw();
  }
  const skipBy = (direction) => seekTo(place() + direction * (+localStorage.skipSec || 5));
  $("#liveBack").onclick = () => skipBy(-1);
  $("#liveFwd").onclick = () => skipBy(1);
  let seeking = false;
  function seekFrom(e) {
    const r = seekBar.getBoundingClientRect();
    seekTo(((e.clientX - r.left) / r.width) * status.duration);
  }
  seekBar.addEventListener("pointerdown", (e) => { if (!archive()) return; seeking = true; seekBar.setPointerCapture(e.pointerId); seekFrom(e); });
  seekBar.addEventListener("pointermove", (e) => { if (seeking) seekFrom(e); });
  ["pointerup", "pointercancel"].forEach((n) => seekBar.addEventListener(n, () => (seeking = false)));
  function showTime() {
    $("#live").classList.toggle("archive", archive());
    if (!archive()) return;
    const share = (t) => (100 * Math.min(1, t / status.duration)).toFixed(3) + "%";
    $("#liveFill").style.width = $("#liveKnob").style.left = share(place());
    const heard = (status.heard || []).map(([a, b]) => `<i style="left:${share(a)};width:${share(b - a)}"></i>`).join("");
    if ($("#liveHeard").innerHTML !== heard) $("#liveHeard").innerHTML = heard;
    $("#liveTime").textContent = `${clock(place())} / ${clock(status.duration)}`;
  }
  let scrolledAt = 0, current = null;
  ["wheel", "touchmove", "pointerdown"].forEach((n) => list.addEventListener(n, () => (scrolledAt = Date.now()), { passive: true }));
  list.addEventListener("click", (e) => {
    const el = e.target.closest(".line");
    if (!el || !archive()) return;
    const l = status.lines.find((x) => x.id === +el.dataset.id);
    if (l?.when) seekTo(l.when - 0.2);
    scrolledAt = 0;
  });
  setInterval(() => { showTime(); if (archive() && status.lines.length) draw(); }, 250);

  /** Broadcast time of the picture on screen (in an archive: the place in the video), or 0 if unknown. */
  function pictureTime() {
    if (archive()) return place();
    if (token) return status.relay.token === token && status.relay.base ? status.relay.base + own.currentTime : 0;
    return videoId ? yt.mediaReferenceTime || 0 : 0;
  }

  /** Seconds the picture on screen is behind the broadcast, or 0 if that cannot be told. */
  function behind() {
    if (!running || archive() || !playing() && !(token || videoId)) return 0;
    const at = pictureTime(), s = at > 1e9 ? Date.now() / 1000 - at : 0;  // only a real broadcast time says anything
    return s > 0 && s < 600 ? s : 0;  // YouTube's player now and then reports the start of the stream instead
  }
  function showLag() {
    const s = behind(), text = s ? `延遲 ${Math.round(s)} 秒` : "";
    for (const el of document.querySelectorAll(".liveLag")) {
      if (el.dataset.text !== text) el.textContent = el.dataset.text = text;
      el.hidden = !text;
    }
  }
  setInterval(showLag, 250);

  // ------------------------------------------------------------ volume: one setting shared with the video screen
  function sound() {
    $("#liveVol").value = video.muted ? 0 : video.volume;
    $("#liveMute").style.opacity = video.muted ? 0.4 : 0.9;
    if (own.volume !== video.volume) own.volume = video.volume;
    own.muted = video.muted;
    if (videoId) {
      told = Date.now();
      player("setVolume", Math.round(video.volume * 100));
      player(video.muted ? "mute" : "unMute");
    }
  }
  video.addEventListener("volumechange", sound);
  own.addEventListener("volumechange", () => {
    if (token && (own.volume !== video.volume || own.muted !== video.muted)) { video.volume = own.volume; video.muted = own.muted; }
  });
  $("#liveVol").oninput = () => { video.volume = +$("#liveVol").value; video.muted = video.volume === 0; };
  $("#liveMute").onclick = () => { video.muted = !video.muted; };
  document.addEventListener("keydown", (e) => {
    if (!document.body.classList.contains("live-mode") || e.target.matches("input, select, textarea") || document.querySelector("dialog[open]")) return;
    if (isKey(e, "mute")) video.muted = !video.muted;
    else if (isKey(e, "play")) { e.preventDefault(); togglePlay(); }
    else if (archive() && isKey(e, "back")) { e.preventDefault(); skipBy(-1); }
    else if (archive() && isKey(e, "forward")) { e.preventDefault(); skipBy(1); }
    else if (e.code === "Escape") endShot();
  });

  // ------------------------------------------------------------ engine (local or Gemini), changeable while following
  let switching = false;
  function showEngine() {
    const used = running ? status.engine : engine === "gemini" && hasKey ? "gemini" : "local";
    document.querySelectorAll("#liveEngine button").forEach((b) => {
      b.classList.toggle("on", b.dataset.v === used);
      b.disabled = switching;
    });
    $("#liveLocal").hidden = $("#liveAuto").hidden = used !== "gemini";
    for (const [id, on] of [["#liveLocal", localZh], ["#liveAuto", autoLocal]]) {
      $(id).classList.toggle("on", on);
      $(id).setAttribute("aria-checked", on);
    }
  }
  async function readEngine() {
    try {
      const s = await (await fetch("/api/settings")).json();
      hasKey = s.has_key;
      autoLocal = s.auto_local;
      localZh = s.local_translate;
      if (!engine) engine = s.has_key && s.engine !== "local" ? "gemini" : "local";
      showEngine();
    } catch { /* the server is not answering: poll() retries anyway */ }
  }
  document.querySelectorAll("#liveEngine button").forEach((b) => (b.onclick = async () => {
    await readEngine();  // a key may have been added a moment ago
    if (b.dataset.v === "gemini" && !hasKey) { toast("要用 Gemini，請先在設定貼上 API key。"); $("#btnSet").click(); return; }
    if (switching) return;
    const changed = b.dataset.v !== status.engine;
    if (running && (changed || (b.dataset.v === "gemini" && status.warning))) {  // pressed again: ask Gemini again
      switching = true;
      showEngine();
      try {
        const fd = new FormData();
        fd.append("engine", b.dataset.v);
        const r = await fetch("/api/live/engine", { method: "POST", body: fd });
        if (!r.ok) throw new Error((await r.json()).detail);
        status.engine = b.dataset.v;
        if (changed && token && view === "sync" && !status.archive) { stopOwn(); startOwn(); }  // Gemini needs the picture held back longer
      } catch (e) {
        toast(e.message);
        return;
      } finally {
        switching = false;
        showEngine();
      }
    }
    engine = localStorage.liveEngine = b.dataset.v;
    showEngine();
  }));

  // the languages can be changed while following, too
  ["#liveLang", "#liveTarget"].forEach((id) => ($(id).onchange = async () => {
    localStorage.liveTarget = $("#liveTarget").value;
    if (!running) return;
    const fd = new FormData();
    fd.append("lang", $("#liveLang").value);
    fd.append("target", $("#liveTarget").value);
    const r = await fetch("/api/live/language", { method: "POST", body: fd });
    if (!r.ok) return toast((await r.json()).detail);
    toast(archive() ? "換語言了，從目前位置重新辨識。" : "換語言了，從下一句開始。");
    poll();
  }));

  async function flip(name, on) {
    const fd = new FormData();
    fd.append(name, on ? "0" : "1");
    await fetch("/api/settings", { method: "POST", body: fd });
    await readEngine();
  }
  $("#liveLocal").onclick = () => flip("local_translate", localZh);
  $("#liveAuto").onclick = () => flip("auto_local", autoLocal);

  // ------------------------------------------------------------ subtitles
  function setAllZh(on) {
    allZh = on;
    localStorage.liveAllZh = on ? "1" : "0";
    list.classList.toggle("all-zh", on);
    $("#liveAllZh").classList.toggle("on", on);
  }
  $("#liveAllZh").onclick = () => {
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
    setAllZh(!allZh);
    if (atEnd) list.scrollTop = list.scrollHeight;
  };
  list.addEventListener("contextmenu", (e) => {
    const el = e.target.closest(".line");
    if (!el) return;
    e.preventDefault();
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
    if (el.classList.toggle("show-zh")) opened.add(+el.dataset.id); else opened.delete(+el.dataset.id);
    if (atEnd) list.scrollTop = list.scrollHeight;
  });

  function lineHTML(l) {
    const zh = l.zh ? `<div class="zh">${esc(l.zh)}</div>`
      : `<div class="zh pending">${l.pending && l.waiting ? "（等 Gemini 恢復…）" : l.pending ? "（翻譯中…）" : l.skipped ? "（來不及翻譯，已跳過）" : l.quota ? "（Gemini 用量用完，沒有翻譯）" : "（這句沒翻出來）"}</div>`;
    return `${l.shot ? '<span class="tag">畫面</span>' : ""}<div class="orig">${origHTML(l)}</div>${zh}`;
  }

  /** In place of subtitles that are not there yet: a turning ring, and what is being waited for. */
  function waiting(title, step) {
    const key = `${title}|${step}`;
    if (list.firstElementChild?.dataset.wait !== key) {
      list.innerHTML = `<div class="hint wait"><i class="spin"></i><b>${esc(title)}</b><span>${esc(step)}</span></div>`;
      list.firstElementChild.dataset.wait = key;
    }
  }
  function emptyPicture(busy) {
    const box = $("#liveEmpty"), text = busy ? "載入中…" : "貼上直播或直播存檔網址，按「開始」";
    if (box.dataset.text !== text) box.textContent = box.dataset.text = text;
    box.classList.toggle("wait", busy);
  }

  let shownLine = null;
  window.liveLine = () => shownLine;  // for the floating subtitles

  window.liveAdded = async (id) => {  // something was read off the chat panel: show it with its translation
    opened.add(id);
    await poll();
    list.querySelector(`[data-id="${id}"]`)?.scrollIntoView({ block: "nearest" });
  };

  // a list that is being followed stays at its newest line while the bar pushes its lower edge up and down
  let following = true;
  list.addEventListener("scroll", () => (following = list.scrollHeight - list.scrollTop - list.clientHeight < 80));
  new ResizeObserver(() => { if (following) list.scrollTop = list.scrollHeight; }).observe(list);

  window.redrawLive = () => {  // the reading switch was changed
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
    draw();
    if (atEnd) list.scrollTop = list.scrollHeight;
  };

  // the reading switch stays in its place; it goes only when the stream is known not to be Japanese
  function showRuby() {
    const spoken = status.lines.filter((l) => l.lang);
    $("#liveRuby").hidden = !hasReadings(status.lines)
      && ($("#liveLang").value === "en" || (spoken.length > 0 && spoken.every((l) => l.lang === "en")));
  }
  $("#liveLang").addEventListener("change", showRuby);

  function draw() {
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
    showRuby();
    let visible = status.lines;
    if (running && view === "sync" && token) {  // show each line when the held-back picture gets to it
      const at = pictureTime();
      visible = visible.filter((l) => !l.when || (at && at >= l.when - 0.3));
    }
    const timeline = archive();
    shownLine = [...visible].reverse().find((l) => !l.shot && (!timeline || l.when <= place() + 0.2)) || null;
    if (!visible.length) {
      if (!running) list.querySelector(".hint")?.remove();
      else if (status.state === "starting") waiting("載入中…", status.message);
      else waiting("字幕準備中…", timeline ? "辨識中，字幕會陸續出現…" : "聽到說話就會出現字幕…");
      return;
    }
    const have = new Map([...list.querySelectorAll(".line")].map((el) => [+el.dataset.id, el]));
    list.querySelector(".hint")?.remove();
    let added = false;
    for (const l of visible) {
      let el = have.get(l.id);
      const key = `${l.text}|${l.zh}|${l.pending}|${l.waiting}|${state.ruby}|${(l.words || []).map((w) => w.r).join()}`;
      const fresh = !el;
      if (fresh) {
        el = document.createElement("div");
        el.dataset.id = l.id;
        list.appendChild(el);
        added = true;
      }
      have.delete(l.id);
      if (el.dataset.key !== key) {
        el.dataset.key = key;
        el.className = "line" + (state.ruby === "roma" ? " roma-mode" : "") + (opened.has(l.id) ? " show-zh" : "") + (fresh ? " fresh" : "");
        el.innerHTML = lineHTML(l);
      }
    }
    have.forEach((el) => el.remove());
    if (!timeline) {
      list.querySelectorAll(".line").forEach((el, i, all) => el.classList.toggle("active", i === all.length - 1));
      if (atEnd && (added || allZh)) list.scrollTop = list.scrollHeight;
      return;
    }
    // an archive: lines stand in the order of the video (jumping around makes them out of order), the current one lit
    let next = list.querySelector(".line");
    for (const l of visible) {
      const el = list.querySelector(`.line[data-id="${l.id}"]`);
      if (el === next) next = next.nextElementSibling; else list.insertBefore(el, next);
      el.classList.toggle("active", l.id === shownLine?.id);
    }
    const lit = list.querySelector(".line.active");
    if (lit && (lit !== current || added) && Date.now() - scrolledAt > 4000) {
      current = lit;
      list.scrollTo({ top: lit.offsetTop - list.offsetTop - list.clientHeight / 2 + lit.offsetHeight / 2, behavior: "smooth" });
    }
  }
  setInterval(() => { if (token && view === "sync" && status.lines.length) draw(); }, 200);

  // ------------------------------------------------------------ text from the picture
  let shot = null;  // {frame, start, busy}
  function endShot() {
    shot = null;
    cover.hidden = true;
    shotImg.removeAttribute("src");
    $("#liveCapture").hidden = !(status.state === "live" && status.picture);
  }
  $("#liveCapture").onclick = async () => {
    const mine = (shot = { busy: true });
    const at = pictureTime();  // of what is on screen at this moment
    if (archive()) player("pauseVideo");
    cover.hidden = false;
    capBox.hidden = true;
    $("#liveCapture").hidden = true;
    $("#liveCapHint").textContent = "取得畫面中…";
    try {
      const fd = new FormData();
      fd.append("t", at);
      fd.append("height", quality);
      const r = await fetch("/api/live/frame", { method: "POST", body: fd });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || "擷取失敗");
      if (shot !== mine) return;
      shotImg.src = `/api/live/frame/${j.id}`;
      await shotImg.decode();
      Object.assign(mine, { frame: j.id, busy: false });
      $("#liveCapHint").textContent = "拖曳框出文字（Esc 取消）";
    } catch (err) {
      if (shot === mine) $("#liveCapHint").textContent = "❌ " + tr(err.message);
    }
  };
  $("#liveCapCancel").onclick = endShot;

  function area() {  // where the picture really is inside the cover (object-fit: contain)
    const c = cover.getBoundingClientRect();
    const scale = Math.min(c.width / shotImg.naturalWidth, c.height / shotImg.naturalHeight);
    const width = shotImg.naturalWidth * scale, height = shotImg.naturalHeight * scale;
    return { c, left: (c.width - width) / 2, top: (c.height - height) / 2, width, height };
  }
  function drag(a, e) {
    const f = area();
    const cx = (v) => Math.max(f.left, Math.min(f.left + f.width, v)), cy = (v) => Math.max(f.top, Math.min(f.top + f.height, v));
    const b = [e.clientX - f.c.left, e.clientY - f.c.top];
    const x = cx(Math.min(a[0], b[0])), y = cy(Math.min(a[1], b[1]));
    const r = { f, x, y, w: cx(Math.max(a[0], b[0])) - x, h: cy(Math.max(a[1], b[1])) - y };
    capBox.hidden = false;
    Object.assign(capBox.style, { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px" });
    return r;
  }
  cover.addEventListener("pointerdown", (e) => {
    if (!shot?.frame || shot.busy || e.target.closest("#liveCapPanel")) return;
    const c = cover.getBoundingClientRect();
    shot.start = [e.clientX - c.left, e.clientY - c.top];
    cover.setPointerCapture(e.pointerId);
  });
  cover.addEventListener("pointermove", (e) => { if (shot?.start) drag(shot.start, e); });
  cover.addEventListener("pointerup", async (e) => {
    const mine = shot;
    if (!mine?.start) return;
    const r = drag(mine.start, e);
    mine.start = null;
    if (r.w < 12 || r.h < 12) { capBox.hidden = true; return; }
    mine.busy = true;
    $("#liveCapHint").textContent = "辨識中…（本機第一次要載入模型，約需 10～30 秒）";
    try {
      const fd = new FormData();
      Object.entries({ frame: mine.frame, x: (r.x - r.f.left) / r.f.width, y: (r.y - r.f.top) / r.f.height,
        w: r.w / r.f.width, h: r.h / r.f.height }).forEach(([k, v]) => fd.append(k, v));
      const res = await fetch("/api/live/shot", { method: "POST", body: fd });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof j.detail === "string" ? j.detail : "擷取失敗");
      opened.add(j.id);  // a capture is asked for to be understood: show its translation
      if (shot === mine) endShot();
      await poll();
      list.querySelector(`[data-id="${j.id}"]`)?.scrollIntoView({ block: "nearest" });
    } catch (err) {
      if (shot === mine) { mine.busy = false; capBox.hidden = true; $("#liveCapHint").textContent = "❌ " + tr(err.message); }
    }
  });

  // ------------------------------------------------------------ session
  function showStart() {  // a word to start, a stop sign while running
    if (startBtn.dataset.running === String(running)) return;
    startBtn.dataset.running = running;
    if (running) startBtn.innerHTML = '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
    else startBtn.textContent = "開始";
    startBtn.title = running ? "停止" : "";
    startBtn.classList.toggle("accent", !running);
  }
  let asked = 0;
  async function poll() {
    clearTimeout(timer);
    const mine = ++asked;
    let s;
    const had = status.stamp ? status.lines : null;  // the lines we hold need not be sent again
    const query = new URLSearchParams({ ...(archive() ? { at: place() } : {}), ...(had ? { seen: status.stamp } : {}) });
    try { s = await (await fetch(`/api/live?${query}`)).json(); } catch { if (mine === asked) timer = setTimeout(poll, 3000); return; }
    if (mine !== asked) return;  // asked again meanwhile: an older answer must not win, nor start a second round of asking
    if (!s.lines) s.lines = had || [];
    status = s;
    running = s.state === "starting" || s.state === "live";
    showStart();
    $("#liveDot").hidden = !running;
    $("#liveState").textContent = (running && (s.warning || s.notice)) || s.message;  // why lines may lack a translation
    $("#liveState").classList.toggle("err", s.state === "error");
    $("#liveTitle").textContent = s.title;
    if (!running) { pip = false; if (document.pictureInPictureElement?.id === "pipMirror") document.exitPictureInPicture(); if (window.pipWindow.source() === own) window.pipWindow.close(); stopOwn(); if (!cover.hidden) endShot(); }
    if (s.warning && s.warning !== warned) toast(s.warning);
    warned = s.warning || "";
    showEngine();
    window.liveChat?.(running && !s.archive ? s.video || (s.twitch ? "twitch:" + s.twitch : "") : "");  // running streams have a chat box
    showQualities();
    showTime();
    if (!$("#live").hidden || token || videoId) showPicture();
    draw();
    if (running) timer = setTimeout(poll, 700);
  }

  $("#liveForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    startBtn.disabled = true;
    try {
      if (running) {
        stopOwn();
        await fetch("/api/live/stop", { method: "POST" });
        embed("");  // the picture goes with the subtitles' source: nothing half-running is left behind
      } else {
        const url = $("#liveUrl").value.trim();
        if (!/^https?:\/\//.test(url)) { $("#liveUrl").focus(); return; }
        const fd = new FormData();
        fd.append("url", url);
        fd.append("lang", $("#liveLang").value);
        fd.append("target", $("#liveTarget").value);
        fd.append("engine", engine);
        localStorage.liveTarget = $("#liveTarget").value;
        list.innerHTML = "";
        opened.clear();
        status = { state: "idle", lines: [], relay: {} };
        videoId = null;
        retried = 0;
        waiting("載入中…", "連接直播中…");  // at once: the first subtitles are some seconds away
        emptyPicture(true);
        const r = await fetch("/api/live/start", { method: "POST", body: fd });
        if (!r.ok) {
          list.innerHTML = "";
          emptyPicture(false);
          alert(tr((await r.json().catch(() => ({}))).detail || "建立失敗"));
          return;
        }
      }
      await new Promise((ok) => setTimeout(ok, 300));
      await poll();
    } finally {
      startBtn.disabled = false;
    }
  });

  // done with this stream: stop it and clear the screen (its record is kept)
  $("#liveClose").onclick = async () => {
    stopOwn();
    endShot();
    await fetch("/api/live/close", { method: "POST" });
    embed("");
    opened.clear();
    list.innerHTML = "";
    $("#liveUrl").value = "";
    status = { state: "idle", lines: [], relay: {} };
    $("#liveEmpty").hidden = false;
    emptyPicture(false);
    $("#liveClose").hidden = true;
    await poll();
  };

  setAllZh(allZh);
  sound();
  readEngine();
  $("#dlgSet")?.addEventListener("close", readEngine);
  $("#liveGear").onclick = () => $("#btnSet").click();
  $("#liveHelp").onclick = () => openHelp("直播");
  $("#liveTarget").value = localStorage.liveTarget || UI_LANG;
  document.querySelectorAll("#modeBar [data-mode]").forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
  setMode(localStorage.mode === "live" ? "live" : "video");
  if (localStorage.mode !== "live") poll();  // a session may still be running: light the dot
})();
