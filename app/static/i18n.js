"use strict";
// Interface language. The page is written in Chinese; in English mode every interface string is looked up here
// (exact text first, then patterns). Subtitles, translations and video titles are never touched.
// A new installation starts in English; Chinese is chosen in the settings.
const UI_LANG = localStorage.uiLang === "zh" ? "zh" : "en";

const EN = {
  "影片": "Video", "直播": "Live", "直播畫面": "Live stream", "貼上直播或直播存檔網址，按「開始」": "Paste a stream or stream archive address and press Start",
  "直播或直播存檔網址": "Stream or stream archive address", "直播語言": "Stream language", "秒": "s", "停止": "Stop",
  
  "畫面距離目前直播的秒數": "Seconds the picture is behind the broadcast", "收聽中（沒有可用的 NVIDIA 顯示卡，用 CPU 辨識）": "Listening (no usable NVIDIA card: recognizing on the processor)", "聽到說話就會出現字幕…": "Subtitles appear as soon as someone speaks…", "（來不及翻譯，已跳過）": "(skipped to keep up)", "網址影片處理完後，可用畫質鈕換畫質，字幕會保留。": "Once a video from a web address is finished, the quality button changes the picture; subtitles stay.", "「即時畫面」最新但字幕晚幾秒；「同步畫面」晚約 15～30 秒，翻譯跟講話同時出現。": "Live is the newest picture with subtitles a few seconds later; Synced runs about 15–30 s behind with the translation in step.", "Gemini 用量用完時會提示，預設自動改用本機接著做（設定裡可關）。": "When Gemini quota runs out you are told, and work carries on locally by default (can be turned off in Settings).", "譯": "Tr", "常用詞": "Words", "常用詞：名字和術語，辨識和翻譯都會參考": "Your words: names and terms used by recognition and translation", "名字、術語記在這裡，辨識和翻譯（本機、Gemini）都會參考。": "Keep names and terms here; recognition and translation (local and Gemini) follow them.", "原文（例：兎田ぺこら）": "Word (e.g. 兎田ぺこら)", "讀音（假名／羅馬）": "Reading (kana / romaji)", "翻譯（可不填）": "Translation (optional)", "加入": "Add", "更新": "Update", "搜尋": "Search", "還沒有詞。": "No words yet.", "常用詞沒有存起來。": "The word list was not saved.", "常用詞讀不到。": "Could not read the word list.", "本機翻譯": "Local translation", "關閉直播": "Close the stream", "載入中…": "Loading…", "補翻": "Translate them", "本機翻譯引擎（Ollama）停掉了，重新啟動也沒有回應。確認 Ollama 後按「重試」接著翻。": "The local translator (Ollama) stopped and did not answer after a restart. Check Ollama, then press Retry to continue.", "錯誤：本機翻譯引擎（Ollama）停掉了，重新啟動也沒有回應。確認 Ollama 後按「重試」接著翻。": "Error: the local translator (Ollama) stopped and did not answer after a restart. Check Ollama, then press Retry to continue.", "字幕準備中…": "Preparing subtitles…", "關閉影片（片庫裡還在）": "Close the video (it stays in the library)", "紀錄": "Records", "看過的直播自動存下的文字紀錄": "Text records saved from the streams you followed", "直播紀錄": "Live records", "跟看直播時自動存成文字檔。": "Saved automatically as text files while you follow a stream.", "開啟資料夾": "Open folder", "返回": "Back", "還沒有紀錄。": "No records yet.", "紀錄讀不到。": "Could not read the record.", "要刪除這份紀錄嗎？刪掉後無法復原。": "Delete this record? This cannot be undone.", "找不到這份紀錄。": "Record not found.", "Gemini 只聽原文，翻譯由本機做": "Gemini only writes down the original; translation is done on this computer", "Gemini 暫時到達每分鐘上限，稍後自動繼續。": "Gemini hit its per-minute limit; it carries on by itself shortly.", "Gemini 今天的額度用完了，直播已改用本機翻譯。": "Gemini's quota for today is used up; switched to local translation.", "Gemini 今天的額度用完了，原文暫時用本機辨識，翻譯照常。": "Gemini's quota for today is used up; the original is recognized locally for now and translation carries on.", "Gemini 今天的額度用完了。開啟「本機翻譯」或「用完改本機」就能繼續翻譯。": "Gemini's quota for today is used up. Turn on Local translation or Auto-switch to keep translating.", "（等 Gemini 恢復…）": "(waiting for Gemini…)", "（這句沒有翻譯）": "(no translation)", "換語言了，從下一句開始。": "Languages changed, from the next sentence on.", "換語言了，從目前位置重新辨識。": "Languages changed; recognizing again from here.", "正在跟看直播，停止直播後開始處理": "A live stream is being followed; this starts when you stop it", "這個直播剛結束，YouTube 還在整理存檔，晚一點再試。": "This stream has just ended and YouTube is still preparing the archive. Try again later.", "直播網址": "Stream address", "直播存檔（YouTube）不用先下載：直接播放，字幕邊看邊產生。可拖時間軸，點字幕跳過去。": "Stream archives (YouTube) need no download: they play at once and subtitles are made as you watch. Drag the timeline, or click a line to jump there.", "這個直播還沒開始。": "This stream has not started yet.", "只有 YouTube 的直播存檔可以在這裡看。其他網站請用「影片」模式新增。": "Only YouTube stream archives can be watched here. Add other sites in Video mode.", "字幕已準備好": "Subtitles ready", "讀不到這個存檔的聲音。": "Could not read the sound of this archive.", "回放": "Back", "靜音": "Mute", "全螢幕": "Full screen", "右鍵看單句翻譯，「翻譯」一次全開。也能擷取畫面文字。": "Right-click a line for its translation, or Translate to show all. Text capture works too.", "滑鼠移到下方，控制列才出現：播放、即時／同步、畫質、音量、懸浮字幕、全螢幕。切到「影片」時直播照樣播放。": "Move the mouse to the bottom for the control bar: play, live / synced, quality, volume, floating subtitles, full screen. The stream keeps playing when you switch to Video.", "「設定」的「快捷鍵」可以自訂播放和懸浮字幕的按鍵。": "Under Shortcuts in Settings you can choose the keys for playback and floating subtitles.", "按「懸浮字幕」圖示：多一個置頂的字幕框，主視窗維持原樣。": "Press the floating subtitles icon: a subtitle frame appears on top, and the main window stays as it is.", "拖框的中間移動位置，拖邊框或角落調整大小。": "Drag the middle of the frame to move it; drag a side or corner to resize.", "按右鍵看翻譯；滑鼠移到框上會出現翻譯和關閉按鈕。": "Right-click for the translation; hover the frame for translation and close.", "按 Ctrl+Alt+S 變成穿透字幕：只看得到字，滑鼠會穿過去。再按一次叫回框。": "Ctrl+Alt+S makes it see-through: only the words, and the mouse passes through. Press again to get the frame back.", "Ctrl+Alt+T 開關翻譯，Ctrl+Alt+X 關閉。快捷鍵可以在「設定」改。": "Ctrl+Alt+T toggles the translation, Ctrl+Alt+X closes. Shortcuts can be changed in Settings.", "在直播開的懸浮字幕，切到「影片」也會繼續。沒開懸浮字幕時，全螢幕的字幕固定在畫面下方。": "Floating subtitles opened on a live stream carry on after switching to Video. Without them, full-screen subtitles stay fixed at the bottom of the picture.", "Ctrl+Alt+S 穿透": "Ctrl+Alt+S see-through", "快捷鍵": "Shortcuts", "恢復預設": "Restore defaults", "按下按鍵…": "Press a key…", "空白鍵": "Space", "懸浮字幕翻譯": "Floating translation", "這個按鍵不能用。": "That key cannot be used.", "這個快捷鍵在其他程式裡也有效，要搭配 Ctrl 或 Alt。": "This shortcut also works inside other programs, so combine it with Ctrl or Alt.", "這組按鍵已經用在別的功能。": "Those keys are already used for something else.", "音量": "Volume", "建立失敗": "Could not create", "載入語音辨識模型…": "Loading the speech model…", "連不到 Ollama。請確認 Ollama 有在執行。": "Cannot reach Ollama. Make sure it is running.", "這是正在進行中的直播。請切到最上排的「直播」跟看，或等直播結束再新增。": "This stream is still live. Follow it in Live mode (top bar), or add it after it ends.", "本機 / Gemini": "Local / Gemini", "即時畫面 / 同步畫面": "Live / Synced", "最上排切到「直播」，貼上直播或直播存檔的網址。": "Switch to Live in the top bar and paste the address of a stream or its archive.", "選本機或 Gemini，按「開始」；進行中也能換。": "Choose Local or Gemini and press Start; you can change it any time.", "懸浮字幕：只留字幕浮在畫面上": "Floating subtitles: only the subtitles, on top of everything", "懸浮字幕": "Floating subtitles", "瀏覽器擋住了新視窗，請允許彈出視窗。": "The browser blocked the window. Please allow pop-ups.", "懸浮字幕視窗開不起來。": "Could not open the floating window.", "懸浮字幕視窗只有桌面程式可以開。": "The floating window is only available in the desktop program.", "播放 / 暫停": "Play / pause", "關閉懸浮字幕": "Close floating subtitles", "畫質": "Quality", "畫質：自動": "Quality: auto", "畫質（網址影片）": "Quality (videos from a web address)", "畫質（重新下載畫面，字幕保留）": "Quality (downloads the picture again; subtitles stay)", "最高 2160p": "Up to 2160p", "最高 1440p": "Up to 1440p", "最高 1080p": "Up to 1080p", "最高 720p": "Up to 720p", "最高 480p": "Up to 480p", "最高 360p": "Up to 360p", "影片處理完成後才能換畫質。": "The quality can be changed once the video is finished.", "只有網址新增的影片可以換畫質。": "Only videos added from a web address can change quality.", "Gemini 用量用完時，自動改用本機": "Switch to local automatically when Gemini quota runs out", "用完改本機": "Auto-switch", "你的 Gemini 用量已經用完了，已自動改用本機完成。": "Your Gemini quota is used up; finished with local processing instead.", "你的 Gemini 用量已經用完了，直播已自動改用本機翻譯。": "Your Gemini quota is used up; the live stream switched to local translation.", "你的 Gemini 用量已經用完了。沒有開啟自動切換，暫時只顯示原文。": "Your Gemini quota is used up. Auto-switch is off, so only the original is shown for now.", "（Gemini 用量用完，沒有翻譯）": "(Gemini quota used up, not translated)", "翻譯引擎": "Translation engine", "點一下關閉": "Click to close", "畫面晚約 15～30 秒（看翻譯引擎），翻譯跟講話同時出現": "Picture about 15–30 s behind (depends on the engine); the translation appears as the words are spoken", "要用 Gemini，請先在設定貼上 API key。": "To use Gemini, paste your API key in Settings first.", "你的 Gemini 用量已經用完了（今天的額度用完，明天重置）。之後按「重試」可以接著做。": "Your Gemini quota is used up (today's free quota is gone; it resets tomorrow). Press Retry then to continue.", "你的 Gemini 用量已經用完了（達到上限，也可能只是每分鐘的限制）。稍等幾分鐘再按「重試」可以接著做。": "Your Gemini quota is used up (limit reached, possibly just the per-minute one). Wait a few minutes, then press Retry to continue.", "Gemini 無法使用，直播改用本機翻譯。請到設定檢查 API key。": "Gemini is unavailable; the live stream now uses local translation. Check your API key in Settings.", "Gemini 伺服器忙碌，稍後按「重試」即可接續。": "Gemini is busy. Press Retry later to continue.", "即時畫面": "Live", "同步畫面": "Synced", "畫面最即時，字幕晚幾秒出現": "Newest picture; subtitles follow a few seconds later", "畫面": "Screen", "取得畫面中…": "Grabbing the picture…", "這個直播沒有可以直接播放的畫面。": "This stream has no picture the app can play.", "這個直播沒有可以擷取的畫面。": "This stream has no picture to capture.", "擷取畫面失敗，請再試一次。": "Could not capture the picture. Try again.", "這張畫面已經過期，請重新擷取。": "That picture has expired. Capture again.", "框得太小了，請框大一點。": "The box is too small.", "直播沒有在跟看中。": "No live stream is being followed.", "（這句沒翻出來）": "(no translation for this line)",
  "連接直播中…": "Connecting to the stream…", "準備翻譯模型…": "Preparing the translation model…", "收聽中…": "Listening…", "重新連接中…": "Reconnecting…",
  "直播已結束或中斷。": "The stream ended or was interrupted.", "已停止。": "Stopped.",
  "請貼上直播網址。": "Paste a stream address.", "已經有一個直播在跟看中，請先停止。": "A live session is already running; stop it first.",
  "正在處理影片，等它跑完（或刪除）才能看直播。": "A video is being processed; wait for it (or delete it) before going live.",
  // main window
  "尚未開啟影片": "No video open", "按「＋ 新增」開始": "Press “＋ New” to start",
  "在畫面上框出文字來辨識和翻譯": "Draw a box on the picture to read and translate text", "擷取畫面文字": "Capture text",
  "日文讀音": "Japanese readings", "假名": "Kana", "拼音": "Romaji", "關": "Off", "翻譯": "Translate",
  "顯示全部翻譯（也可以在單句上按右鍵）": "Show all translations (or right-click one line)",
  "選取多句刪除": "Select lines to delete", "片庫": "Library", "操作手冊": "User guide", "設定": "Settings", "＋ 新增": "＋ New",
  "語音文字": "Speech", "畫面文字": "On-screen text", 
  "辨識中，字幕會陸續出現…": "Recognizing… lines will appear as they are ready",
  "按影片右上角「擷取畫面文字」新增": "Use “Capture text” at the top right of the video",
  "點要取代的句子": "Click the line to replace", "取消": "Cancel", "刪除所選": "Delete selected", "回到目前位置": "Back to current line",
  "快進／回放秒數": "Skip length", 
  "播放速度": "Playback speed", "快進": "Forward", "1×（正常）": "1× (normal)",
  "點字幕時：只播該句 / 繼續播放": "When a line is clicked: play only it / keep playing", "只播該句": "This line only", "點句後繼續播": "Keep playing",
  "1× / 2× 切換": "Toggle 1× / 2×", "穿透字幕開關": "See-through on / off",
  "編輯時間軸": "Edit timing", "修改／重新辨識這句": "Edit / recognize again", "刪除這句": "Delete this line", "刪除": "Delete", "修改": "Edit",
  "跳到這個畫面": "Jump to this frame", "取代語音文字": "Replace speech text", "（沒有翻譯）": "(no translation)", "（翻譯中…）": "(translating…)",
  "點字幕來勾選": "Click lines to select", "準備影片中…": "Preparing video…", "重試": "Retry",
  // status
  "排隊中": "Queued", "字幕": "Subtitles", "下載中": "Downloading", "轉檔中": "Converting", "語音辨識": "Speech recognition", "完成": "Done", "錯誤": "Error",
  "排隊中…": "Queued…", "下載影片中…": "Downloading video…", "轉換成瀏覽器可播放的格式…": "Converting to a playable format…",
  "檢查影片有沒有原生字幕…": "Looking for uploaded subtitles…", "載入語音辨識模型…（第一次會下載約 1.6 GB）": "Loading speech model… (about 1.6 GB on first use)",
  // dialogs
  "新增影片": "Add a video", "YouTube 網址或檔案路徑": "YouTube URL or file path", "或選擇檔案": "Or choose a file", "影片語言": "Video language",
  "自動偵測": "Auto detect", "日文": "Japanese", "英文": "English", "有原生字幕就直接用": "Use uploaded subtitles if available", "聲音類型": "Audio type", "自動": "Auto", "說話": "Speech", "歌曲": "Song",
  "未設定 Gemini key，將使用本機模型。": "No Gemini key: local models will be used.", "去設定": "Open settings", "開始": "Start",
  "建立中…": "Creating…", "上傳中…": "Uploading…",
  "修改這一句": "Edit line", "插入一句（在目前播放位置）": "Insert a line (at the current time)", "新增一句": "New line", "＋ 插入一句": "+ Insert line", "先開啟一部影片。": "Open a video first.", "譯文留白的話，儲存時會自動翻譯。": "Leave the translation empty to have it translated on save.", "請先輸入原文。": "Type the original text first.", "翻譯失敗。再按一次「儲存」會先不含翻譯存入。": "Translation failed. Press Save again to store the line without it.", "原文": "Original", "譯文": "Translation", "開始（秒）": "Start (s)", "結束（秒）": "End (s)",
  "用目前播放位置": "Use current time", "提早 0.5 秒": "0.5 s earlier", "延後 0.5 秒": "0.5 s later", "▶ 試聽": "▶ Play", "↻ 重新辨識": "↻ Recognize", "↻ 重新翻譯": "↻ Translate", "↻ 重新讀框": "↻ Read box",
  "本機": "Local", "按「儲存」才會套用。": "Nothing changes until you press Save.", "儲存": "Save",
  "處理中…（重新辨識要一點時間）": "Working… (recognition takes a moment)", "處理中…": "Working…", "翻譯中…": "Translating…",
  "✔ 已填入結果，確認後按「儲存」。": "✔ Filled in. Check it, then press Save.",
  "修改畫面文字": "Edit on-screen text", "時間（秒）": "Time (s)", "重新讀這個框": "Read the box again",
  "新的原文": "New original", "新的譯文": "New translation", "翻譯成": "Translate into", "繁體中文": "Traditional Chinese", "翻譯成中文或英文": "Translate into Chinese or English",
  "切換失敗": "Could not switch", "下載模型": "Downloading model", "影片格式轉換失敗。": "Could not convert the video.", "連不到本機程式": "Cannot reach the program", "翻譯畫面文字…": "Translating on-screen text…",
  "影片處理完成後才能切換翻譯語言。": "You can switch the language when the video has finished processing.",
  "原文就是英文，不需要翻成英文。": "The video is already in English.", "方法一：點選句子": "Option 1: click a line", "去點選句子": "Choose a line",
  "方法二：指定時間（秒）": "Option 2: time range (s)", "結束": "End", "取代這段時間": "Replace this range",
  "結束時間要大於開始時間。": "End must be later than start.", "這段時間沒有語音文字，會新增一句。": "No speech line here; a new one will be added.",
  "拖曳框出文字（Esc 取消）": "Drag a box around the text (Esc cancels)", 
  "重新框": "Redraw",
  "辨識中…": "Reading…", "辨識中…（本機第一次要載入模型，約需 10～30 秒）": "Reading… (the first local run takes 10–30 s)",
  "先開啟一部有畫面的影片。": "Open a video with a picture first.",
  "辨識與翻譯": "Recognition and translation", "Gemini（品質較好，需要 key）": "Gemini (better quality, needs a key)", "本機（免費、離線）": "Local (free, offline)",
  "畫面文字擷取": "On-screen text reader", "Gemini（需要 key）": "Gemini (needs a key)", "貼上 key": "Paste your key", "尚未設定": "Not set",
  "申請 key / 設定付費 ↗": "Get a key / billing ↗", "價格 ↗": "Pricing ↗", "儲存位置": "Storage folders", "影片與字幕": "Videos and subtitles",
  "瀏覽…": "Browse…", "一起搬移現有影片": "Move existing videos too", "模型": "Models", "系統預設": "System default",
  "「假名／拼音／關」切換日文讀音。": "Switch the Japanese readings: kana, romaji or off.", "按「彈幕」，聊天室從右邊滑出蓋在畫面上；按欄內「框選翻譯」框住留言就能翻譯。": "Press Chat: the stream chat slides over the picture. Use Box & translate in it and drag over messages.", "左上角 ✕ 關閉直播；看過的內容存在「紀錄」。": "✕ at the top left closes the stream; what you followed is kept under Records.", "假名 / 拼音 / 關": "Kana / Romaji / Off", "● 直播": "● Live", "晚安": "Good evening", "聽得到嗎": "Can you hear me?", "彈幕": "Chat", "在畫面上疊出聊天室彈幕": "Lay the stream chat over the picture", "框選翻譯": "Box & translate", "在彈幕上框出文字來翻譯": "Drag a box over chat messages to translate them", "收起彈幕": "Hide chat", "聊天室彈幕": "Stream chat", "彈幕已定格，拖曳框住要翻譯的部分（Esc 取消）": "Chat held still: drag over what to translate (Esc cancels)", "翻譯中…": "Translating…", "框選翻譯彈幕只有桌面程式可以用。": "Translating boxed chat works only in the desktop program.", "換模型位置後，缺的模型會下載過去（數 GB）。": "After changing the model folder, models missing there are downloaded into it (several GB).",
  "測試 key 中…": "Testing key…", "儲存中…": "Saving…", "搬移影片中…": "Moving videos…", "切換資料夾中…": "Switching folder…", "預設：": "Default: ",
  "還沒有任何影片": "No videos yet", "關閉": "Close",
  // messages from the program
  "請確認時間欄位有填好": "Please fill in the time fields", "請確認欄位都有填好": "Please fill in all fields", "刪除失敗": "Delete failed",
  "擷取失敗": "Capture failed", "取代失敗，請確認時間欄位": "Replace failed; check the time fields",
  "影片還在處理中，跑完才能修改。": "The video is still processing; edit it when it is done.",
  "影片還在處理中，跑完才能取代語音文字。": "The video is still processing; try again when it is done.",
  "只接受本機的操作": "Only requests from this computer are accepted", "正在搬移影片資料夾，請稍候。": "Moving the video folder, please wait.",
  "請輸入網址、檔案路徑，或選擇檔案": "Enter a URL or path, or choose a file", "字幕已經變動，請重新整理頁面。": "The lines have changed; reload the page.",
  "原文不能空白，結束時間要大於開始時間。": "Original text is required and end must be later than start.", "原文不能空白。": "Original text is required.",
  "格式錯誤": "Bad format", "沒有選任何句子": "No lines selected", "時間範圍要在 60 秒以內，結束要大於開始。": "The range must be under 60 s and end after it starts.",
  "還沒設定 Gemini API key。": "No Gemini API key yet.", "找不到影片": "Video not found", "引擎錯誤": "Unknown engine",
  "框選範圍不正確，請重新框一次。": "Invalid box; draw it again.", "這筆畫面文字已經不存在": "This capture no longer exists",
  "Gemini API key 無效，請到設定重新貼上。": "Invalid Gemini API key; paste it again in Settings.",
  "這組 API key 找不到可用的 Gemini Flash 模型。": "No Gemini Flash model is available for this key.",
  "Gemini 沒有回應（逾時），稍後再試一次。": "Gemini timed out; try again later.",
  "Gemini 額度用完或伺服器忙碌（429）。免費額度每分鐘/每天有上限，稍後按「重試」即可接續。": "Gemini quota reached or server busy (429). Press Retry later to continue.",
  "Gemini 沒有聽到內容，可以把時間範圍拉寬再試。": "Gemini heard nothing; try a wider time range.",
  "Gemini 沒有回傳翻譯，請再試一次。": "Gemini returned no translation; try again.", "Gemini 在框起來的地方沒看到文字。": "Gemini found no text in the box.",
  "影片編號不正確": "Invalid video id", "這是正在進行中的直播，請等直播結束、有存檔後再處理。": "This stream is still live; wait until the archive is available.",
  "下載失敗，找不到影片檔。": "Download failed: no video file.", "連不到 Ollama。請確認 Ollama 有在執行，再按「重試」。": "Cannot reach Ollama. Make sure it is running, then press Retry.", "錯誤：連不到 Ollama。請確認 Ollama 有在執行，再按「重試」。": "Error: cannot reach Ollama. Make sure it is running, then press Retry.", "還沒安裝本機翻譯用的 Ollama：到 https://ollama.com 下載安裝後按「重試」。": "Ollama, needed for local translation, is not installed: get it from https://ollama.com, then press Retry.", "錯誤：還沒安裝本機翻譯用的 Ollama：到 https://ollama.com 下載安裝後按「重試」。": "Error: Ollama, needed for local translation, is not installed: get it from https://ollama.com, then press Retry.", "翻譯模型下載沒有完成。確認網路後按「重試」。": "The translation model did not finish downloading. Check the network, then press Retry.", "錯誤：翻譯模型下載沒有完成。確認網路後按「重試」。": "Error: the translation model did not finish downloading. Check the network, then press Retry.",
  "正在處理其他影片，等它跑完再試。": "Another video is processing; try again afterwards.",
  "這段聽不到可辨識的聲音，可以把時間範圍拉寬再試。": "No recognizable speech here; try a wider range.",
  "新舊資料夾不能互相包在一起，請選另一個資料夾。": "The old and new folders cannot contain each other.",
  "還有工作在進行中，做完再換資料夾。": "A task is running; change the folder afterwards.",
  "還有影片在排隊或處理中，跑完才能換資料夾。": "Videos are queued or processing; change the folder afterwards.",
  "擷取畫面失敗（這個檔案可能沒有影像，或框得太小）。": "Could not grab the frame (no picture, or the box is too small).",
  "框起來的地方認不出文字，可以框大一點，或改用 Google Gemini。": "No text recognized; draw a larger box or use Gemini.",
  "沒有得到翻譯結果": "No translation returned", "請輸入完整路徑，例如 E:\\影片字幕": "Enter a full path, e.g. E:\\Subtitles",
  "打不開資料夾選擇視窗，請直接把路徑貼到格子裡。": "Could not open the folder chooser; paste the path instead.",
  // user guide
  "播放控制": "Playback", "字幕與翻譯": "Lines & translation", "修改字幕": "Editing", "刪除多句": "Delete many", "片庫與設定": "Library & settings",
  "❚❚ 暫停": "❚❚ Pause", "▶ 繼續": "▶ Resume", "下一個主題": "Next topic", "右鍵": "Right-click",
  "按右上角「＋ 新增」。": "Press “＋ New” at the top right.", "貼上 YouTube 網址、本機檔案路徑，或選擇檔案。": "Paste a YouTube URL or file path, or choose a file.",
  "按「開始」。字幕會邊辨識邊出現；有原生日／英字幕時直接使用。": "Press Start. Lines appear as they are recognized; uploaded JA/EN subtitles are used directly.",
  "播放／暫停（預設空白鍵，或直接點影片）。": "Play / pause (Space by default, or click the video).", "快進、回放（預設鍵盤 → ←）。": "Skip forward or back (→ ← by default).", "按碼錶圖示選秒數：1、2、5、10 秒。": "The stopwatch icon picks 1, 2, 5 or 10 s.",
  "按倍速鈕，清單往上拉出。": "Press the speed button to open the list.", "可選 0.25～4 倍（預設 S 鍵切換 1× / 2×）。": "0.25× to 4× (S toggles 1× / 2× by default).",
  "「只播該句」亮著時，點字幕只播那一句；關掉就繼續往下播。": "With “This line only” on, a click plays just that line; off keeps playing.",
  "左鍵點一句字幕，影片跳到那裡播放，該句變亮。": "Click a line: the video jumps there and the line lights up.",
  "右鍵點那句，顯示或收起翻譯。": "Right-click it to show or hide the translation.",
  "「中／EN」切換翻成中文或英文；第一次切換會重新翻譯，之後可立即切回。": "“中 / EN” picks Chinese or English. The first switch translates; switching back is instant.",
  "「翻譯」按鈕一次打開所有翻譯，語音和畫面文字都適用。": "“Translate” shows every translation, in both tabs.",
  "滑鼠移到句子上按鉛筆（點左邊的時間也可以）。": "Hover a line and press the pencil (or click its time).",
  "原文、翻譯、起訖時間都能改；也能只對這句重新辨識或重翻。": "Change text, translation or timing, or redo just this line.",
  "按右上的勾選圖示。（只刪一句可直接按垃圾桶）": "Press the select icon. (For one line, use its trash button.)",
  "點字幕來勾選，可以選很多句。": "Click lines to tick them.", "按「刪除所選」。刪掉後無法復原。": "Press Delete selected. This cannot be undone.",
  "按影片右上角「擷取畫面文字」，影片會暫停。": "Press “Capture text” on the video; it pauses.", "在畫面上拖曳框住整行字，放開就自動辨識。": "Drag a box around the line; it is read on release.",
  "結果直接加到「畫面文字」。預設用本機辨識，可在設定改成 Google。": "It goes to On-screen text. Local by default; Gemini can be chosen in Settings.",
  "點畫面文字：跳到那一格、暫停，並標出當時框的位置。": "Click a capture: jumps to the frame, pauses and shows the box.",
  "先擷取畫面文字，再打開「畫面文字」清單。": "Capture the text first, then open the On-screen text list.", "按那一筆的 ⇄「取代語音文字」。": "Press ⇄ “Replace speech text” on that capture.",
  "選一種方法：直接點句子，或指定時間範圍。": "Pick a way: click a line, or give a time range.",
  "點要換掉的那一句，確認後就取代（時間不變）。": "Click the line and confirm; its timing is kept.",
  "片庫圖示列出處理過的影片，點一下切換，✕ 刪除。": "The library icon lists your videos: click to open, ✕ to delete.",
  "播放位置會記住，下次打開接著看。": "Playback position is remembered.",
  "右上齒輪是「設定」：選引擎、畫面辨識方式、貼 Gemini API key、指定存放資料夾。": "The gear opens Settings: language, engines, Gemini key, folders.",
  "影片語言：自動偵測": "Language: auto", "⛶ 擷取畫面文字": "⛶ Capture text", "已選 1 句": "1 selected",
  "重新辨識（本機 / Google）": "Redo (Local / Google)", "開始 4.50　結束 7.00": "Start 4.50　End 7.00",
  "方法一：去點選句子": "Option 1: click a line", "方法二：指定開始～結束時間": "Option 2: start–end time",
  "旅行の動画…　完成　🗑": "My video…　Done　✕", "設定（齒輪）": "Settings",
  "辨識＋翻譯引擎：本機 / Gemini": "Engine: Local / Gemini", "畫面文字擷取：本機 / Gemini": "Text reader: Local / Gemini",
  "影片／模型存放資料夾：瀏覽…": "Folders: Browse…",
};

EN["YouTube 暫時擋下了這個網路的讀取（要求確認不是機器人）。請隔一陣子再試；有開 VPN 先關掉。"] = "YouTube is refusing this connection for now (it asks to confirm you are not a bot). Try again later; turn off any VPN.";

EN["子母畫面：畫面縮成浮在最上層的小視窗"] = "Picture in picture: the picture in a small window that stays on top";
EN["左右拖曳調整比例，點兩下回到一半"] = "Drag to share the width differently; double-click for half and half";
EN["子母畫面開不起來。"] = "Picture in picture could not be opened.";
EN["直播存檔用的是 YouTube 播放器，不能開子母畫面。"] = "Stream archives use YouTube's player, which cannot do picture in picture.";
EN["現在沒有可以縮小的畫面。"] = "There is no picture to shrink right now.";
EN["準備畫面中…"] = "Preparing the picture…";
EN["畫面準備好了，再按一次子母畫面。"] = "The picture is ready: press picture in picture once more.";
EN["滑鼠移到下方，控制列才出現：播放、即時／同步、畫質、音量、子母畫面、懸浮字幕、全螢幕。中間的分隔線可以左右拖。"] = "Move the mouse to the bottom and the bar appears: play, live or synchronized, quality, volume, picture in picture, floating subtitles, full screen. The divider can be dragged.";
EN["按「懸浮字幕」圖示（字幕框）：多一個置頂的字幕框，主視窗維持原樣。"] = "Press the Floating subtitles icon (a subtitle box): a box that stays on top appears; the main window stays as it is.";

EN["子母畫面"] = "Picture in picture";
EN["關閉子母畫面"] = "Close picture in picture";

EN["字幕（按右鍵看中文）"] = "Subtitles (right-click for the translation)";

EN["畫面在子母畫面中"] = "The picture is in the small window";

const PATTERNS = [
  [/^延遲 (\d+) 秒$/, (m) => `${m[1]} s behind`],
  [/^［原生字幕］([\s\S]*)$/, (m) => "[Uploaded subs] " + m[1]],
  [/^［CC 太亂，改用辨識］([\s\S]*)$/, (m) => "[Messy CC, used speech] " + m[1]],
  [/^已選 (\d+) 句$/, (m) => `${m[1]} selected`],
  [/^有 (\d+) 句沒有翻譯$/, (m) => `${m[1]} line(s) have no translation`],
  [/^(錯誤：)?Ollama 讀不到翻譯模型（模型在 (.+?)）。.*$/, (m) => `${m[1] ? "Error: " : ""}Ollama cannot read the translation model (it is in ${m[2]}). Quit Ollama and reopen this app.`],
  [/^刪除所選的 (\d+) 句？刪掉後無法復原。$/, (m) => `Delete the ${m[1]} selected lines? This cannot be undone.`],
  [/^刪除「([\s\S]*)」？刪掉後無法復原。$/, (m) => `Delete “${m[1]}”? This cannot be undone.`],
  [/^刪除「([\s\S]*)」？\n（正在處理的會停止；下載的影片和字幕會從電腦刪除，無法復原。你原本的檔案不會動）$/, (m) => `Delete “${m[1]}”?\n(Processing stops; the downloaded video and subtitles are removed for good. Your own files are kept.)`],
  [/^用「([\s\S]*)」\n取代「([\s\S]*)」？$/, (m) => `Replace “${m[2]}”\nwith “${m[1]}”?`],
  [/^回放 (\d+) 秒$/, (m) => `Back ${m[1]} s`],
  [/^快進 (\d+) 秒$/, (m) => `Forward ${m[1]} s`],
  [/^(\d+) 秒$/, (m) => `${m[1]} s`],
  [/^會取代 (\d+) 句：$/, (m) => `Will replace ${m[1]} line(s):`],
  [/^已設定 (.*)（留空 = 不變更）$/, (m) => `Set: ${m[1]} (leave empty to keep)`],
  [/^Key 可以用！模型：(.*)$/, (m) => `The key works. Model: ${m[1]}`],
  [/^已搬到新資料夾。舊資料夾有 (\d+) 個.*$/, (m) => `Moved. ${m[1]} old folder(s) could not be removed; delete them later.`],
  [/^建立失敗：([\s\S]*)$/, (m) => "Could not create: " + tr(m[1])],
  [/^❌ ([\s\S]*)$/, (m) => "❌ " + tr(m[1])],
  [/^錯誤：([\s\S]*)$/, (m) => "Error: " + tr(m[1])],
  [/^前面還有 (\d+) 部影片在處理$/, (m) => `${m[1]} video(s) ahead in the queue`],
  [/^辨識語音中（(.*)）…$/, (m) => `Recognizing speech (${m[1]})…`],
  [/^辨識歌詞中（(.*)）…$/, (m) => `Recognizing lyrics (${m[1]})…`],
  [/^換成 (\d+)p…$/, (m) => `Changing to ${m[1]}p…`],
  [/^直播畫面讀取失敗（(.*)），請再試一次。$/, (m) => `Could not read the stream picture (${m[1]}). Try again.`],
  [/^換畫質失敗，影片維持原本的畫質。（(.*)）$/, (m) => `Could not change the quality; the video stays as it was. (${m[1]})`],
  [/^翻譯模型 (\S+) 還沒下載。$/, (m) => `The translation model ${m[1]} is not downloaded yet.`],
  [/^檢查有沒有夾雜其他語言…$/, () => "Checking for a second language…"],
  [/^下載翻譯模型 (\S+)…$/, (m) => `Downloading translation model ${m[1]}…`],
  [/^下載翻譯模型 (\S+)… (\d+%)$/, (m) => `Downloading translation model ${m[1]}… ${m[2]}`],
  [/^(錯誤：)?翻譯模型下載失敗：(.*)$/, (m) => `${m[1] ? "Error: " : ""}Could not download the translation model: ${m[2]}`],
  [/^翻譯中 (\d+\/\d+) 句（(.*?)）.*$/, (m) => `Translating ${m[1]} lines (${m[2]})`],
  [/^Gemini 校正＋翻譯中 (\d+\/\d+) 段（(.*)）$/, (m) => `Gemini correcting and translating ${m[1]} (${m[2]})`],
  [/^Gemini 翻譯中 (\d+\/\d+) 句（(.*)）$/, (m) => `Gemini translating ${m[1]} lines (${m[2]})`],
  [/^找不到檔案：(.*)$/, (m) => `File not found: ${m[1]}`],
  [/^無法連到 Gemini：([\s\S]*)$/, (m) => `Cannot reach Gemini: ${m[1]}`],
  [/^Gemini 拒絕請求：([\s\S]*)$/, (m) => `Gemini rejected the request: ${m[1]}`],
  [/^文字已擷取，但翻譯沒完成：([\s\S]*)$/, (m) => "Text captured, but not translated: " + tr(m[1])],
  [/^指定的資料夾無法使用（([\s\S]*)），暫時改用預設資料夾。$/, (m) => `The chosen folder is unavailable (${m[1]}); using the default for now.`],
  [/^這個資料夾不能寫入：([\s\S]*)$/, (m) => `Cannot write to this folder: ${m[1]}`],
  [/^新資料夾裡已經有同名的影片資料夾（(.*)），請換一個空的資料夾。$/, (m) => `The new folder already contains ${m[1]}; choose an empty folder.`],
  [/^搬移失敗，原本的影片沒有動：([\s\S]*)$/, (m) => `Move failed; your videos were not touched: ${m[1]}`],
];

function tr(text) {
  if (UI_LANG !== "en" || !text) return text;
  const s = String(text), key = s.trim();
  let out = EN[key];
  if (out === undefined) {
    for (const [re, fn] of PATTERNS) {
      const m = key.match(re);
      if (m) { out = fn(m); break; }
    }
  }
  return out === undefined ? s : s.replace(key, () => out);
}

if (UI_LANG === "en") {
  document.documentElement.lang = "en";
  // the user's own content: subtitles, translations, captured text, video titles, text boxes
  const OWN = ".line .orig, .line .zh:not(.pending), #chatResult.done, .libItem .t, #wordList li > :is(b, span, em), #recList li > b, #recText, textarea";
  const own = (el) => el && el.closest(OWN);
  const ATTRS = ["title", "placeholder", "aria-label"];
  const fix = (node) => {
    if (node.nodeType === 3) {
      if (own(node.parentElement)) return;
      const next = tr(node.nodeValue);
      if (next !== node.nodeValue) node.nodeValue = next;
    } else if (node.nodeType === 1 && node.tagName !== "SCRIPT") {
      for (const a of ATTRS) {
        const v = node.getAttribute(a);
        if (v && tr(v) !== v) node.setAttribute(a, tr(v));
      }
      node.childNodes.forEach(fix);
    }
  };
  fix(document.documentElement);
  new MutationObserver((changes) => {
    for (const c of changes) {
      if (c.type === "childList") c.addedNodes.forEach(fix);
      else fix(c.target);
    }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  for (const name of ["alert", "confirm"]) {
    const native = window[name].bind(window);
    window[name] = (message) => native(tr(message));
  }
}
