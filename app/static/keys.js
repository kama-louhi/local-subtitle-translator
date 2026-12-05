// Shortcuts the user can change in the settings. A shortcut is written as the browser names keys, e.g. "Ctrl+Alt+KeyS".
(() => {
  const $ = (s) => document.querySelector(s);
  const NAMES = [["play", "播放 / 暫停"], ["back", "回放"], ["forward", "快進"], ["speed", "1× / 2× 切換"], ["mute", "靜音"], ["full", "全螢幕"],
    ["adjust", "穿透字幕開關"], ["zh", "懸浮字幕翻譯"], ["close", "關閉懸浮字幕"]];
  const GLOBAL = ["adjust", "zh", "close"];  // these work everywhere while the subtitles float
  const DEFAULTS = { play: "Space", back: "ArrowLeft", forward: "ArrowRight", speed: "KeyS", mute: "KeyM", full: "KeyF",
    adjust: "Ctrl+Alt+KeyS", zh: "Ctrl+Alt+KeyT", close: "Ctrl+Alt+KeyX" };
  // the keys the program knows (same list as settings.py)
  const KNOWN = /^(Key[A-Z]|Digit\d|Numpad\d|F([1-9]|1\d|2[0-4])|Space|Enter|PageUp|PageDown|End|Home|Arrow(Left|Up|Right|Down)|Insert|Delete|Semicolon|Equal|Comma|Minus|Period|Slash|Backquote|BracketLeft|Backslash|BracketRight|Quote)$/;
  let used = { ...DEFAULTS }, draft = { ...DEFAULTS }, editing = "", swallow = "";

  const combo = (e) => (e.ctrlKey ? "Ctrl+" : "") + (e.altKey ? "Alt+" : "") + (e.shiftKey ? "Shift+" : "") + e.code;
  /** Is this key press the shortcut for `name`? */
  window.isKey = (e, name) => !e.metaKey && combo(e) === used[name];

  const label = (value) => value.split("+").map((k) => ({ Space: "空白鍵", ArrowLeft: "←", ArrowRight: "→", ArrowUp: "↑", ArrowDown: "↓",
    Semicolon: ";", Equal: "=", Comma: ",", Minus: "-", Period: ".", Slash: "/", Backquote: "`", BracketLeft: "[", BracketRight: "]",
    Backslash: "\\", Quote: "'" }[k] || k.replace(/^(Key|Digit)/, "").replace(/^Numpad/, "Num "))).join(" + ");

  function note(text) {
    $("#keyNote").textContent = text;
  }
  function show() {
    const list = $("#keyList");
    list.innerHTML = "";
    for (const [name, title] of NAMES) {
      const row = document.createElement("div");
      row.className = "keyrow" + (name === "adjust" ? " first-global" : "");
      row.innerHTML = `<span></span><button type="button" class="pill"></button>`;
      row.firstChild.textContent = title;
      const b = row.lastChild;
      b.textContent = editing === name ? "按下按鍵…" : label(draft[name]);
      b.classList.toggle("accent", editing === name);
      b.onclick = () => { editing = editing === name ? "" : name; note(""); show(); };
      list.appendChild(row);
    }
  }

  addEventListener("keydown", (e) => {
    if (!editing) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    swallow = e.code;
    if (/^(Control|Alt|Shift|Meta)/.test(e.code)) return;  // wait for the key that goes with it
    if (e.code === "Escape") { editing = ""; note(""); return show(); }
    const value = combo(e), global = GLOBAL.includes(editing);
    if (e.metaKey || !KNOWN.test(e.code)) return note("這個按鍵不能用。");
    if (global && !e.ctrlKey && !e.altKey && !/^F\d/.test(e.code)) return note("這個快捷鍵在其他程式裡也有效，要搭配 Ctrl 或 Alt。");
    if (NAMES.some(([n]) => n !== editing && GLOBAL.includes(n) === global && draft[n] === value)) return note("這組按鍵已經用在別的功能。");
    draft[editing] = value;
    editing = "";
    note("");
    show();
  }, true);
  addEventListener("keyup", (e) => {  // letting go of the space bar would press the button again
    if (swallow !== e.code) return;
    swallow = "";
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);

  window.keys = {
    fill(saved) { used = { ...DEFAULTS, ...saved }; draft = { ...used }; editing = ""; note(""); show(); },
    value: () => JSON.stringify(draft),
  };
  $("#keyReset").onclick = () => { draft = { ...DEFAULTS }; editing = ""; note(""); show(); };
  $("#dlgSet").addEventListener("close", () => { editing = ""; });
  fetch("/api/settings").then((r) => r.json()).then((s) => window.keys.fill(s.keys)).catch(() => show());
})();
