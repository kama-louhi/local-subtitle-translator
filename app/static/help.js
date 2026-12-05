// Animated user manual: each topic is a small mock screen plus steps that a pretend cursor performs.
(() => {  // own scope: app.js and shots.js share the global one
const dlgHelp = $("#dlgHelp"), stage = $("#demo");

const line = (id, time, ja, zh, icon = "✎") => `<div class="m-line" id="${id}"><b>${time}</b><span>${ja}<i>${zh}</i></span><em class="m-pen">${icon}</em></div>`;
const bar = `<div class="m-bar"><u id="mBack">⟲5</u><u id="mPlay">▶</u><u id="mFwd">5⟳</u><s></s><u id="mSkip" class="pill2">⏱</u><u id="mSpeed" class="pill2">1×</u><u id="mQual" class="pill2">1080p</u><u id="mSingle" class="pill2">只播該句</u><u class="pill2">❐</u><u id="mFloatBtn" class="pill2">▤</u>
  <div class="m-menu" id="mMenu"><u>4×</u><u id="m2x">2×</u><u>1×</u><u>0.5×</u><u>0.25×</u></div></div>`;
const video = `<div class="m-video"><div class="m-cap" id="mText">ねこがいた！</div><div class="m-box" id="mBox"></div>
  <u class="m-capbtn" id="mCapBtn">⛶ 擷取畫面文字</u></div>`;
const lines = line("l1", "0:00.9", "今日はいい天気", "今天天氣真好") + line("l2", "0:04.5", "さんぽにいこう", "去散步吧") + line("l3", "0:08.1", "花が咲いた", "花開了");
const screen = (right) => `<div class="m-left">${video}</div><div class="m-right">${right}</div>${bar}`;
const speech = `<div class="m-head"><u id="mAll" class="pill2">翻譯</u><u id="mTr" class="pill2">中 / EN</u><u id="mPick" class="pill2"><svg viewBox="0 0 24 24"><path d="M3 5.5 4.4 4l1.6 1.6L9.1 2.5 10.5 4 6 8.5 3 5.5zM3 15.5 4.4 14 6 15.6l3.1-3.1L10.5 14 6 18.5l-3-3zM13 5h8v2h-8V5zm0 10h8v2h-8v-2z"/></svg></u><u id="mLib" class="pill2"><svg viewBox="0 0 24 24"><path d="M4 6H2v14a2 2 0 0 0 2 2h14v-2H4V6zm16-4H8a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2zm-8 12.5v-9l6 4.5-6 4.5z"/></svg></u><u id="mGear" class="pill2">⚙</u><u id="mNew" class="pill2 on">＋ 新增</u></div>
  <div class="m-tabs"><u id="tSpeech" class="on">語音文字</u><u id="tShot">畫面文字</u></div><div id="mList">${lines}</div>
  <div id="mShots">${line("s1", "0:06.2", "ねこがいた！", "有貓！", "⇄")}</div><div class="m-pickbar" id="mPickBar">已選 1 句<u id="mDel">刪除所選</u></div>`;
// the live screen has a picture, a column and a bar of its own
const liveScreen = `<div class="m-modes"><u id="mVideoTab" class="on">影片</u><u id="mLiveTab">直播</u></div>
  <div class="m-left m-low"><div class="m-video"><div class="m-cap">こんばんは！</div><u class="m-x" id="mX">✕</u>
  <div class="m-tools"><u id="mChatBtn" class="pill2">彈幕</u><u class="pill2">⛶ 擷取畫面文字</u></div>
  <div class="m-chat" id="mChat"><span>かわいい！</span><span>草</span><span>こんばんは〜</span><span>待ってた！</span></div></div></div>
  <div class="m-right m-low"><div class="m-head"><u id="mRec" class="pill2">紀錄</u></div>
  <div class="m-input" id="mLiveUrl">直播網址</div><div class="m-row"><u class="pill2" id="mEng">本機 / Gemini</u><u id="mLiveGo" class="m-btn">開始</u></div>
  <div class="m-row"><span><u class="pill2" id="mRead">假名 / 拼音 / 關</u> <u id="mAll" class="pill2">翻譯</u></span></div>
  <div id="mLiveList">${line("v1", "", "こんばんは", "晚安", "")}${line("v2", "", "聞こえますか", "聽得到嗎", "")}</div></div>
  <div class="m-bar"><u id="mPlay">▶</u><u>● 直播</u><s></s><u id="mSync" class="pill2">即時畫面 / 同步畫面</u><u class="pill2">❐</u><u>⛶</u></div>`;
const floating = `<div class="m-float" id="mFrame"><div class="m-ftools"><u>譯</u><u>✕</u></div><span id="mFloat">今日はいい天気</span><i>今天天氣真好</i></div><u class="m-key" id="mKey">Ctrl+Alt+S</u>`;
const pop = (id, title, body) => `<div class="m-pop" id="${id}"><h4>${title}</h4>${body}</div>`;

const on = (sel, cls = "on") => () => stage.querySelectorAll(sel).forEach((e) => e.classList.add(cls));
const off = (sel, cls = "on") => () => stage.querySelectorAll(sel).forEach((e) => e.classList.remove(cls));
const text = (sel, t) => () => (stage.querySelector(sel).firstChild.textContent = t);  // keeps the translation under it
const all = (...fns) => () => fns.forEach((f) => f());

const TOPICS = [
  { name: "新增影片",
    html: screen(speech) + pop("pNew", "新增影片", `<div class="m-input" id="mUrl">YouTube 網址或檔案路徑</div><div class="m-input">影片語言：自動偵測</div><u id="mGo" class="m-btn">開始</u>`),
    steps: [
      { at: "#mNew", say: "按右上角「＋ 新增」。", run: on("#pNew") },
      { at: "#mUrl", say: "貼上 YouTube 網址、本機檔案路徑，或選擇檔案。", run: text("#mUrl", "https://youtu.be/xxxxxxxx") },
      { at: "#mGo", say: "按「開始」。字幕會邊辨識邊出現；有原生日／英字幕時直接使用。", run: off("#pNew") },
    ] },
  { name: "播放控制", html: screen(speech),
    steps: [
      { at: "#mPlay", say: "播放／暫停（預設空白鍵，或直接點影片）。", run: text("#mPlay", "❚❚") },
      { at: "#mFwd", say: "快進、回放（預設鍵盤 → ←）。", run: () => {} },
      { at: "#mSkip", say: "按碼錶圖示選秒數：1、2、5、10 秒。", run: all(on("#mSkip"), text("#mBack", "⟲10"), text("#mFwd", "10⟳")) },
      { at: "#mSpeed", say: "按倍速鈕，清單往上拉出。", run: on("#mMenu") },
      { at: "#m2x", say: "可選 0.25～4 倍（預設 S 鍵切換 1× / 2×）。", run: all(off("#mMenu"), text("#mSpeed", "2×"), on("#mSpeed")) },
      { at: "#mSingle", say: "「只播該句」亮著時，點字幕只播那一句；關掉就繼續往下播。", run: on("#mSingle") },
      { at: "#mQual", say: "網址影片處理完後，可用畫質鈕換畫質，字幕會保留。", run: all(on("#mQual"), text("#mQual", "720p")) },
    ] },
  { name: "字幕與翻譯", html: screen(speech),
    steps: [
      { at: "#l2 span", say: "左鍵點一句字幕，影片跳到那裡播放，該句變亮。", run: on("#l2", "active") },
      { at: "#l2 span", say: "右鍵點那句，顯示或收起翻譯。", right: true, run: on("#l2", "zh") },
      { at: "#mAll", say: "「翻譯」按鈕一次打開所有翻譯，語音和畫面文字都適用。", run: all(on("#mAll"), on(".m-line", "zh")) },
      { at: "#mTr", say: "「中／EN」切換翻成中文或英文；第一次切換會重新翻譯，之後可立即切回。", run: all(on("#mTr"), text("#l1 i", "Nice weather today"), text("#l2 i", "Let's take a walk"), text("#l3 i", "The flowers bloomed")) },
    ] },
  { name: "修改字幕",
    html: screen(speech) + pop("pEdit", "修改這一句", `<div class="m-input" id="mOrig">さんぽにいこう</div><div class="m-input" id="mZh">去散步吧</div><div class="m-input">開始 4.50　結束 7.00</div><u id="mRedo" class="pill2">重新辨識（本機 / Google）</u><u id="mSave" class="m-btn">儲存</u>`),
    steps: [
      { at: "#l2 .m-pen", say: "滑鼠移到句子上按鉛筆（點左邊的時間也可以）。", before: on("#l2", "hover"), run: on("#pEdit") },
      { at: "#mRedo", say: "原文、翻譯、起訖時間都能改；也能只對這句重新辨識或重翻。", run: all(text("#mOrig", "ねこだ！"), text("#mZh", "是貓！")) },
      { at: "#mSave", say: "按「儲存」才會套用。", run: all(off("#pEdit"), text("#l2 span", "ねこだ！")) },
    ] },
  { name: "刪除多句", html: screen(speech),
    steps: [
      { at: "#mPick", say: "按右上的勾選圖示。（只刪一句可直接按垃圾桶）", run: all(on("#mPick"), on("#mPickBar")) },
      { at: "#l2 span", say: "點字幕來勾選，可以選很多句。", run: on("#l2", "picked") },
      { at: "#mDel", say: "按「刪除所選」。刪掉後無法復原。", run: all(on("#l2", "gone"), off("#mPickBar"), off("#mPick")) },
    ] },
  { name: "擷取畫面文字", html: screen(speech),
    steps: [
      { at: "#mCapBtn", say: "按影片右上角「擷取畫面文字」，影片會暫停。", run: on("#mCapBtn") },
      { at: "#mText", drag: true, say: "在畫面上拖曳框住整行字，放開就自動辨識。", run: on("#mBox") },
      { at: "#tShot", say: "結果直接加到「畫面文字」。預設用本機辨識，可在設定改成 Google。", run: all(off("#mBox"), off("#mCapBtn"), off("#tSpeech"), on("#tShot"), on("#mList", "hide"), on("#mShots")) },
      { at: "#s1 span", say: "點畫面文字：跳到那一格、暫停，並標出當時框的位置。", run: all(on("#s1", "active"), on("#mBox")) },
    ] },
  { name: "取代語音文字",
    html: screen(speech) + pop("pRep", "取代語音文字", `<div class="m-input">ねこがいた！</div><u id="mWay1" class="m-btn">方法一：去點選句子</u><u class="pill2">方法二：指定開始～結束時間</u>`),
    steps: [
      { at: "#tShot", say: "先擷取畫面文字，再打開「畫面文字」清單。", run: all(off("#tSpeech"), on("#tShot"), on("#mList", "hide"), on("#mShots")) },
      { at: "#s1 em", say: "按那一筆的 ⇄「取代語音文字」。", before: on("#s1", "hover"), run: on("#pRep") },
      { at: "#mWay1", say: "選一種方法：直接點句子，或指定時間範圍。", run: all(off("#pRep"), off("#mShots"), off("#tShot"), on("#tSpeech"), off("#mList", "hide"), on("#mList", "choosing")) },
      { at: "#l2 span", say: "點要換掉的那一句，確認後就取代（時間不變）。", run: all(off("#mList", "choosing"), text("#l2 span", "ねこがいた！"), on("#l2", "active")) },
    ] },
  { name: "直播", html: liveScreen,
    steps: [
      { at: "#mLiveTab", say: "最上排切到「直播」，貼上直播或直播存檔的網址。", run: all(off("#mVideoTab"), on("#mLiveTab"), text("#mLiveUrl", "https://youtu.be/xxxxxxxx")) },
      { at: "#mLiveGo", say: "選本機或 Gemini，按「開始」；進行中也能換。", run: all(on("#mEng"), on("#mLiveList")) },
      { at: "#mRead", say: "「假名／拼音／關」切換日文讀音。", run: on("#mRead") },
      { at: "#v2 span", say: "右鍵看單句翻譯，「翻譯」一次全開。也能擷取畫面文字。", right: true, run: on("#v2", "zh") },
      { at: "#mChatBtn", say: "按「彈幕」，聊天室從右邊滑出蓋在畫面上；按欄內「框選翻譯」框住留言就能翻譯。", run: all(on("#mChatBtn"), on("#mChat")) },
      { at: "#mSync", say: "「即時畫面」最新但字幕晚幾秒；「同步畫面」晚約 15～30 秒，翻譯跟講話同時出現。", before: all(off("#mChatBtn"), off("#mChat")), run: on("#mSync") },
      { at: "#mPlay", say: "滑鼠移到下方，控制列才出現：播放、即時／同步、畫質、音量、子母畫面、懸浮字幕、全螢幕。中間的分隔線可以左右拖。", run: () => {} },
      { at: "#mPlay", say: "直播存檔（YouTube）不用先下載：直接播放，字幕邊看邊產生。可拖時間軸，點字幕跳過去。", run: () => {} },
      { at: "#mX", say: "左上角 ✕ 關閉直播；看過的內容存在「紀錄」。", run: all(off("#mLiveList"), on("#mRec")) },
    ] },
  { name: "懸浮字幕", html: screen(speech) + floating,
    steps: [
      { at: "#mFloatBtn", say: "按「懸浮字幕」圖示（字幕框）：多一個置頂的字幕框，主視窗維持原樣。", run: on("#mFrame") },
      { at: "#mFloat", say: "拖框的中間移動位置，拖邊框或角落調整大小。", dy: -90, run: on("#mFrame", "moved") },
      { at: "#mFloat", say: "按右鍵看翻譯；滑鼠移到框上會出現翻譯和關閉按鈕。", right: true, run: on("#mFrame", "zh") },
      { at: "#mKey", say: "按 Ctrl+Alt+S 變成穿透字幕：只看得到字，滑鼠會穿過去。再按一次叫回框。", before: on("#mKey"), run: on("#mFrame", "through") },
      { at: "#mKey", say: "Ctrl+Alt+T 開關翻譯，Ctrl+Alt+X 關閉。快捷鍵可以在「設定」改。", before: text("#mKey", "Ctrl+Alt+T"), run: off("#mFrame", "zh") },
      { at: "#mFloat", say: "在直播開的懸浮字幕，切到「影片」也會繼續。沒開懸浮字幕時，全螢幕的字幕固定在畫面下方。", run: () => {} },
    ] },
  { name: "片庫與設定",
    html: screen(speech) + pop("pLib", "片庫", `<div class="m-input" id="mItem">旅行の動画…　完成　🗑</div>`) + pop("pSet", "設定（齒輪）", `<div class="m-input">辨識＋翻譯引擎：本機 / Gemini</div><div class="m-input">畫面文字擷取：本機 / Gemini</div><div class="m-input">Gemini API key：••••••</div><div class="m-input">影片／模型存放資料夾：瀏覽…</div>`),
    steps: [
      { at: "#mLib", say: "片庫圖示列出處理過的影片，點一下切換，✕ 刪除。", run: on("#pLib") },
      { at: "#mItem", say: "播放位置會記住，下次打開接著看。", run: off("#pLib") },
      { at: "#mGear", say: "右上齒輪是「設定」：選引擎、畫面辨識方式、貼 Gemini API key、指定存放資料夾。", run: on("#pSet") },
      { at: "#mGear", say: "Gemini 用量用完時會提示，預設自動改用本機接著做（設定裡可關）。", run: () => {} },
      { at: "#mGear", say: "「設定」的「快捷鍵」可以自訂播放和懸浮字幕的按鍵。", run: () => {} },
    ] },
];

let topic = 0, run = 0, paused = false;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function wait(ms, token) {  // pausable delay; false once this playback is obsolete
  for (let t = 0; t < ms; t += 50) {
    await sleep(50);
    while (paused && token === run) await sleep(100);
    if (token !== run) return false;
  }
  return true;
}

async function play(index) {
  const token = ++run;
  topic = index;
  const tp = TOPICS[index];
  $("#helpNav").querySelectorAll("button").forEach((b, i) => b.classList.toggle("on", i === index));
  $("#helpSteps").innerHTML = tp.steps.map((s) => `<li>${s.say}</li>`).join("");
  while (token === run) {
    stage.innerHTML = tp.html + '<div id="mCursor"><svg viewBox="0 0 24 24"><path d="M4 2l16 10-7 1.5L9.5 21z"/></svg><span></span></div>';
    const cursor = stage.querySelector("#mCursor");
    if (!(await wait(500, token))) return;
    for (let i = 0; i < tp.steps.length; i++) {
      const s = tp.steps[i];
      [...$("#helpSteps").children].forEach((li, k) => li.classList.toggle("on", k === i));
      s.before?.();
      if (!(await wait(250, token))) return;
      const target = stage.querySelector(s.at).getBoundingClientRect(), box = stage.getBoundingClientRect();
      const x = target.left - box.left + target.width / 2, y = target.top - box.top + target.height / 2;
      if (s.drag) {  // move to one corner, then draw the selection to the other
        cursor.style.transform = `translate(${x - target.width / 2 - 6}px, ${y - target.height / 2 - 4}px)`;
        if (!(await wait(800, token))) return;
        s.run();
        cursor.style.transitionDuration = "1.6s";
        cursor.style.transform = `translate(${x + target.width / 2 + 6}px, ${y + target.height / 2 + 4}px)`;
        if (!(await wait(2200, token))) return;
        cursor.style.transitionDuration = "";
        continue;
      }
      cursor.style.transform = `translate(${x}px, ${y}px)`;
      if (!(await wait(900, token))) return;
      cursor.querySelector("span").textContent = s.right ? "右鍵" : "";
      cursor.classList.remove("click");
      void cursor.offsetWidth;
      cursor.classList.add("click");
      if (!(await wait(250, token))) return;
      s.run();
      if (s.dy) cursor.style.transform = `translate(${x}px, ${y + s.dy}px)`;  // dragging it along
      if (!(await wait(2000, token))) return;
      cursor.querySelector("span").textContent = "";
    }
    if (!(await wait(1500, token))) return;  // then loop
  }
}

TOPICS.forEach((t, i) => {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = t.name;
  b.onclick = () => { setPaused(false); play(i); };
  $("#helpNav").appendChild(b);
});
function setPaused(p) { paused = p; $("#helpPause").textContent = p ? "▶ 繼續" : "❚❚ 暫停"; }
function open() { $("#video").pause(); dlgHelp.showModal(); setPaused(false); play(topic); }
$("#btnHelp").onclick = open;
window.openHelp = (name) => { topic = Math.max(0, TOPICS.findIndex((t) => t.name === name)); open(); };
$("#helpPause").onclick = () => setPaused(!paused);
$("#helpNext").onclick = () => { setPaused(false); play((topic + 1) % TOPICS.length); };
$("#helpClose").onclick = () => dlgHelp.close();
dlgHelp.addEventListener("close", () => { run++; stage.innerHTML = ""; });
})();
