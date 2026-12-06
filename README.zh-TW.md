# 影片字幕本機翻譯

[English](README.md) | **中文**

貼上 YouTube 網址或選擇影片檔，**在自己的電腦上**辨識**日文／英文**語音，翻譯成**繁體中文或英文**（也可以改用 Google Gemini）。左邊看影片、右邊看逐句字幕，適合邊看邊學日文。

📖 想看完整的操作方式、設定和常見問題：**[詳細說明](docs/GUIDE.md)**

![主畫面：左邊影片，右邊逐句字幕，有假名讀音和中文翻譯](docs/img/main-zh.png)
<sub>示範影片用電腦合成語音製作，辨識與翻譯是程式的實際結果。</sub>

## 功能
- 用自己的電腦辨識與翻譯，也可以選用 Google Gemini
- 假名／羅馬拼音、點一句跳到該處、單句播放、倍速
- 擷取畫面上的文字並翻譯
- YouTube、Twitch 直播即時字幕，畫面可與字幕同步；彈幕可滑出蓋在畫面上，框選就能翻譯（框選限桌面程式）
- 子母畫面：畫面縮成置頂小視窗，也能在上面開字幕
- 懸浮字幕：只留一個可拖動的置頂字幕框，或切成滑鼠可穿過的透明字幕；放大時字幕固定在畫面下方
- 修改或刪除字幕
- 中文／English 介面、動畫操作手冊

## 下載與啟動
1. 按本頁綠色的 **Code → Download ZIP**，解壓縮
2. 雙擊 **`start.bat`**

第一次會自動安裝需要的東西，檔案很大（合計 10GB 以上），請耐心等候。過程中會詢問要不要安裝 Ollama（本機翻譯用，只用 Gemini 可以不裝）。完成後程式會自動開啟，之後一樣雙擊 `start.bat`。

需要 Windows 10 / 11，建議有 NVIDIA 顯示卡（6GB 以上），沒有的話辨識會慢很多。

程式第一次開啟是英文介面：按**齒輪圖示 → 介面語言 / Language → 中文**即可換成中文。

## 做成 exe（選用）
先雙擊 `setup.bat` 完成安裝，再於程式資料夾開啟 PowerShell，依序執行：
```
.venv\Scripts\python.exe -m pip install -r scripts\requirements-build.txt
```
```
.venv\Scripts\python.exe scripts\build.py
```
完成後執行 `dist\YTTranslator\YTTranslator.exe`。整個 `YTTranslator` 資料夾要放在一起。

## 使用 Gemini（選用）
到 [Google AI Studio](https://aistudio.google.com/apikey) 建立 API key，貼到程式的「設定」。免費額度有上限。

## 注意事項
- 使用 Gemini 時，影片聲音、字幕文字和框選的畫面會傳送給 Google
- API key 存在 `data` 資料夾，**不要把這個資料夾分享給別人**
- 只支援日文與英文；直播用「直播」模式跟看，要存成片庫影片得等直播結束

## 免責聲明
- 本程式僅供個人學習與研究，是個人作品，與 YouTube、Google 及其他平台沒有任何關係，也未獲其認可
- 影片、聲音和字幕的著作權屬於原作者。下載與使用前請遵守各平台的服務條款與著作權法；未經授權請勿散布或用於營利
- 辨識與翻譯由 AI 自動產生，可能有錯漏，請勿用於醫療、法律等需要正確無誤的場合
- 使用 Gemini 需自備 API key，並遵守 Google 的條款；金鑰保管、用量與可能的費用由使用者自行負責
- 本程式按「現狀」提供，不附任何擔保；因使用本程式造成的資料遺失、帳號限制或其他損失，由使用者自行承擔（詳見 [GPL-3.0](LICENSE) 第 15、16 條）
- 使用到的模型與工具（Whisper、Qwen、yt-dlp、FFmpeg 等）各有自己的授權條款

## 遇到問題
| 狀況 | 處理方式 |
|---|---|
| Windows 顯示「已保護您的電腦」 | 確認來源後按「其他資訊 → 仍要執行」 |
| 安裝到一半失敗 | 檢查網路，雙擊 `setup.bat` 重裝 |
| 顯示卡記憶體不夠（例如邊玩遊戲） | 翻譯改用 Gemini 並關掉「本機翻譯」，可少約 3GB |
| YouTube 下載失敗 | 在程式資料夾執行 `.venv\Scripts\python.exe -m pip install -U yt-dlp` |

## 貢獻者
- [kama-louhi](https://github.com/kama-louhi)：發想、設計與測試
- Claude（Anthropic 的 AI 助理）：協助撰寫程式與文件

## 授權
[GPL-3.0](LICENSE)・[版本紀錄](docs/CHANGELOG.md)
