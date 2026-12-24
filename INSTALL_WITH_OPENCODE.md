# Install NovaDesk Parrot with OpenCode — one prompt

Open OpenCode on the target Parrot Linux PC, and paste this **single prompt**:

```text
Install NovaDesk Parrot on this Parrot OS / Debian-based KDE computer using the official private repository https://github.com/hanyxd/NovaDesk-Parrot.

1. Check OS, architecture, free disk space, Python version, Python Tk/venv packages, PortAudio and audio playback availability. Do not modify any existing NovaDesk installation or unrelated files.
2. Check that my GitHub account has authorized access to hanyxd/NovaDesk-Parrot. If not, stop and ask me to sign in with GitHub CLI or request repository access. Never ask me to paste tokens or API keys into OpenCode, chat, logs, or shell commands.
3. Read the repository README and latest release notes. Prefer the latest versioned .deb release asset named NovaDesk-Parrot_*_all.deb. Verify the repository, release tag, file name and download size; inspect the package metadata. If it is unavailable, clone the repo to a new folder and follow its documented installation instructions instead.
4. Install only the required standard distro dependencies and the verified NovaDesk Parrot package. Show the precise sudo/apt operations and request my approval before privileged changes. Do not disable security, install unrelated software, or overwrite any existing app.
5. Launch NovaDesk Parrot from the KDE application menu. Use the graphical first-time setup; choose "Install with voice / Instalar con voz" only after I approve the official Whisper and Piper model downloads. Keep microphone and hands-free listening OFF until I explicitly activate them.
6. Check that the app opens, that English and Spanish are available, and that a public weather/news request works. Do not access a microphone or play audio without my permission. Tell me if live voice on this computer still needs a test.
7. Show me Settings → provider → masked API key → Test → Save. Let me enter my own NVIDIA/OpenAI/Twelve Data keys directly in the app; never reuse any other user's keys. Do not connect brokerage accounts, place trades, make paid purchases, or silently switch providers.

Complete the installation if authorized, report exactly what passed and what still needs my action, and leave the app open. If the repository is private and I lack access, stop rather than trying to bypass permissions.
```

The repository remains private. People need to be invited as collaborators
or receive an authorized copy of the release installer directly from the owner.
The prompt does not grant any access by itself.
