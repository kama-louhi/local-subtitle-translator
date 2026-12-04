# Video Subtitle Translator: full guide

[中文](GUIDE.md) | **English**　·　[Back to the short readme](../README.en.md)

Paste a YouTube URL or pick a video file. The app transcribes **Japanese / English** speech and translates it into **Traditional Chinese or English**.
Video on the left, line-by-line subtitles on the right, handy for learning Japanese while watching. It can run entirely on your own computer, or use Google Gemini for better quality.

> For personal study only. Follow each platform's terms of service and copyright law when downloading and using videos.

## Features
- **Speech recognition**: faster-whisper (`large-v3-turbo`); uploader-provided JA/EN subtitles are used when available
- **Translation**: local Ollama (qwen3) or Google Gemini; switch between Traditional Chinese and English at any time, both versions are kept
- **For learners**: kana or romaji readings, click a line to jump, play one line or continue, 0.25–4× speed
- **On-screen text**: draw a box on the picture to read and translate captions or signs, or use it to replace a speech line
- **Editing**: change text, translation and timing; recognize or translate a single line again; delete one or many lines
- **Also**: Chinese / English interface, animated user guide, video library, choosable storage folders

## Requirements
- Windows 10 / 11
- An NVIDIA GPU with 6 GB or more video memory is recommended. Without one, speech recognition runs on the CPU and is much slower
- About 10 GB or more of disk space for packages and models
- Internet for installation, model and YouTube downloads, and Gemini

## Install and run
1. Click **Code → Download ZIP** on this page and unzip it
2. Double-click **`start.bat`**

The first run sets everything up: installs Python with winget if needed, creates `.venv` and downloads the packages (large, takes a while), and asks whether to install [Ollama](https://ollama.com) for local translation. The app then opens at http://localhost:8765 . Use `start.bat` again next time; `setup.bat` installs without starting.

The first video also downloads the models (about 1.6 GB for speech, several GB for translation).

The interface starts in Chinese: press the **gear icon**, then **介面語言 / Language → English**.

## Usage
1. **＋ New** → paste a URL or choose a file → pick the video language and "Translate into" → Start
2. Lines appear while they are recognized, then get translated; one progress bar shows the whole job
3. Click a line to play from there; **right-click** it for its translation, or press **Translate** to show all

| Action | How |
|---|---|
| Play / pause | Play button, click the video, Space |
| Back / forward | Buttons, ← / →; the stopwatch icon picks 1, 2, 5 or 10 s (default 5) |
| Playback speed | Speed button list; `S` toggles 1× / 2× |
| Mute / full screen | `M` / `F` |
| One line / keep playing | Button at the bottom |
| Translation language | **中 / EN** at the top right |
| Readings | Kana / Romaji / Off (only shown for Japanese) |
| Delete many, library, guide, settings | The four icons at the top right |

### On-screen text
Press **Capture text** at the top right of the video and drag a box around the text; on release it is read and added to **On-screen text**. To replace a speech line with it, press ⇄ on that capture, then click the line or give a time range. Clicking a capture jumps to that frame and shows the box. Reading is local by default; Gemini can be chosen in Settings.

### Editing
Hover a line and press ✎ (or click its time) to change the text, translation or timing, or to redo just that line (local or Gemini). Nothing changes until you press **Save**.

## Gemini API key (optional)
1. Go to https://aistudio.google.com/apikey and press **Create API key**
2. In the app open Settings, paste it, press Save

The free tier has per-minute and daily limits; when they run out an error is shown and **Retry** continues later. Pricing: https://ai.google.dev/gemini-api/docs/pricing

## Privacy
- In **local** mode, recognition and translation happen on your computer.
- With **Gemini**, the audio, subtitle text and any area you capture are sent to Google.
- The API key is stored in `data\settings.json`. **Never share or upload the `data` folder.**

## Storage folders
Under **Settings → Storage folders**:
- **Videos and subtitles**: `data\jobs\` by default; existing videos can be moved along
- **Models**: system default when empty (or `HF_HOME`, `OLLAMA_MODELS`). A new folder means downloading again; for the translation model, quit Ollama completely and restart the app

## Troubleshooting
| Problem | What to do |
|---|---|
| "Windows protected your PC" | Shown for downloaded files. Check the source, then More info → Run anyway |
| Installation stopped halfway | Usually the network; run `setup.bat` again |
| "Cannot reach Ollama" | Make sure Ollama is installed and run `start.bat` again |
| Recognition is slow | No NVIDIA GPU in use, so the CPU is doing the work |
| Local translation reads awkwardly | A limit of small models; edit the line or use Gemini |
| YouTube download fails | Often after site changes: `.venv\Scripts\python.exe -m pip install -U yt-dlp` |

## Inserting lines
To add a missed line, pause there, press **+ Insert line** above the transcript, type the original and save (an empty translation is filled in), or use re-recognize to have that time range listened to.

## Known limits
- Mixed Japanese/English is only separated at pauses, for stretches of about a second or more; single English words inside a sentence and English in songs are not detected separately
- Uploaded subtitles with heavy effects that cannot be tidied up are replaced by speech recognition; the title then shows **Messy CC, used speech**
- Songs are recognized less accurately than speech. Choose **Audio type → Song** when adding (Auto follows YouTube's Music category)
- Japanese and English videos only
- Live streams must have ended and have an archive
- Subtitles embedded in local files are not read; YouTube auto captions are not used

## For developers
Build the exe (after running `setup.bat`, in PowerShell in the app folder):
```
.venv\Scripts\python.exe -m pip install -r scripts\requirements-build.txt
.venv\Scripts\python.exe scripts\build.py
```
Then run `dist\YTTranslator\YTTranslator.exe` (keep the whole folder together). Log: `data\app.log`.

Environment variables: `WHISPER_MODEL` (default `large-v3-turbo`), `OLLAMA_MODEL` (default `qwen3:8b` or `qwen3:4b` depending on video memory).

| File | Content |
|---|---|
| `app/app.py` | Local web server (FastAPI) |
| `app/pipeline.py` | Download, speech recognition, local translation |
| `app/gemini.py` | Gemini correction and translation |
| `app/shots.py` | On-screen text capture (RapidOCR) |
| `app/storage.py`, `app/settings.py` | Folders and settings |
| `app/progress.py` | Overall progress |
| `app/desktop.py`, `scripts/build.py` | exe window and packaging |
| `app/static/` | Interface (`i18n.js` holds the English strings) |

## License
[GPL-3.0](../LICENSE) (pykakasi, used for Japanese readings, is GPL-3.0). Other packages and models keep their own licenses.
See [CHANGELOG.md](CHANGELOG.md) for versions.
