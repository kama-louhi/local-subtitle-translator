// The chat of a running stream, slid in over the right of the picture. It is the site's own chat box (YouTube or Twitch); to translate
// some of it, the messages are boxed on the screen and read from there (desktop program only).
(() => {
  const $ = (s) => document.querySelector(s);
  const button = $("#liveChatBtn"), panel = $("#liveChat"), shade = $("#chatShade"), frame = $("#chatFrame");
  const pickBtn = $("#chatPickBtn"), pick = $("#chatPick"), rect = $("#chatRect"), result = $("#chatResult");
  const still = $("#chatStill"), body = $("#chatBody");
  let video = "", open = false, desktop = false, start = null, asked = 0, held = "";  // held: id of the still

  fetch("/api/float").then((r) => r.json()).then((j) => { desktop = !!j.native; pickBtn.hidden = !desktop; }).catch(() => {});

  function load() {
    const twitch = video.startsWith("twitch:") && video.slice(7);
    frame.src = twitch
      ? `https://www.twitch.tv/embed/${encodeURIComponent(twitch)}/chat?parent=${location.hostname}&darkpopout`
      : `https://www.youtube.com/live_chat?v=${encodeURIComponent(video)}&embed_domain=${location.hostname}&dark_theme=1`;
  }
  window.chatSignedIn = () => { if (open) load(); };  // the sign-in window was closed: the chat may know us now

  function show(on) {
    if (open === on) return;
    open = on;
    if (on) {
      load();
    } else {
      endPick();
      asked++;
      result.hidden = true;
      setTimeout(() => { if (!open) frame.removeAttribute("src"); }, 400);  // after it has slid away
    }
    panel.classList.toggle("open", on);
    shade.classList.toggle("open", on);
    button.classList.toggle("on", on);
    button.setAttribute("aria-pressed", on);
  }

  /** Told by the live screen which stream has a chat now ("" = none). */
  window.liveChat = (id) => {
    if (id !== video) { show(false); video = id; }
    button.hidden = !id;
  };
  button.onclick = () => show(!open);
  $("#chatClose").onclick = () => show(false);

  // ------------------------------------------------------------ boxing messages to translate them
  // The chat keeps moving, so it is held still first: a picture of it is laid over, and boxed at leisure.
  function endPick() {
    start = null;
    held = "";
    pick.hidden = rect.hidden = true;
    still.removeAttribute("src");
    panel.classList.remove("picking");
    pickBtn.classList.remove("on");
  }
  const say = (text) => { result.hidden = false; result.className = ""; result.textContent = text; };
  const share = (r) => ({ x: r.x / innerWidth, y: r.y / innerHeight, w: r.width / innerWidth, h: r.height / innerHeight });
  const form = (values) => { const fd = new FormData(); Object.entries(values).forEach(([k, v]) => fd.append(k, v)); return fd; };
  async function ask(url, values) {
    const res = await fetch(url, { method: "POST", body: form(values) });
    const j = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof j.detail === "string" ? j.detail : "擷取失敗");
    return j;
  }
  pickBtn.onclick = async () => {
    if (pickBtn.classList.contains("on")) { asked++; endPick(); result.hidden = true; return; }
    const mine = ++asked;
    pickBtn.classList.add("on");
    panel.classList.add("picking");  // solid: the picture behind would muddle the words
    result.hidden = true;            // it may lie over what is about to be photographed
    try {
      await new Promise((ok) => setTimeout(ok, 450));  // let the panel finish moving and be repainted
      if (mine !== asked) return;
      const { id } = await ask("/api/live/chat/frame", share(body.getBoundingClientRect()));
      if (mine !== asked) return;
      still.src = `/api/live/frame/${id}`;
      await still.decode();
      if (mine !== asked) return;
      held = id;
      pick.hidden = false;
      say(tr("彈幕已定格，拖曳框住要翻譯的部分（Esc 取消）"));
    } catch (err) {
      if (mine !== asked) return;
      endPick();
      say("❌ " + tr(err.message));
    }
  };
  addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !pickBtn.classList.contains("on")) return;
    e.preventDefault();
    asked++;
    endPick();
    result.hidden = true;
  });
  result.onclick = () => { if (!pickBtn.classList.contains("on")) result.hidden = true; };

  function draw(e) {
    const f = pick.getBoundingClientRect();
    const cx = (v) => Math.max(f.left, Math.min(f.right, v)), cy = (v) => Math.max(f.top, Math.min(f.bottom, v));
    const x = cx(Math.min(start[0], e.clientX)), y = cy(Math.min(start[1], e.clientY));
    const r = { x, y, w: cx(Math.max(start[0], e.clientX)) - x, h: cy(Math.max(start[1], e.clientY)) - y };
    rect.hidden = false;
    Object.assign(rect.style, { left: x - f.left + "px", top: y - f.top + "px", width: r.w + "px", height: r.h + "px" });
    return r;
  }
  pick.addEventListener("pointerdown", (e) => { start = [e.clientX, e.clientY]; pick.setPointerCapture(e.pointerId); });
  pick.addEventListener("pointermove", (e) => { if (start) draw(e); });
  pick.addEventListener("pointercancel", () => { start = null; rect.hidden = true; });
  pick.addEventListener("pointerup", async (e) => {
    if (!start) return;
    const r = draw(e);
    start = null;
    if (r.w < 12 || r.h < 12) { rect.hidden = true; return; }
    const mine = ++asked, f = pick.getBoundingClientRect(), id = held;
    endPick();  // the chat runs on while the words are being read
    say(tr("翻譯中…"));
    try {
      const line = await ask("/api/live/shot",
        { frame: id, x: (r.x - f.x) / f.width, y: (r.y - f.y) / f.height, w: r.w / f.width, h: r.h / f.height });
      if (mine !== asked) return;
      result.className = "done";
      const zh = document.createElement("b");
      zh.textContent = line.zh || tr("（沒有翻譯）");
      result.replaceChildren(zh, document.createTextNode(line.text));
      window.liveAdded?.(line.id);
    } catch (err) {
      if (mine === asked) say("❌ " + tr(err.message));
    }
  });
})();
