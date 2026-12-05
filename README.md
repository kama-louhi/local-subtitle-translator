# 影片字幕翻譯

**中文** | [English](README.en.md)

貼上 YouTube 網址或選擇影片檔，自動辨識**日文／英文**語音，翻譯成**繁體中文或英文**。左邊看影片、右邊看逐句字幕，適合邊看邊學日文。

📖 想看完整的操作方式、設定和常見問題：**[詳細說明](docs/GUIDE.md)**

## 功能
- 用自己的電腦辨識與翻譯，也可以選用 Google Gemini
- 假名／羅馬拼音、點一句跳到該處、單句播放、倍速
- 擷取畫面上的文字並翻譯
- 直播即時字幕，畫面可與字幕同步
- 懸浮字幕：放大時可拖動，也能只留一個置頂字幕框，或切成滑鼠可穿過的透明字幕
- 修改或刪除字幕
- 中文／English 介面、動畫操作手冊

## 下載與啟動
1. 按本頁綠色的 **Code → Download ZIP**，解壓縮
2. 雙擊 **`start.bat`**

第一次會自動安裝需要的東西，檔案很大（合計 10GB 以上），請耐心等候。過程中會詢問要不要安裝 Ollama（本機翻譯用，只用 Gemini 可以不裝）。完成後程式會自動開啟，之後一樣雙擊 `start.bat`。

需要 Windows 10 / 11，建議有 NVIDIA 顯示卡（6GB 以上），沒有的話辨識會慢很多。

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
- 僅供個人學習使用，請遵守各平台的服務條款與著作權法

## 遇到問題
| 狀況 | 處理方式 |
|---|---|
| Windows 顯示「已保護您的電腦」 | 確認來源後按「其他資訊 → 仍要執行」 |
| 安裝到一半失敗 | 檢查網路，雙擊 `setup.bat` 重裝 |
| YouTube 下載失敗 | 在程式資料夾執行 `.venv\Scripts\python.exe -m pip install -U yt-dlp` |

## 貢獻者
- [kama-louhi](https://github.com/kama-louhi)：發想、設計與測試
- Claude（Anthropic 的 AI 助理）：協助撰寫程式與文件

## 授權
[GPL-3.0](LICENSE)・[版本紀錄](docs/CHANGELOG.md)
