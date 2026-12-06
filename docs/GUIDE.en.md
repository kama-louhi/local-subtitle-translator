# Video Subtitle Translator: full guide

[中文](GUIDE.md) | **English**　·　[Back to the short readme](../README.md)

Paste a YouTube URL or pick a video file. The app transcribes **Japanese / English** speech and translates it into **Traditional Chinese or English**.
Video on the left, line-by-line subtitles on the right, handy for learning Japanese while watching. It can run entirely on your own computer, or use Google Gemini for better quality.

> For personal study only. Follow each platform's terms of service and copyright law when downloading and using videos.

## Features
- **Speech recognition**: faster-whisper (`large-v3-turbo`); uploader-provided JA/EN subtitles are used when available
- **Translation**: local Ollama (qwen3) or Google Gemini; switch between Traditional Chinese and English at any time, both versions are kept
- **For learners**: kana or romaji readings, click a line to jump, play one line or continue, 0.25–4× speed
- **On-screen text**: draw a box on the picture to read and translate captions or signs, or use it to replace a speech line
- **Editing**: change text, translation and timing; recognize or translate a single line again; delete one or many lines
- **Live**: subtitles while a stream runs, stream archives, chat with box-to-translate, floating subtitles
- **Also**: Chinese / English interface, animated user guide, video library, choosable storage folders

## Requirements
- Windows 10 / 11
- An NVIDIA GPU with 6 GB or more video memory is recommended. Without one, or if it cannot be used, the CPU takes over by itself: videos are much slower, and streams use a smaller speech model (about 0.5 GB, less accurate) to keep up. With AMD / Intel graphics or an older computer, Gemini can do the translating
- About 10 GB or more of disk space for packages and models
- Internet for installation, model and YouTube downloads, and Gemini

## Install and run
1. Click **Code → Download ZIP** on this page and unzip it
2. Double-click **`start.bat`**

The first run sets everything up: installs Python with winget if needed, creates `.venv` and downloads the packages (large, takes a while), and asks whether to install [Ollama](https://ollama.com) for local translation. The app then opens at http://localhost:8765 . Use `start.bat` again next time; `setup.bat` installs without starting.

Everyone gets the same package versions (listed in `constraints.txt`; only yt-dlp is always the newest). After copying a newer download over the old folder, `start.bat` notices a changed list and installs what is needed.

The first video also downloads the models (about 1.6 GB for speech, several GB for translation).

The interface starts in English. For Chinese, press the **gear icon**, then **介面語言 / Language → 中文**.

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
- **Models**: system default when empty (or `HF_HOME`, `OLLAMA_MODELS`). Models not there yet are downloaded into it; a translation model you already have elsewhere keeps being used

## Troubleshooting
| Problem | What to do |
|---|---|
| "Windows protected your PC" | Shown for downloaded files. Check the source, then More info → Run anyway |
| Installation stopped halfway | Usually the network; run `setup.bat` again |
| "Ollama is not installed" or "Cannot reach Ollama" | Install and run Ollama from https://ollama.com, then press Retry |
| Recognition is slow | No NVIDIA GPU in use, so the CPU is doing the work. With an NVIDIA card, update its driver first |
| Opens in the browser instead of its own window | Microsoft Edge WebView2 is missing; install it from Microsoft and reopen |
| Setup fails mentioning a long path | Move the folder somewhere shorter, such as `C:\yt-translator` |
| Local translation reads awkwardly | A limit of small models; edit the line or use Gemini |
| YouTube download fails | Often after site changes: `.venv\Scripts\python.exe -m pip install -U yt-dlp` |
| Some lines have no translation | Usually Ollama stopped mid-way. The count shows above the subtitles; press Translate them |
| Ollama cannot read the translation model | Quit Ollama and reopen the app |
| No Chat button on a stream | Only running YouTube streams have it; archives and other sites do not |
| No Box & translate in the chat | The web version does not have it; use the desktop program (exe) |

## Inserting lines
To add a missed line, pause there, press **+ Insert line** above the transcript, type the original and save (an empty translation is filled in), or use re-recognize to have that time range listened to.

## Live mode
Switch to **Live** in the top bar, paste the address of a running stream and press Start. The stream plays on the left, subtitles appear on the right. Queued videos wait until the live session stops, and nothing is saved to the library. A dropped connection is re-established automatically.

| Control | What it does |
|---|---|
| Bar underneath | Appears when the mouse moves to the bottom of the window, over the picture or the subtitles (stays while paused); the subtitles and chat move up with it: play / pause, live / synced, quality, volume, picture in picture, floating subtitles, full screen. The divider between picture and subtitles can be dragged (double-click: half and half). The stream keeps playing when you switch to Video |
| Stream archives | Paste a YouTube archive address (a stream that has only just ended works too); nothing is downloaded first. Subtitles appear about a minute and a half ahead of where you watch. Drag the timeline or click a line to jump |
| 本機 (Local) / Gemini | Translation engine; can be switched while following. With Gemini, Gemini listens again, corrects and translates (API key needed; a free key allows few requests a day and runs out quickly on a stream) |
| Local translation | Shown with Gemini (off by default): Gemini only listens and corrects the original; this computer translates |
| 假名 / 拼音 / 關 (kana / romaji / off) | Japanese readings; one setting shared with Video mode and floating subtitles |
| 彈幕 / Chat (top right of the picture) | Running YouTube or Twitch streams: the chat slides over the picture. Press Box & translate in it: the chat is held still, then drag over messages; the result also joins the subtitle list (desktop program only; archives have no chat). Signing in from the chat opens a window of its own; close it to go back |
| ✕ (top left of the picture) | Stop and close the stream |
| Records | Followed streams are saved as text files (data\\live-records): view, delete, open the folder |
| Auto-switch | Shown with Gemini: switch entirely to local when today's quota runs out. Per-minute limits are simply waited out |
| N s behind | How far the picture is behind the broadcast right now, updating live (when the stream carries time information) |
| Live / Synced | Live: newest picture, subtitles a few seconds later. Synced: the picture is held back far enough for the translation to appear as the words are spoken; adjusted as measured, about 15 s with local translation and 20–30 s with Gemini (shorter with Local translation on; the stream must carry time information) |
| Quality | Auto uses YouTube's player; a fixed quality uses the app's own player |
| Translation | Show all translations (off by default; or right-click a line) |
| Capture text | Freezes the current picture; draw a box to read and translate text |

### Chat and box-to-translate
1. While following a running YouTube or Twitch stream, press **彈幕 / Chat** at the top right of the picture; the chat slides over the picture, half see-through
2. To translate, press **Box & translate** in it: the chat is held still so it stops scrolling away
3. Drag over messages on the still picture and release. The result shows over the picture (click to close it) and joins the subtitle list. Esc cancels
4. To write in the chat, sign in from inside it: Google sign-in opens a separate **Login** window; close it to go back

Box-to-translate and the separate sign-in window need the desktop program (exe). Stream archives have no chat.

## Floating subtitles
- **Picture in picture**: the icon with a small box inside a big one puts the picture in a small window that stays on top (not for stream archives). In the desktop program it is a window of the app's own, without frame or address: drag the picture to move it and the bottom-right corner to resize; buttons appear under the mouse; a stream just says LIVE, a video can skip back and forward. The sound stays with the main window. While no floating subtitles are open, a 字 button shows the line over the picture: right-click for the translation, scroll for the size; a line nobody follows up goes away after a while. The window remembers where it was and how large. Meanwhile the main window does not show the picture a second time (it still plays there). The subtitle-box icon next to it opens floating subtitles.
- **Full screen** (F): the current line sits at the bottom of the picture. Right-click for the translation, scroll to change the size. While the floating window is open, no second copy is shown.
- **Subtitles only**: press the floating subtitles icon and a subtitle frame stays on top of everything. The main window stays as it is; minimize it yourself to listen while doing something else.
  - Drag the middle to move it, a side or corner to resize; hover for translation and close. Right-click also toggles the translation.
  - **Ctrl+Alt+S** makes it **see-through** (like a voice overlay): only the words show and the mouse passes through. Press again to get the frame back.
  - **Ctrl+Alt+T** toggles the translation, **Ctrl+Alt+X** closes. Exclusive full-screen games may cover it; use borderless window mode.
  - Floating subtitles opened on the live screen carry on, together with the stream, after you switch to Video.
  - The web version uses the browser's own small window.

## Shortcuts
Settings → Shortcuts changes the keys for play / pause, back, forward, speed, mute, full screen, and the three floating-subtitle keys above (those need Ctrl or Alt).

## Picture quality
Choose the highest quality when adding a video from a web address. Afterwards the quality button on the player bar changes it (the picture is downloaded again; subtitles stay).

## Your words
**Words** (top right) keeps names and terms, like teaching an input method: the **word** (required), its **reading** (kana or romaji, guessed for you) and a **translation** (optional).
Recognition, furigana, the local translator and Gemini follow the list. It takes effect on saving: later recognition and translation follow it, readings on existing subtitles update at once, and for words with a translation the matching lines of the current video / stream are re-translated locally (hand-edited lines stay; an old translation is kept unless the new one uses the word). It is a hint to the models, not a guarantee.

## Gemini quota
A notice says when your Gemini quota is used up. With **Switch to local automatically when Gemini quota runs out** on (the default, in Settings), processing carries on locally.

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
| `app/live.py`, `app/records.py` | Live mode and stream records |
| `app/floating.py`, `app/overlay.py` | Floating subtitles |
| `app/words.py` | Your words |
| `app/storage.py`, `app/settings.py` | Folders and settings |
| `app/progress.py` | Overall progress |
| `app/desktop.py`, `scripts/build.py` | exe window and packaging |
| `app/static/` | Interface (`i18n.js` holds the English strings) |

## License
[GPL-3.0](../LICENSE) (pykakasi, used for Japanese readings, is GPL-3.0). Other packages and models keep their own licenses.
See [CHANGELOG.md](CHANGELOG.md) for versions.
