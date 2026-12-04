# 版本紀錄 / Changelog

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
