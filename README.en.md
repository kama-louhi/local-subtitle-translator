# Video Subtitle Translator

[中文](README.md) | **English**

Paste a YouTube URL or pick a video file. The app transcribes **Japanese / English** speech and translates it into **Traditional Chinese or English**. Video on the left, line-by-line subtitles on the right, handy for learning Japanese while watching.

📖 Controls, settings and more troubleshooting: **[Full guide](docs/GUIDE.en.md)**

## Features
- Runs on your own computer, or optionally uses Google Gemini
- Kana / romaji readings, click a line to jump, single-line playback, playback speed
- Capture and translate text shown in the picture
- Subtitles for live streams, with an optional picture held back to match them
- Floating subtitles: draggable in full screen, or alone in an always-on-top frame that can turn see-through
- Edit or delete subtitles
- Chinese / English interface, animated user guide

## Download and run
1. Click **Code → Download ZIP** on this page and unzip it
2. Double-click **`start.bat`**

The first run installs what is needed. It is large (10 GB or more in total), so give it time. You will be asked whether to install Ollama (for local translation; skip it if you only use Gemini). The app then opens by itself. Use `start.bat` again next time.

Needs Windows 10 / 11. An NVIDIA GPU (6 GB or more) is recommended; without one, recognition is much slower.

The interface starts in Chinese: press the **gear icon**, then **介面語言 / Language → English**.

## Build an exe (optional)
Double-click `setup.bat` to finish installing, then open PowerShell in the app folder and run:
```
.venv\Scripts\python.exe -m pip install -r scripts\requirements-build.txt
```
```
.venv\Scripts\python.exe scripts\build.py
```
Then run `dist\YTTranslator\YTTranslator.exe`. Keep the whole `YTTranslator` folder together.

## Using Gemini (optional)
Create an API key in [Google AI Studio](https://aistudio.google.com/apikey) and paste it into the app's Settings. The free tier has limits.

## Good to know
- With Gemini, the video's audio, subtitle text and captured areas are sent to Google
- The API key is stored in the `data` folder. **Do not share that folder**
- Japanese and English only. Follow running streams in Live mode; to keep one in the library, add it after it ends
- For personal study only. Follow each platform's terms of service and copyright law

## Troubleshooting
| Problem | What to do |
|---|---|
| "Windows protected your PC" | Check the source, then More info → Run anyway |
| Installation stopped halfway | Check the network, then double-click `setup.bat` |
| YouTube download fails | In the app folder run `.venv\Scripts\python.exe -m pip install -U yt-dlp` |

## Contributors
- [kama-louhi](https://github.com/kama-louhi): idea, design and testing
- Claude (AI assistant by Anthropic): helped write the code and documentation

## License
[GPL-3.0](LICENSE) · [Changelog](docs/CHANGELOG.md)
