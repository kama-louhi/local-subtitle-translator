// Inside the desktop program's small picture window (see pipwin.js, which sends the picture here). No sound and no
// timing of its own: those stay with the main window, and the buttons only ask it.
(() => {
  const $ = (s) => document.querySelector(s);
  const channel = new BroadcastChannel("pipwin"), video = $("#v");
  const say = (message) => channel.postMessage({ from: "window", ...message });
  const api = () => window.pywebview?.api;
  let peer = null, leaving = 0;

  channel.onmessage = async ({ data }) => {
    if (data.from !== "page") return;
    if (data.type === "offer") {
      peer?.close();
      peer = new RTCPeerConnection();
      peer.ontrack = (e) => { video.srcObject = e.streams[0] || new MediaStream([e.track]); video.play().catch(() => {}); };
      await peer.setRemoteDescription(data.description);
      await peer.setLocalDescription();
      await gathered(peer);
      say({ type: "answer", description: peer.localDescription.toJSON() });
    } else if (data.type === "state") {
      $("#playPath").setAttribute("d", data.paused ? "M8 5v14l11-7z" : "M6 5h4v14H6zM14 5h4v14h-4z");
      $("#mute").classList.toggle("off", data.muted);
      $("#live").hidden = !data.live;
      $("#back").hidden = $("#fwd").hidden = data.live;
      subtitles = data.subtitles;
      paused = data.paused;
      drawSub();
    }
  };
  const gathered = (p) => new Promise((ok) => {
    if (p.iceGatheringState === "complete") return ok();
    p.addEventListener("icegatheringstatechange", () => p.iceGatheringState === "complete" && ok());
    setTimeout(ok, 1500);
  });
  say({ type: "ready" });
  let sizing = 0;
  const tell = () => { clearTimeout(sizing); sizing = setTimeout(() => say({ type: "size", lines: Math.round(innerHeight * devicePixelRatio) }), 300); };
  addEventListener("resize", tell);
  tell();

  // the line over the picture: on or off by its button, the translation by a right click, the size by the wheel.
  // While the floating subtitles are open they show it, and a second copy here would only be in the way.
  let subtitles = null, showZh = null, drawn = "", since = 0, paused = false;  // showZh null: as the main window has it
  const LINGER = 12000;  // a line nobody has followed up is taken off the picture after this long
  let on = localStorage.pipSubs === "1", size = +localStorage.pipSubSize || 1;
  function drawSub() {
    if (!subtitles) return;
    const { line, zh, floating } = subtitles, translated = showZh ?? zh;
    $("#cc").hidden = floating;
    $("#cc").classList.toggle("on", on);
    const orig = line ? line.html : "";
    if (orig !== $("#sub").dataset.orig || paused) { $("#sub").dataset.orig = orig; since = Date.now(); }
    $("#sub").hidden = floating || !on || !line || Date.now() - since > LINGER;
    $("#sub").style.setProperty("--size", size);
    const key = JSON.stringify([line, translated]);
    if (!line || key === drawn) return;
    drawn = key;
    $("#sub .orig").innerHTML = line.html;  // drawn by our own main window, which escapes the words
    $("#sub").classList.toggle("long", $("#sub .orig").textContent.length > 48);
    $("#sub .zh").textContent = line.zh;
    $("#sub .zh").hidden = !translated || !line.zh;
  }
  $("#cc").onclick = () => { on = !on; since = Date.now(); localStorage.pipSubs = on ? "1" : ""; drawSub(); };
  addEventListener("contextmenu", (e) => {
    e.preventDefault();
    if (!subtitles || subtitles.floating) return;
    since = Date.now();  // asked about the line: bring it back
    if (!on) { on = true; localStorage.pipSubs = "1"; showZh = true; }  // asking for the translation with subtitles off
    else showZh = !(showZh ?? subtitles.zh);
    drawSub();
  });
  addEventListener("wheel", (e) => {
    size = Math.max(0.6, Math.min(2.2, size + (e.deltaY < 0 ? 0.1 : -0.1)));
    localStorage.pipSubSize = size;
    drawSub();
  });

  const near = (on) => document.body.classList.toggle("near", on);
  addEventListener("pointermove", () => { near(true); clearTimeout(leaving); leaving = setTimeout(() => near(false), 2500); });
  document.documentElement.addEventListener("pointerleave", () => near(false));
  for (const id of ["play", "mute", "back", "fwd"]) $("#" + id).onclick = () => say({ type: "do", what: id });
  const close = () => { say({ type: "do", what: "close" }); setTimeout(() => api()?.close(), 100); };
  $("#close").onclick = close;
  addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });

  // a window without a frame has no edge to pull: a corner of our own, keeping the picture's shape
  let from = null, asked = false, wanted = 0;
  const grip = $("#grip");
  grip.addEventListener("pointerdown", (e) => { from = { x: e.screenX, width: innerWidth, shape: innerWidth / innerHeight }; grip.setPointerCapture(e.pointerId); });
  grip.addEventListener("pointermove", (e) => {
    if (!from) return;
    wanted = Math.round(Math.max(260, Math.min(1600, from.width + e.screenX - from.x)));
    if (asked) return;
    asked = true;
    requestAnimationFrame(() => { asked = false; if (from) api()?.resize(wanted, Math.round(wanted / from.shape)); });
  });
  grip.addEventListener("lostpointercapture", () => (from = null));
})();
