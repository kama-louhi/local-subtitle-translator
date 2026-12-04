# 影片字幕翻譯：詳細說明

**中文** | [English](GUIDE.en.md)　・　[回精簡說明](../README.md)

貼上 YouTube 網址或選擇影片檔，自動辨識**日文／英文**語音，翻譯成**繁體中文或英文**。
左邊看影片、右邊看逐句字幕，適合邊看邊學日文。可以完全在自己電腦上執行；想要更好的品質，也可以選用 Google Gemini。

> 僅供個人學習使用。下載與使用影片時，請遵守各平台的服務條款與著作權法。

## 功能
- **語音辨識**：faster-whisper（`large-v3-turbo`）；影片上傳者有提供日／英字幕時直接使用
- **翻譯**：本機 Ollama（qwen3）或 Google Gemini；繁體中文／英文可隨時切換，兩種版本都會保留
- **學日文**：假名或羅馬拼音標示、點一句跳到該處、只播該句或連續播放、0.25～4 倍速
- **畫面文字**：在畫面上框出字幕或標語，辨識並翻譯，也能拿來取代語音文字
- **修改字幕**：改原文、譯文、時間軸；單句重新辨識或重翻；刪除單句或多句
- **其他**：中文／English 介面、動畫操作手冊、片庫、可指定影片與模型的存放資料夾

## 系統需求
- Windows 10 / 11
- 建議 NVIDIA 顯示卡（顯示記憶體 6GB 以上）。沒有也能執行，但語音辨識改用 CPU，慢很多
- 硬碟空間：套件與模型合計約需 10GB 以上
- 網路：第一次安裝、下載模型、下載 YouTube 影片、使用 Gemini 時需要

## 安裝與啟動
1. 按本頁綠色的 **Code → Download ZIP**，解壓縮
2. 雙擊 **`start.bat`**

第一次會自動安裝：缺 Python 時用 winget 安裝、建立 `.venv` 並下載套件（檔案很大，需要一些時間）、詢問要不要安裝 [Ollama](https://ollama.com)（本機翻譯用）。裝完自動開啟 http://localhost:8765 ，之後同樣雙擊 `start.bat`。只想安裝、不啟動時用 `setup.bat`。

第一次處理影片還會下載模型（語音約 1.6GB，翻譯數 GB）。

## 基本用法
1. 右上「＋ 新增」→ 貼網址或選檔案 → 選影片語言和「翻譯成」→ 開始
2. 字幕邊辨識邊出現，接著翻譯，上方進度條顯示整體進度
3. 點字幕跳到該處播放；**右鍵**看那句的翻譯，或按「翻譯」全部顯示

| 動作 | 方式 |
|---|---|
| 播放／暫停 | 播放鍵、點影片、空白鍵 |
| 回放／快進 | 按鈕、← / →；碼錶圖示選 1、2、5、10 秒（預設 5） |
| 播放速度 | 倍速按鈕的清單；`S` 切換 1× / 2× |
| 靜音／全螢幕 | `M` / `F` |
| 只播該句／繼續播 | 下方按鈕切換 |
| 翻譯語言 | 右上「中／EN」 |
| 讀音 | 右上 假名／拼音／關（影片有日文時才出現） |
| 多句刪除、片庫、操作手冊、設定 | 右上的四個圖示 |

各功能的動畫教學在右上「操作手冊」。介面語言在「設定」切換。

### 畫面文字
按影片右上角「擷取畫面文字」→ 在畫面上拖曳框出文字，放開就辨識並加到「畫面文字」分頁。要取代語音文字時，按清單中那一筆的 ⇄，再點要換掉的句子或指定時間範圍。點一下會跳到那個畫面並標出框的範圍。預設用本機辨識，可在設定改成 Gemini。

### 修改字幕
滑鼠移到句子上按 ✎（或點左邊的時間）：改原文、譯文、起訖時間，或只對這句重新辨識／重翻（可選本機或 Gemini）。按「儲存」才套用。

## Gemini API key（選用）
1. 到 https://aistudio.google.com/apikey 按 **Create API key**
2. 程式右上角設定 → 貼上 → 儲存

免費額度有每分鐘與每天的上限，用完時會顯示錯誤，稍後按「重試」可以接續。價格：https://ai.google.dev/gemini-api/docs/pricing

## 隱私
- **只用本機**時，辨識和翻譯都在你的電腦上完成。
- **選用 Gemini** 時，影片的聲音、字幕文字，以及你框選的畫面會傳送給 Google。
- API key 存在 `data\settings.json`。**不要把 `data` 資料夾分享或上傳給別人。**

## 存放位置
在「設定 → 儲存位置」指定：
- **影片與字幕**：預設是程式資料夾的 `data\jobs\`，換資料夾時可以把現有影片一起搬過去
- **模型**：留空時用系統預設（或環境變數 `HF_HOME`、`OLLAMA_MODELS`）。指定後需要重新下載；翻譯模型的位置要先把 Ollama 完全結束、再重開本程式才會生效

## 常見問題
| 狀況 | 處理方式 |
|---|---|
| Windows 顯示「已保護您的電腦」 | 檔案來自網路時的提醒。確認來源後按「其他資訊 → 仍要執行」 |
| 安裝到一半失敗 | 多半是網路問題，再雙擊一次 `setup.bat` |
| 顯示「連不到 Ollama」 | 確認已安裝 Ollama，重新執行 `start.bat` |
| 辨識很慢 | 沒有用到 NVIDIA 顯示卡時會改用 CPU |
| 本機翻譯不夠通順 | 小型模型的限制；可以手動修改，或改用 Gemini |
| YouTube 下載失敗 | 網站改版時常發生，執行 `.venv\Scripts\python.exe -m pip install -U yt-dlp` 更新 |

## 已知限制
- 歌曲的辨識準確度比一般說話低。新增時「聲音類型」選「歌曲」（自動模式會依 YouTube 的音樂分類判斷）
- 只支援日文與英文影片
- 進行中的直播要等結束、有存檔後才能處理
- 本機影片檔內嵌的字幕不會讀取；YouTube 的自動產生字幕不會使用

## 開發者
打包成 exe（先執行過 `setup.bat`，在程式資料夾開啟 PowerShell）：
```
.venv\Scripts\python.exe -m pip install -r scripts\requirements-build.txt
.venv\Scripts\python.exe scripts\build.py
```
完成後執行 `dist\YTTranslator\YTTranslator.exe`（整個 `YTTranslator` 資料夾要放在一起），紀錄檔在 `data\app.log`。

環境變數：`WHISPER_MODEL`（預設 `large-v3-turbo`）、`OLLAMA_MODEL`（預設依顯示記憶體選 `qwen3:8b` 或 `qwen3:4b`）。

| 檔案 | 內容 |
|---|---|
| `app/app.py` | 本機網頁伺服器（FastAPI） |
| `app/pipeline.py` | 下載、語音辨識、本機翻譯 |
| `app/gemini.py` | Gemini 校正與翻譯 |
| `app/shots.py` | 畫面文字擷取（RapidOCR） |
| `app/storage.py`、`app/settings.py` | 存放資料夾與設定 |
| `app/progress.py` | 整體進度計算 |
| `app/desktop.py`、`scripts/build.py` | exe 視窗與打包 |
| `app/static/` | 介面（`i18n.js` 是英文對照） |

## 授權
本專案以 [GPL-3.0](../LICENSE) 授權（日文讀音使用的 pykakasi 是 GPL-3.0）。其他套件與模型依各自的授權。
版本紀錄見 [CHANGELOG.md](CHANGELOG.md)。
