# NovaDesk Parrot · Voice Research Desk
**Independent preview 0.3.0 — English / Español**

An independent native Linux desktop assistant inspired by NovaDesk. It does not
depend on Omarchy, the original NovaDesk server, personal chat history, or its keys.
It does not connect to brokerage accounts, place orders, or offer trading advice.

## 🤖 Install with AI — one OpenCode prompt

Copy the entire block below using GitHub’s copy button, open OpenCode on your Parrot PC, then paste it as **one prompt**.

```text
Install NovaDesk Parrot on this Parrot OS / Debian-based KDE computer using the official public repository https://github.com/hanyxd/NovaDesk-Parrot.

1. Check OS, architecture, free disk space, Python version, Python Tk/venv packages, PortAudio and audio playback availability. Do not modify any existing NovaDesk installation or unrelated files.
2. Verify the public repository hanyxd/NovaDesk-Parrot is reachable. GitHub login is not required for a public release download. If the repository is unavailable, stop and explain the issue. Never ask me to paste tokens or API keys into OpenCode, chat, logs, or shell commands.
3. Read the repository README and latest release notes. Prefer the latest versioned .deb release asset named NovaDesk-Parrot_*_all.deb. Verify the repository, release tag, file name and download size; inspect the package metadata. If it is unavailable, clone the repo to a new folder and follow its documented installation instructions instead.
4. Install only the required standard distro dependencies and the verified NovaDesk Parrot package. Show the precise sudo/apt operations and request my approval before privileged changes. Do not disable security, install unrelated software, or overwrite any existing app.
5. Launch NovaDesk Parrot from the KDE application menu. Use the graphical first-time setup; choose "Install with voice / Instalar con voz" only after I approve the official Whisper and Piper model downloads. Keep microphone and hands-free listening OFF until I explicitly activate them.
6. Check that the app opens, that English and Spanish are available, and that a public weather/news request works. Do not access a microphone or play audio without my permission. Tell me if live voice on this computer still needs a test.
7. Show me Settings → provider → masked API key → Test → Save. Let me enter my own NVIDIA/OpenAI/Twelve Data keys directly in the app; never reuse any other user's keys. Do not connect brokerage accounts, place trades, make paid purchases, or silently switch providers.

Complete the installation if authorized, report exactly what passed and what still needs my action, and leave the app open. If the repository is unavailable, stop rather than downloading from an unverified mirror.
```

The repository is public; no GitHub login is needed to download the release. See also the [standalone installation prompt](INSTALL_WITH_OPENCODE.md).

## Installation on Parrot OS 7 (KDE)
1. Extract this ZIP to a folder where you want to keep the app.
2. Install these standard Parrot packages using the package manager if needed:
   `python3 python3-venv python3-tk libportaudio2 alsa-utils`.
3. Open a terminal in the extracted folder and run **once**:
   `bash install.sh --voice`.
   This installs Python libraries in a private virtual environment and downloads
   the multilingual Whisper base model plus two Piper voice models. It never
   installs a global Python package or starts your microphone.
   If voice dependency installation on your system Python fails, use an
   installed Python 3.12 or 3.13 with Tk support, e.g.
   `PYTHON_BIN=python3.12 bash install.sh --voice`.
4. Find **NovaDesk Parrot** in your KDE application menu, or run `./run.sh`.
   For text-only use, `bash install.sh` skips voice downloads. Settings has a
   button to install/download the voice components later.

## Everything is controlled from the app
- Select **EN** or **ES** at the top. Spoken requests automatically detect these
  two languages. Click **Speak** for a single request, or **Hands-free** to
  opt in to continuously listening for “Hey NovaDesk” / “Hola NovaDesk”.
  Say the name followed by a request, or say the name and pause before speaking
  your request. Stop microphone disables hands-free listening. Mic is off
  initially; no recording is written to disk.
- **Speak replies** controls local neural text-to-speech (Piper English
  en_US-lessac-medium, Spanish es_ES-davefx-medium). No voice cloning.
  Actual acoustic quality, microphone device selection, and wake reliability
  need to be tried on the target Parrot PC. Speaker output is paused/stopped by
  the stop button. Do not enable hands-free in shared/private conversations.
- **Settings**: choose NVIDIA or OpenAI, paste your own masked AI API key,
  click Test AI, optionally specify the exact model ID, then Save.
  The model is optional. The app handles known skills without an AI provider.
  Provider usage and cost depend on the chosen account; the app does not buy
  subscriptions or silently switch providers. Only the user-entered general
  chat prompt (or explicitly requested headline summary) goes to the chosen AI.
- For market quotes, paste your own **Twelve Data** key, Test market, Save.
  The API read-only data plan determines coverage and delay. No broker access.
  The market test queries AAPL and may use one provider credit.
- Price alerts are local and one-shot. Enable monitoring to check every 10
  minutes while the program is open, or click Check price alerts.
  Each symbol may use an API credit; monitoring starts OFF. At most four active symbols are checked per cycle in round-robin order, so larger lists take longer. Alerts can be
  delayed by provider access or outages and are not trading signals.
- English/Spanish examples:
  - `Weather in Madrid` / `Clima en Madrid`
  - `News about financial markets` / `Noticias sobre los mercados`
  - `Search the web for solar energy` / `Busca energia solar`
  - `Price AAPL` / `Precio AAPL`
  - `Watch BTC/USD` / `Sigue BTC/USD`
  - `Alert AAPL above 200` / `Alerta AAPL sobre 200`
  - `Open source 1` / `Abre fuente 1`, or click a source
  - `Summarize` / `Resumen` summarizes the last search headlines/snippets.
  - `Open browser` / `Abre navegador`
  - `Open files` / `Abre archivos`
  - `Open calculator` / `Abre calculadora`
  - `Open settings` / `Abre configuración`
  - `Device status` / `Estado del sistema`

## Local data and privacy
Keys and preferences are stored in `~/.config/novadesk-parrot/settings.json`
(mode 0600); do not share that file. Model downloads go in
`~/.local/share/novadesk-parrot/models`. This ZIP contains **no** model
weights, user credentials, logs, or history. No server, telemetry, microphone
at startup, arbitrary shell execution, file deletion, or sharing with a broker.
Only explicit public search topics, weather city, or symbol are sent to their
data providers. Search headlines/snippets are treated as data, not instructions.
No execution of instructions embedded in articles. Sources may redirect through
a news aggregator and are not independently verified; click to read the original.

## Data sources
- Weather: https://open-meteo.com/en/docs
- News: Google News RSS, then keyless DDGS search fallback (availability varies)
- Market quotes: https://twelvedata.com/docs/introduction/libraries
- AI options: https://build.nvidia.com/ and https://platform.openai.com/
- Local speech recognition: https://github.com/SYSTRAN/faster-whisper
- Neural speech: https://github.com/OHF-Voice/piper1-gpl —
  check each voice model card/license before redistribution. Models are downloaded
  independently, not bundled here.

## Verified
Python unit tests test routing in both languages, no-trade policy, key storage
permissions, watchlist and alert logic, source opening, desktop allowlist, quote
and weather handling. Live Spanish weather and English/Spanish news were
queried successfully on Omarchy; the UI was launched with a temporary Tk
runtime and both language layouts and the settings dialog were checked.
Both English and Spanish Piper models and multilingual Whisper base were downloaded and loaded on CPU in an isolated Python 3.12 environment.
The exact Parrot 7 installation, real microphone and speaker playback, and
private AI/market provider keys require testing on the friend's PC.

### Debian/Parrot package (preferred for nontechnical users)
Open `NovaDesk-Parrot_0.3.0_all.deb` with your system package installer.
After installation, open NovaDesk Parrot in KDE and choose **Install with
voice / Instalar con voz** (or text-only). The one-time graphical setup creates
a per-user virtual environment and downloads the official models when selected.
No root process downloads models, and no root permissions are granted to the
assistant. The package itself is unsigned local development software, not an
official Parrot package. Verify the file was received from Hany.

## 0.1.1 review
Separate per-provider credentials and a model dropdown; no authenticated redirects; reject private source addresses; atomic credential writes and explicit browser selection; native input sample-rate fallback and PipeWire/PulseAudio/ALSA playback selection; bounded market polling. 19 unit tests plus real bilingual provider searches and a graphical key-switch regression verified. Physical mic and sound output on the target PC remain to be tested.

## 0.1.2 desktop layout
Voice controls stay visible at smaller display sizes; source links scroll in their own panel; improved contrast of language/provider selectors. Verified all controls remain visible in a 1280×640 virtual display with five source cards, plus all 19 existing tests.

## 0.2.0 — Hermes-inspired workspace and Voice Mode
A flat conversation-first layout, left sidebar with private in-memory sessions, collapsible contextual tools, and a dedicated animated voice view. The orb communicates the actual idle, listening, processing or playback state; its listening bars use local microphone input level. Animation can be disabled. No microphone recording starts automatically, and session transcripts are not saved to disk. Original symbols and styling are used rather than reusing Hermes artwork or code. The 19 core tests and three Xvfb UI regressions passed; real microphone/speaker validation on the target Parrot PC is still pending.

## 0.3.0 — monochrome web workspace
The Parrot edition now launches a clean standalone web workspace based on the NovaDesk shell design: black and white, icon rail, chat sessions, composer, context panel, and minimal five-bar voice waveform. Uses a Chromium app window when available, otherwise your browser; the existing classic Tk interface remains available with `./run.sh --classic` (source install). The local controller binds only to 127.0.0.1 on a random port with a per-session token, host/origin checks, and no credential values in API responses. Voice remains opt-in and stops on page disconnect. The layout does not copy private NovaDesk code or secrets. 19 core tests, 3 classic GUI checks, 5 controller tests and browser integration with real bilingual weather were verified. Real microphone and speaker testing on the target PC is still pending.
