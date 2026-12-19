# AIOS — the AI that runs your computer

No desktop. You boot straight to one prompt and talk to an **offline** local model
(via [Ollama](https://ollama.com)) that runs the machine for you. Pure Python
standard library — no pip needed.

![offline-first](https://img.shields.io/badge/offline-first-82c91e) ![license](https://img.shields.io/badge/license-MIT-44c)

## What it does
- **Talk to your OS.** Plain words; AIOS answers and runs real shell commands for you, asking before anything destructive. It knows nmcli / pactl / brightnessctl, so "connect to wifi X", "turn the volume down", etc. work.
- **Live status bar** — clock + battery, and live **widgets**: `add a cpu meter`, `add ram`, `temp`, `disk`, `net`, `wifi`. Goes **[offline]** when the network drops.
- **Customize by talking** — `add a smiley face` / `add a man doing jumping jacks` (frame animations). **Ctrl+-** opens a Settings panel; **themes** via `/theme matrix`.
- **Quality-of-life** — ↑/↓ history, **Tab** completion, persistent chat across reboots, a command **/log**, and **/update** to self-update from this repo.
- **Web browser (F5)** — text browser; press **s** to save a page for offline reading.

## Offline survival kit (works with no WiFi)
The AI itself runs locally, and so do these:
```
/calc 2*21 + 7        /convert 10 km to miles      /timer 5m
/note buy milk        /notes                       /find report.pdf
/offline              F5 → s (save page) → o (read saved pages offline)
```

## Install (one command)
```bash
git clone https://github.com/Githubuster1/aios && cd aios && sudo ./install.sh
```
Then reboot and pick **“AIOS — boot into the AI shell”** at the GRUB menu. The installer
makes Ollama auto-start, sets `HOME`, pulls a small model if needed, and adds the GRUB entry — **no per-boot commands ever again.**

## Or download the AppImage
A prebuilt AppImage is auto-built by CI on every push:
```bash
curl -fL https://github.com/Githubuster1/aios/releases/latest/download/AIOS-x86_64.AppImage -o AIOS.AppImage
chmod +x AIOS.AppImage && ./AIOS.AppImage      # double-click also works; installs AIOS
```
(Or build it yourself: `bash build-appimage.sh`.)

## Requirements
Linux, Python 3, systemd + GRUB, and [Ollama](https://ollama.com) with any small model (e.g. `qwen2.5:0.5b`).

MIT licensed. Offline by design.
