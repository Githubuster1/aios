#!/usr/bin/env bash
# AIOS installer — sets up the AIOS GUI so it "just works" on boot.
# Run once:   sudo ./install.sh
# Idempotent: safe to re-run to update.
set -euo pipefail

if [ "$(id -u)" != "0" ]; then
  echo "AIOS install needs root. Re-running with sudo…"
  exec sudo -E bash "$0" "$@"
fi

TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || echo root)}"
HOME_DIR="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[ -n "$HOME_DIR" ] || HOME_DIR="/home/$TARGET_USER"
MODEL="${AIOS_MODEL:-qwen2.5:0.5b}"

HERE="$(cd "$(dirname "$0")" && pwd)"
find_src() { for c in "$@"; do [ -f "$c" ] && { echo "$c"; return; }; done; }
SRC="$(find_src "$HERE/aios" "$HERE/src/aios" "$HERE/usr/bin/aios")"
if [ -z "$SRC" ]; then echo "ERROR: can't find the 'aios' script next to this installer." >&2; exit 1; fi
D="$(dirname "$SRC")"
GUISRC="$(find_src "$D/aios_gui.py" "$HERE/aios_gui.py" "$HERE/src/aios_gui.py")"
FUNSRC="$(find_src "$D/aios_fun.py" "$HERE/aios_fun.py" "$HERE/src/aios_fun.py")"
GPSSRC="$(find_src "$D/aios_gps.py" "$HERE/aios_gps.py" "$HERE/src/aios_gps.py")"
SURVSRC="$(find_src "$D/aios_survival.py" "$HERE/aios_survival.py" "$HERE/src/aios_survival.py")"

echo "==> Installing AIOS for user '$TARGET_USER' (home: $HOME_DIR)"

# 1) core files -> /usr/local/bin (and a copy in the user's ~/.local/bin)
install -d -o "$TARGET_USER" -g "$TARGET_USER" "$HOME_DIR/.local/bin"
install -m755 "$SRC" /usr/local/bin/aios
install -m755 -o "$TARGET_USER" -g "$TARGET_USER" "$SRC" "$HOME_DIR/.local/bin/aios"
put() { # put <src> <name> <mode>
  [ -n "$1" ] || return 0
  install -m"$3" "$1" "/usr/local/bin/$2"
  install -m"$3" -o "$TARGET_USER" -g "$TARGET_USER" "$1" "$HOME_DIR/.local/bin/$2"
}
put "$GUISRC"  aios_gui.py      644
put "$FUNSRC"  aios_fun.py      644
put "$GPSSRC"  aios_gps.py      644
put "$SURVSRC" aios_survival.py 644

# a small launcher the X session runs
cat > /usr/local/bin/aios-gui <<EOF
#!/bin/sh
export AIOS_MODEL="\${AIOS_MODEL:-$MODEL}"
exec python3 /usr/local/bin/aios_gui.py "\$@"
EOF
chmod 755 /usr/local/bin/aios-gui

# boot wrapper: NEVER leave a blank screen — fall back to a text shell
# if Tkinter/X is missing or the GUI exits.
cat > /usr/local/bin/aios-boot <<'EOF'
#!/bin/bash
if ! python3 -c "import tkinter" 2>/dev/null; then
  echo; echo "  AIOS GUI can't start: Python Tkinter isn't installed."
  echo "  Fix:   sudo apt-get install -y python3-tk"
  echo "  Then:  aios-gui   (or reboot back into AIOS)"
  echo "  Dropping to a normal shell…"; echo
  exec bash -l
fi
startx /usr/local/bin/aios-gui -- :0 vt1 -keeptty
echo; echo "  AIOS GUI closed. Type 'aios-gui' to relaunch, 'aios' for the text shell, or 'sudo reboot'."
exec bash -l
EOF
chmod 755 /usr/local/bin/aios-boot

# 2) dependencies: Python Tk + a minimal X (and a tiny WM for proper fullscreen)
TK_OK=0
if command -v apt-get >/dev/null 2>&1; then
  echo "==> Installing GUI dependencies (python3-tk, X, matchbox)…"
  # repair a half-broken apt/dpkg first — the usual reason a dep silently fails
  dpkg --configure -a 2>/dev/null || true
  apt-get install -f -y 2>/dev/null || true
  apt-get update -qq 2>/dev/null || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    python3-tk xserver-xorg xinit x11-xserver-utils matchbox-window-manager 2>&1 | tail -n 4 || true
  if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "   …Tkinter still missing, repairing apt and retrying the essential package…"
    apt-get install -f -y 2>/dev/null || true
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-tk 2>&1 | tail -n 4 || true
  fi
else
  echo "   (no apt — make sure python3-tk, xinit and an X server are installed)"
fi
python3 -c "import tkinter" 2>/dev/null && TK_OK=1
# allow the user to start X from the service
install -d /etc/X11
cat > /etc/X11/Xwrapper.config <<EOF
allowed_users=anybody
needs_root_rights=yes
EOF

# 3) the X session script (.xinitrc) — tiny WM (if present) then the GUI, fullscreen
cat > "$HOME_DIR/.xinitrc" <<'EOF'
#!/bin/sh
xset -dpms s off 2>/dev/null || true
command -v matchbox-window-manager >/dev/null 2>&1 && matchbox-window-manager -use_titlebar no &
exec /usr/local/bin/aios-gui
EOF
chown "$TARGET_USER":"$TARGET_USER" "$HOME_DIR/.xinitrc"
chmod 755 "$HOME_DIR/.xinitrc"

# 4) Ollama — make it start on the AIOS boot
if ! command -v ollama >/dev/null 2>&1; then
  echo "==> Ollama not found. Install it from https://ollama.com/download, then re-run." >&2
else
  systemctl enable ollama.service >/dev/null 2>&1 || true
  systemctl add-wants multi-user.target ollama.service >/dev/null 2>&1 || true
fi

# 5) boot service — runs X+GUI on tty1, only when GRUB passes `aios` on the kernel cmdline
cat > /etc/systemd/system/aios.service <<EOF
[Unit]
Description=AIOS — graphical AI OS
ConditionKernelCommandLine=aios
Conflicts=getty@tty1.service
After=ollama.service systemd-user-sessions.service plymouth-quit-wait.service

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=$HOME_DIR
PAMName=login
Environment=HOME=$HOME_DIR
Environment=AIOS_MODEL=$MODEL
Environment=XAUTHORITY=$HOME_DIR/.Xauthority
StandardInput=tty
StandardOutput=tty
StandardError=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
ExecStart=/usr/local/bin/aios-boot
Restart=no

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable aios.service >/dev/null 2>&1 || true

# 6) a GRUB menu entry that boots AIOS (add once)
UUID="$(findmnt -no UUID / 2>/dev/null || true)"
KVER="$(uname -r)"
if [ -n "$UUID" ] && ! grep -q "menuentry 'AIOS" /boot/grub/grub.cfg 2>/dev/null; then
  cat >> /etc/grub.d/40_custom <<EOF

menuentry 'AIOS — boot the AI OS' {
    search --no-floppy --fs-uuid --set=root $UUID
    linux /boot/vmlinuz-$KVER root=UUID=$UUID ro systemd.unit=multi-user.target aios
    initrd /boot/initrd.img-$KVER
}
EOF
  chmod +x /etc/grub.d/40_custom
  if grep -q '^GRUB_TIMEOUT_STYLE=hidden' /etc/default/grub; then
    sed -i 's/^GRUB_TIMEOUT_STYLE=hidden/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub
  fi
  grep -q '^GRUB_TIMEOUT=' /etc/default/grub || echo 'GRUB_TIMEOUT=6' >> /etc/default/grub
  update-grub >/dev/null 2>&1 || grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1 || true
  echo "==> Added the AIOS entry to the GRUB menu."
else
  echo "==> GRUB entry already present (or / UUID not found) — skipping."
fi

# 7) make sure there's a model to talk to
if command -v ollama >/dev/null 2>&1; then
  systemctl start ollama.service >/dev/null 2>&1 || true
  sleep 2
  if ! sudo -u "$TARGET_USER" HOME="$HOME_DIR" ollama list 2>/dev/null | grep -q .; then
    echo "==> Pulling a small model ($MODEL)… (one-time)"
    sudo -u "$TARGET_USER" HOME="$HOME_DIR" ollama pull "$MODEL" || \
      echo "   (couldn't pull now — do it later with: ollama pull $MODEL)"
  fi
fi

echo
if [ "$TK_OK" = 1 ]; then
  echo "  ✅ AIOS (GUI) is installed — Tkinter is present, the GUI will start."
  echo "     Try it now without rebooting:   aios-gui"
  echo "     Or reboot and pick  'AIOS — boot the AI OS'  at the GRUB menu."
else
  echo "  ⚠  AIOS is installed, but Python Tkinter did NOT install (apt looks broken — see the"
  echo "     messages above). The AIOS boot entry is SAFE: it will drop to a text login, not a"
  echo "     blank screen. To get the GUI, fix apt then install Tkinter, e.g.:"
  echo "        sudo dpkg --remove --force-remove-reinstreq steam-launcher"
  echo "        sudo apt-get install -f -y && sudo apt-get install -y python3-tk"
  echo "     Then run:  aios-gui"
fi
echo "     Your normal desktop still boots by default; AIOS is the extra GRUB entry."
echo "     Prefer the old text shell? Run  aios  in a terminal anytime."
echo
