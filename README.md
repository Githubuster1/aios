# AIOS — the AI that runs your computer

No desktop. You boot straight to one prompt and talk to an **offline** local model
(via [Ollama](https://ollama.com)) that runs the machine for you. Pure Python
standard library — no pip needed.

![status bar](https://img.shields.io/badge/offline-first-82c91e) ![license](https://img.shields.io/badge/license-MIT-44c)

## What it does
- **Talk to your OS.** Type in plain words; AIOS answers and runs real shell commands for you (`<run>…</run>` loop), asking before anything destructive.
- **Live status bar** — a clock and a battery gauge in the top corner, updating every second.
- **Customize it by talking.** Say `add a smiley face`, it asks *where*, you say `under the time` — done. Supports glyphs, your own text, and **frame animations** (`add a man doing jumping jacks` cycles `o/ -o- \o -o-` each second). Press **Ctrl+-** for a full Settings panel.
- **Built-in web browser (F5).** A text browser for when you're online; offline it just says so.

## Install (one command)
```bash
git clone https://github.com/Githubuster1/aios && cd aios && sudo ./install.sh
```
Then reboot and pick **“AIOS — boot into the AI shell”** at the GRUB menu.

The installer sets everything up permanently: puts the shell on the boot path,
makes Ollama start automatically on the AIOS boot, sets `HOME` so nothing panics,
pulls a small model if you don't have one, and adds the GRUB entry. **No per-boot
commands ever again.**

## Commands
| key / word | does |
|---|---|
| *just type* | talk to AIOS |
| `Ctrl+-` | Settings (decorations & animations) |
| `F5` | web browser |
| `!cmd` | run a raw shell command yourself |
| `/ui`, `/settings`, `/browser`, `/model`, `/help`, `/exit` | shell commands |

## Requirements
- Linux, Python 3, systemd + GRUB
- [Ollama](https://ollama.com) with any small model (e.g. `qwen2.5:0.5b`)

MIT licensed. Offline by design.
