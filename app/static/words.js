// The user's own words (names, terms): a list like the phrases one teaches an input method.
(() => {
  const $ = (s) => document.querySelector(s);
  const dlg = $("#dlgWords"), list = $("#wordList"), word = $("#wWord"), reading = $("#wReading"), meaning = $("#wMeaning"), find = $("#wFind");
  let words = [], editing = null, guessed = "";

  function show() {
    const needle = find.value.trim().toLowerCase();
    find.hidden = words.length <= 8;
    const shown = words.filter((w) => !needle || (w.word + " " + w.reading + " " + w.meaning).toLowerCase().includes(needle));
    list.innerHTML = shown.map((w) => `<li data-word="${esc(w.word)}"${w.word === editing ? ' class="on"' : ""}>
      <b translate="no">${esc(w.word)}</b><span translate="no">${esc(w.reading)}</span><em translate="no">${esc(w.meaning)}</em>
      <button type="button" class="hic" data-del title="刪除">✕</button></li>`).join("") || (words.length ? "" : '<li class="empty">還沒有詞。</li>');
  }
  function clear() {
    editing = null;
    guessed = "";
    word.value = reading.value = meaning.value = "";
    $("#wAdd").textContent = "加入";
  }
  async function store(next) {
    const fd = new FormData();
    fd.append("words", JSON.stringify(next));
    fd.append("job", state.job?.id || "");
    const r = await fetch("/api/words", { method: "POST", body: fd });
    if (!r.ok) { toast("常用詞沒有存起來。"); return false; }
    const saved = await r.json();
    words = saved.words;
    window.wordsChanged(saved.pending);
    return true;
  }

  $("#btnWords").onclick = async () => {
    try { words = (await (await fetch("/api/words")).json()).words; } catch { toast("常用詞讀不到。"); return; }
    find.value = "";
    clear();
    show();
    dlg.showModal();
    word.focus();
  };
  // a first guess of the reading, left alone once the user has typed one
  word.addEventListener("change", async () => {
    if (reading.value && reading.value !== guessed) return;
    const asked = word.value.trim();
    const r = await (await fetch("/api/words/reading?text=" + encodeURIComponent(asked))).json();
    if (word.value.trim() === asked && (!reading.value || reading.value === guessed)) reading.value = guessed = r.reading;
  });
  $("#formWord").addEventListener("submit", async (e) => {
    e.preventDefault();
    const entry = { word: word.value.trim(), reading: reading.value.trim(), meaning: meaning.value.trim() };
    if (!entry.word) return;
    const rest = words.filter((w) => w.word !== entry.word && w.word !== editing);
    if (await store([entry, ...rest])) { clear(); show(); word.focus(); }
  });
  list.addEventListener("click", async (e) => {
    const row = e.target.closest("li[data-word]");
    if (!row) return;
    const found = words.find((w) => w.word === row.dataset.word);
    if (!found) return;
    if (e.target.closest("[data-del]")) {
      if (await store(words.filter((w) => w !== found))) { if (editing === found.word) clear(); show(); }
      return;
    }
    editing = found.word;
    word.value = found.word;
    reading.value = found.reading;
    meaning.value = found.meaning;
    guessed = "";
    $("#wAdd").textContent = "更新";
    show();
  });
  find.addEventListener("input", show);
})();
