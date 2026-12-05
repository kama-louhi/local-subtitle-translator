// The text records of followed streams: look at one, delete one, or open the folder.
(() => {
  const $ = (s) => document.querySelector(s);
  const dlg = $("#dlgRec"), list = $("#recList"), text = $("#recText"), back = $("#recBack");
  let records = [];

  function show() {
    text.hidden = back.hidden = true;
    list.hidden = false;
    list.innerHTML = records.map((r, i) => `<li data-i="${i}"><b translate="no">${esc(r.name.replace(/\.txt$/, ""))}</b>
      <button type="button" class="hic" data-del title="刪除">✕</button></li>`).join("") || '<li class="empty">還沒有紀錄。</li>';
  }
  $("#liveRecords").onclick = async () => {
    try { records = (await (await fetch("/api/live/records")).json()).records; } catch { toast("紀錄讀不到。"); return; }
    show();
    dlg.showModal();
  };
  list.addEventListener("click", async (e) => {
    const row = e.target.closest("li[data-i]");
    if (!row) return;
    const { name } = records[+row.dataset.i];
    if (e.target.closest("[data-del]")) {
      if (!confirm(tr("要刪除這份紀錄嗎？刪掉後無法復原。"))) return;
      const fd = new FormData();
      fd.append("name", name);
      const r = await fetch("/api/live/records/delete", { method: "POST", body: fd });
      if (r.ok) records = (await r.json()).records;
      show();
      return;
    }
    const r = await fetch("/api/live/record?name=" + encodeURIComponent(name));
    if (!r.ok) return toast("紀錄讀不到。");
    text.textContent = (await r.json()).text;
    list.hidden = true;
    text.hidden = back.hidden = false;
    text.scrollTop = 0;
  });
  back.onclick = show;
  $("#recFolder").onclick = () => fetch("/api/live/records/folder", { method: "POST" });
})();
