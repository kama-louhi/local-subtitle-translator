// The picture in a small window of the desktop program's own: a browser's picture-in-picture would show the address on
// it, and treat a stream like a file. The window gets a copy of the picture over a connection inside this computer;
// the player, its sound and the timing of the subtitles stay here.
window.pipWindow = (() => {
  let shown = null;  // {source, controls, channel, peer, sender, timers}

  const post = (url, values) => {
    const body = new FormData();
    Object.entries(values || {}).forEach(([k, v]) => body.append(k, v));
    return fetch(url, { method: "POST", body });
  };
  const gathered = (p) => new Promise((ok) => {
    if (p.iceGatheringState === "complete") return ok();
    p.addEventListener("icegatheringstatechange", () => p.iceGatheringState === "complete" && ok());
    setTimeout(ok, 1500);
  });
  const picture = (source) => Object.assign(source.captureStream().getVideoTracks()[0] || {}, { contentHint: "motion" });

  async function offer(it) {
    it.peer?.close();
    it.peer = new RTCPeerConnection();
    const track = picture(it.source);
    it.sender = it.peer.addTrack(track, new MediaStream([track]));
    await it.peer.setLocalDescription();
    await gathered(it.peer);
    it.channel.postMessage({ from: "page", type: "offer", description: it.peer.localDescription.toJSON() });
  }
  /** Smooth and clear from the start (nothing leaves this computer), but no more lines than the window can show: the
      rest of the computer has other things to do. */
  async function sharpen(it) {
    const settings = it.sender.getParameters();
    settings.degradationPreference = "maintain-framerate";
    const smaller = Math.max(1, (it.source.videoHeight || 720) / Math.max(360, Math.min(it.lines || 720, 1080)));
    (settings.encodings || []).forEach((e) => Object.assign(e, { maxBitrate: 10_000_000, maxFramerate: 60, scaleResolutionDownBy: smaller }));
    await it.sender.setParameters(settings).catch(() => {});
  }
  function retrack() {  // the player has started afresh: a new track, over the same connection
    const track = shown?.sender && picture(shown.source);
    if (track?.kind) shown.sender.replaceTrack(track).catch(() => {});
  }

  function close() {
    const it = shown;
    if (!it) return;
    shown = null;
    it.timers.forEach(clearInterval);
    it.source.removeEventListener("playing", retrack);
    it.peer?.close();
    it.channel.close();
    post("/api/float/video/close");
    it.controls.closed();
  }

  /** controls: {live, paused(), muted(), toggle(), mute(), skip(seconds), closed()} */
  async function open(source, controls) {
    close();
    const it = (shown = { source, controls, channel: new BroadcastChannel("pipwin"), timers: [] });
    it.channel.onmessage = async ({ data }) => {
      if (shown !== it || data.from !== "window") return;
      if (data.type === "ready") await offer(it);
      else if (data.type === "answer") { await it.peer.setRemoteDescription(data.description); sharpen(it); }
      else if (data.type === "size") { it.lines = data.lines; if (it.sender) sharpen(it); }
      else if (data.what === "close") close();
      else if (data.what === "play") controls.toggle();
      else if (data.what === "mute") controls.mute();
      else controls.skip(data.what === "back" ? -5 : 5);
    };
    source.addEventListener("playing", retrack);
    const shape = source.videoWidth / source.videoHeight || 16 / 9;
    const r = await post("/api/float/video/open", { width: 480, height: Math.round(480 / shape) });
    if (!r.ok) { close(); return false; }
    it.timers.push(setInterval(() => it.channel.postMessage({ from: "page", type: "state", paused: controls.paused(), muted: controls.muted(), live: controls.live, subtitles: window.subtitlesFor(controls.live) }), 300));
    it.timers.push(setInterval(async () => {  // closed some other way (Alt+F4, say)
      const now = await (await fetch("/api/float/video")).json().catch(() => null);
      if (shown === it && now && !now.open) close();
    }, 1500));
    return true;
  }

  return { open, close, source: () => shown?.source || null };
})();
