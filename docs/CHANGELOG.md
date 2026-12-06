# 版本紀錄 / Changelog

## 1.1.9（2026-12-06）
- 第一次開啟時介面是英文，可在「設定」換成中文；README 以英文為主，中文版改名為 README.zh-TW.md
  *The interface starts in English (Chinese is one click away in Settings); the README is English first, the Chinese one is README.zh-TW.md*
- README 加上實際操作截圖
  *The README shows the real program*

## 1.1.8（2026-12-06）
- 顯示卡記憶體少用約 0.8GB、記憶體少用約 1.2GB：語音辨識和翻譯改用較省的格式，翻譯程式不再保留舊紀錄快取
  *About 0.8 GB less graphics memory and 1.2 GB less RAM: leaner number formats for recognition and translation, and no cache of old requests*
- 直播停止後馬上釋放翻譯模型占用的顯示卡記憶體
  *Stopping a stream gives the translation model's graphics memory back at once*
- 直播用 Gemini 翻譯（沒開「本機翻譯」）時，本機翻譯模型要用到才載入，省約 3GB
  *Streaming with Gemini translation, the local model is only loaded if it is needed: about 3 GB less*
- 開著子母畫面時，主畫面不再重複顯示畫面
  *While the picture is in the small window, the main window no longer shows it too*

## 1.1.7（2026-12-06）
- 直播和直播存檔更省資源：字幕沒有變化就不重傳，紀錄檔沒有新內容就不重寫
  *Streams and archives take less of the computer: unchanged subtitles are not sent again, and the record is only written when there is something new*

## 1.1.6（2026-12-05）
- 新增「子母畫面」按鈕；懸浮字幕換成字幕框圖示
  *A picture-in-picture button; floating subtitles got a subtitle icon of their own*
- 直播的子母畫面只顯示 LIVE，沒有進度條拖動和快轉倒退
  *Live picture in picture just says LIVE: no timeline to drag, no skip buttons*
- 桌面程式的子母畫面改用自己的無邊框置頂小視窗，上面不再顯示網址
  *In the desktop program picture in picture is a frameless window of the app's own, with no address on it*
- 子母畫面可以開字幕：按「字」顯示，右鍵看中文，滾輪調大小
  *Subtitles in the small window: the 字 button, right-click for the translation, scroll for the size*
- 子母畫面記住位置和大小；畫質配合視窗大小以少占資源；長字幕自動縮小、安靜時自動收起
  *The small window remembers its place and size, sends no more picture than it shows, shrinks long lines and takes old ones off*
- 直播畫面和字幕中間的分隔線可以左右拖，調整比例
  *The divider between the live picture and the subtitles can be dragged*
- 滑鼠移到字幕那邊的下方，控制列也會出現
  *The live bar also appears when the mouse goes to the bottom of the subtitle side*

## 1.1.5（2026-12-05）
- Twitch 直播也有「彈幕」（Twitch 官方聊天室）
  *Twitch streams have the chat too (Twitch's own chat box)*
- YouTube 暫時拒絕讀取時，顯示看得懂的說明
  *A plain explanation when YouTube refuses the connection for the time being*
- 過濾語音辨識在音樂或雜音時自己編出的字句（例如「作詞・作曲・編曲 初音ミク」）
  *Credit lines that recognition invents over music or noise (such as 「作詞・作曲・編曲 初音ミク」) are filtered out*
- 常用詞不再那麼容易冒出來：辨識到常用詞時會不帶提示再聽一次，聽起來對不上就不採用
  *Listed words no longer pop up so readily: a line with one is heard again without the hint, and is only believed if both hearings sound alike*

## 1.1.4（2026-12-05）
- 直播下方的控制列平常隱藏，滑鼠移到畫面下方才出現（暫停時保持顯示）；出現時字幕清單和彈幕跟著往上移，不會被擋住
  *The live control bar stays out of the way until the mouse moves to the bottom of the picture (kept while paused); the subtitle list and the chat move up with it so nothing hides behind it*
- 放大時的字幕固定在畫面下方；開著懸浮字幕視窗時不再重複出現一份
  *Full-screen subtitles are fixed at the bottom; no second copy while the floating window is open*
- 修正高畫質直播容易卡頓：播放前先備好一段畫面
  *Fixed stutter on high quality streams: the player now gets a reserve of picture*
- 從 GitHub 下載安裝：套件版本固定為實際測試過的組合，清單更新時自動補裝，裝完會檢查能否載入
  *Installing from GitHub: package versions are pinned to the tested set, a changed list is installed automatically, and loading is checked afterwards*
- 讓不同電腦都能跑：顯示卡用不起來（缺元件、舊卡、記憶體不足）自動換方式或改用 CPU；沒有顯示卡時直播改用小模型；缺 WebView2 改開瀏覽器；連接埠被占用自動換一個；搬來的舊環境自動重建；缺 Visual C++ 時協助安裝
  *Runs on more computers: an unusable graphics card (missing library, old card, short of memory) leads to another setting or the CPU; streams use a small model without a card; without WebView2 the browser opens; a taken port is replaced; a copied environment is rebuilt; help with a missing Visual C++ runtime*
- 直播畫面即時顯示落後直播幾秒
  *The live screen shows how many seconds the picture is behind, updating live*
- 同步畫面的延遲依實測自動調整，讓翻譯跟講話同時出現（原本固定約 20～25 秒）
  *The synchronized picture's delay now follows how long translations are measured to take, so they are there in time (it was a fixed 20–25 s)*
- 直播的「翻譯」按鈕移到假名／拼音切換旁邊
  *The live screen's Translation button moved next to the reading switch*
- 開關懸浮字幕不再動主視窗：不自動縮小，關掉後也不改變大小或把縮小的程式叫出來
  *Opening or closing the floating subtitles leaves the main window alone: no auto-minimize, no resizing, no popping up*
- 懸浮字幕框拿掉播放／暫停按鈕，只留翻譯和關閉
  *The floating subtitle frame lost its play / pause button: translation and close remain*
- 直播的假名／拼音切換在字幕出現前就顯示（英文直播才收起）
  *The live reading switch is there before the first line (hidden only for English streams)*

## 1.1.3（2026-12-05）
- 直播字幕上方新增「假名／拼音／關」，不用切回影片模式
  *The reading switch (kana / romaji / off) is now on the live screen too*
- 直播畫面右上新增「彈幕」：YouTube 聊天室半透明滑出蓋在畫面上；桌面程式可按「框選翻譯」，彈幕定格後框住留言翻譯
  *New Chat button on the live screen: YouTube's chat slides in over the picture; in the desktop program, box messages to translate them*
- 操作手冊的直播、懸浮字幕動畫改成對應的畫面，修正游標指錯位置
  *The manual's live and floating subtitle animations now show the right screens and point at the right things*
- 視窗名稱改為英文「Subtitle Translator」，登入視窗叫「Login」
  *Window names are now in English: Subtitle Translator, and Login for the sign-in window*
- 聊天室的 Google 登入改在獨立視窗開啟，關掉就回到程式（原本整個畫面跳走、沒有返回）
  *Google sign-in from the chat opens in its own window; close it to come back (before, the whole window left with no way back)*

## 1.1.2（2026-12-05）
- 修正翻譯途中 Ollama 停掉時，剩下的句子留空卻標成「完成」：現在會先重新啟動 Ollama，不行就停在錯誤並可「重試」接續
  *Fixed lines left empty, with the video marked done, when Ollama stopped mid-translation: it is restarted, else the job stops with Retry*
- 有句子沒翻到的影片會顯示句數和「補翻」鈕
  *Videos with untranslated lines show how many, with a button to translate just those*
- 執行中的 Ollama 看的是別的模型資料夾時，程式會另外啟動一個讀得到模型的服務，不用改任何 Ollama 設定，也不重複下載
  *When the running Ollama looks in another model folder, the app starts its own server that reads the models: no Ollama settings to change, nothing downloaded twice*
- 第一次使用更順：直播也會自動下載翻譯模型並顯示進度；沒裝 Ollama 或下載失敗時直接說明；「儲存位置」選的模型資料夾不用先結束 Ollama 就生效
  *Easier first run: live mode downloads the translation model itself, with progress; a missing Ollama or failed download says so; the chosen model folder works without quitting Ollama*
- 直播在建議的模型沒裝時改用已裝的另一個
  *Live falls back to the other installed model size*

## 1.1.1（2026-12-05）
- 直播啟動和第一句字幕出現前，顯示載入中的動畫和目前步驟
  *A loading ring and the current step are shown while a stream starts, until the first subtitle appears*
- 影片和直播畫面左上角新增 ✕：直接關閉（影片仍在片庫）
  *New close button on the video and live pictures (the video stays in the library)*
- 直播紀錄自動存檔：右上「紀錄」可查看、刪除、開啟資料夾
  *Followed streams are saved as text records; view, delete or open the folder from Records*
- 常用詞存檔後立即套用到現有字幕：讀音馬上更新；有填翻譯的詞會用本機重翻目前影片／直播的相關句子（手動改過的句子不動）
  *Saved words apply at once: readings update, and lines of the current video / stream are re-translated locally where a word has a translation (hand-edited lines stay)*
- 右上角新增「常用詞」：像輸入法造詞一樣記下名字和術語（原文、讀音、翻譯），辨識、假名、本機翻譯和 Gemini 都會參考
  *New Words list (top right): names and terms with reading and translation, followed by recognition, furigana and both translators*
- 修正設定視窗「快捷鍵／儲存位置」兩列擠在一起
  *Fixed the Shortcuts / Storage rows in Settings sitting on top of each other*
- 修正 Gemini 的用量判斷：每分鐘的限制不再被當成「用完」，等一下會自己補上翻譯；只有今天的額度真的用完才改用本機
  *Fixed Gemini limit handling: a per-minute limit is waited out and caught up; only a used-up daily quota switches to local*
- 沒翻到的句子，改用本機或打開「用完改本機」後會補翻
  *Lines left untranslated are filled in after switching to local*
- 直播途中可以換辨識語言和翻譯語言
  *Languages can be changed while following a stream*
- 漂浮字幕的直播句子還沒翻譯時會顯示狀態，右鍵不再像沒反應
  *Floating live subtitles say when a line has no translation yet, so right-click visibly works*
- 直播選 Gemini 時多了「本機翻譯」開關：Gemini 只聽原文，翻譯由本機做
  *New Local translation switch for Gemini on the Live screen: Gemini writes down the original, this computer translates*
- 修正 Gemini 恢復可用後（例如剛開通付費）仍顯示用完：按 Gemini、開始直播、儲存設定或「重試」都會馬上重新詢問
  *Fixed "quota used up" lingering after Gemini is available again (e.g. billing just enabled): pressing Gemini, starting a stream, saving settings or Retry asks again at once*
- 「用完改本機」改成開關樣式
  *"Switch to local when used up" is now an on / off switch*

## 1.1.0（2026-12-05）
- 新增「直播」模式（最上排切換）：邊看直播邊出現辨識與翻譯字幕
  *New Live mode (top bar): subtitles and translation while watching a stream*
- 直播可選本機或 Gemini（進行中也能切換）、即時畫面或同步畫面、畫質；可調音量、擷取畫面文字；翻譯預設收起
  *Live: local or Gemini (switchable while following), live or synced picture, quality; volume, text capture; translations hidden by default*
- 直播選 Gemini 時先顯示本機翻譯，Gemini 回覆後換成修正版；請求間隔拉長以節省額度
  *Live with Gemini shows the local translation first and replaces it when Gemini answers; fewer requests to save quota*
- 全螢幕時字幕浮在畫面上可拖動；另可只留置頂字幕框（拉邊框調大小，快捷鍵切成穿透字幕）
  *Full screen shows a draggable subtitle box; or keep only subtitles on top (see-through overlay or small window)*
- 直播畫面下方改為全寬控制列，並加上操作手冊與設定按鈕；切到影片時直播繼續播放
- 快捷鍵可在設定自訂
- 直播畫面可直接看 YouTube 直播存檔（剛結束的直播也行）：不用先下載，字幕邊看邊產生
  *Stream archives, including streams that have only just ended, play on the Live screen without downloading first*
- 影片可選畫質，之後也能換
  *Choose a video's picture quality, and change it later*
- Gemini 用量用完會提示，並可自動改用本機
  *A notice when the Gemini quota runs out, with optional automatic switch to local*
- 切換按鈕加上滑動動畫
  *Sliding animation on switches*
- 在影片模式貼直播網址會馬上提示，不再下載到直播結束
  *A live address in video mode is rejected at once instead of downloading until the stream ends*
- 跟看直播時排隊的影片會說明原因，也可以直接刪除
  *Videos queued while a stream is being followed say why they are waiting, and can be deleted*
- 修正「ご飯食べる」的假名標成「はんしょく」
  *Fixed the reading of ご飯食べる*
- 修正連續儲存設定時可能互相覆蓋
  *Fixed settings saved at the same moment overwriting each other*

## 1.0.6（2026-12-05）
- 修正小視窗時右上角按鈕被擠扁、底部全螢幕按鈕被切掉
  *Fixed squashed switches and a cut-off full-screen button in small windows*
- 可以自己插入一句字幕（字幕清單上方的「＋ 插入一句」，從目前播放位置開始）
  *Insert your own subtitle lines (+ Insert line above the transcript; starts at the current time)*

## 1.0.5（2026-12-04）
- 歌曲只辨識出少少幾句的問題：新增「聲音類型」（自動／說話／歌曲）
  *Songs losing most lines: new audio type option (Auto / Speech / Song)*
- 修正卡拉OK特效的原生字幕被拆成上千行
  *Fixed karaoke-style uploader subtitles turning into thousands of lines*
- 逐字長出的字幕會合併；整理後仍然太亂就自動改用語音辨識
  *Character-by-character captions are merged; tracks that stay unreadable fall back to speech recognition*
- 影片裡日文、英文混著講時分段辨識，不再整段漏掉
  *Videos mixing Japanese and English are recognized section by section instead of losing one language*
- 記住音量、靜音、播放速度和「有原生字幕就直接用」
  *Volume, mute, playback speed and the uploaded-subtitles choice are remembered*

## 1.0.4（2026-12-04）
- 處理中或排隊中的影片可以直接刪除，會停止處理並清掉檔案
  *Videos being processed or queued can be deleted: processing stops and files are removed*
- 修正刪除後影片又出現、或排隊卡住的問題
  *Fixed deleted videos reappearing and the queue stalling*

## 1.0.3（2026-12-04）
- 修改字幕的視窗重新排版
  *Tidier subtitle edit dialogs*

## 1.0.2（2026-12-04）
- 修正快進／回放按鈕與 ← → 鍵沒有反應
  *Fixed the skip buttons and ← → keys doing nothing*
- 可選快進／回放秒數：1、2、5、10 秒
  *Choose the skip length: 1, 2, 5 or 10 s*

## 1.0.1（2026-12-04）
- 擷取畫面文字：框完放開就直接加到「畫面文字」；要取代語音文字改按清單裡的 ⇄
  *Capture text: the box goes straight to On-screen text; use ⇄ in the list to replace a speech line*
- 檔案分類到 `app/`、`scripts/`、`docs/`
  *Files organized into `app/`, `scripts/` and `docs/`*

## 1.0.0（2026-12-04）
第一個公開版本。 / First public release.

- YouTube 網址或本機影片 → 日文／英文語音辨識 → 繁體中文或英文翻譯
  *YouTube URL or local video → Japanese / English recognition → Traditional Chinese or English*
- 本機（faster-whisper + Ollama）與 Google Gemini 兩種引擎
  *Local (faster-whisper + Ollama) and Google Gemini engines*
- 逐句字幕、假名／羅馬拼音、單句播放、倍速播放
  *Line-by-line subtitles, kana / romaji, single-line playback, speed control*
- 畫面文字擷取、取代語音文字、單句修改與刪除
  *On-screen text capture, replacing speech lines, editing and deleting*
- 中文／English 介面、動畫操作手冊、可指定存放資料夾
  *Chinese / English interface, animated guide, choosable folders*
- 雙擊 `start.bat` 自動安裝環境
  *Double-click `start.bat` to set everything up*
