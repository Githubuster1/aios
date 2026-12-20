#!/usr/bin/env bash
# AIOS5 installer — a web-desktop AI OS that boots into a kiosk browser.
# Run once:  sudo ./install5.sh      (idempotent)
set -euo pipefail

if [ "$(id -u)" != "0" ]; then
  echo "AIOS5 install needs root. Re-running with sudo…"
  exec sudo -E bash "$0" "$@"
fi

TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || echo root)}"
HOME_DIR="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[ -n "$HOME_DIR" ] || HOME_DIR="/home/$TARGET_USER"
MODEL="${AIOS_MODEL:-qwen2.5:0.5b}"
PORT=8777

HERE="$(cd "$(dirname "$0")" && pwd)"
# find the payload dir that holds server.py + web/
PAY=""
for c in "$HERE" "$HERE/aios5" "$HERE/usr/bin/aios5" "$HERE/src"; do
  [ -f "$c/server.py" ] && [ -d "$c/web" ] && PAY="$c" && break
done
if [ -z "$PAY" ]; then echo "ERROR: can't find server.py + web/ next to the installer." >&2; exit 1; fi

echo "==> Installing AIOS5 for '$TARGET_USER' (home: $HOME_DIR)"

# 1) program files -> /opt/aios5
install -d /opt/aios5
cp -f "$PAY/server.py" /opt/aios5/server.py
[ -f "$PAY/aios_gps.py" ] && cp -f "$PAY/aios_gps.py" /opt/aios5/aios_gps.py || true
rm -rf /opt/aios5/web && cp -r "$PAY/web" /opt/aios5/web
chmod -R a+rX /opt/aios5

# 2) the X client: start server if needed, then open the desktop fullscreen
cat > /usr/local/bin/aios5-kiosk <<EOF
#!/bin/bash
export AIOS_MODEL="\${AIOS_MODEL:-$MODEL}"
command -v matchbox-window-manager >/dev/null 2>&1 && matchbox-window-manager -use_titlebar no &
xset -dpms s off 2>/dev/null || true
URL="http://127.0.0.1:$PORT/"
curl -s -o /dev/null "\$URL" || python3 /opt/aios5/server.py >/tmp/aios5.log 2>&1 &
for i in \$(seq 1 40); do curl -s -o /dev/null "\$URL" && break; sleep 0.25; done
if command -v chromium >/dev/null 2>&1; then exec chromium --kiosk --app="\$URL" --no-first-run --disable-translate --password-store=basic
elif command -v chromium-browser >/dev/null 2>&1; then exec chromium-browser --kiosk --app="\$URL" --no-first-run
elif command -v google-chrome >/dev/null 2>&1; then exec google-chrome --kiosk --app="\$URL" --no-first-run
elif command -v google-chrome-stable >/dev/null 2>&1; then exec google-chrome-stable --kiosk --app="\$URL" --no-first-run
elif command -v firefox >/dev/null 2>&1; then exec firefox --kiosk "\$URL"
else echo "No browser found. Install firefox or chromium."; sleep 4; fi
EOF
chmod 755 /usr/local/bin/aios5-kiosk

# 3) boot wrapper: start X+kiosk, NEVER a blank screen — fall back to a shell
cat > /usr/local/bin/aios5-boot <<'EOF'
#!/bin/bash
miss(){ echo; echo "  AIOS5 can't start: $1"; echo "  Dropping to a shell. Fix, then 'sudo reboot' or run 'aios5'."; echo; exec bash -l; }
command -v python3 >/dev/null 2>&1 || miss "python3 is missing"
command -v startx  >/dev/null 2>&1 || miss "X (startx) is missing — sudo apt-get install -y xserver-xorg xinit"
startx /usr/local/bin/aios5-kiosk -- :0 vt1 -keeptty
echo; echo "  AIOS5 closed. Type 'aios5' to relaunch, or 'sudo reboot'."; exec bash -l
EOF
chmod 755 /usr/local/bin/aios5-boot

# 4) desktop command: run AIOS5 in a window from your normal desktop (no reboot)
cat > /usr/local/bin/aios5 <<EOF
#!/bin/bash
export AIOS_MODEL="\${AIOS_MODEL:-$MODEL}"
URL="http://127.0.0.1:$PORT/"
curl -s -o /dev/null "\$URL" || { python3 /opt/aios5/server.py >/tmp/aios5.log 2>&1 & }
for i in \$(seq 1 20); do curl -s -o /dev/null "\$URL" && break; sleep 0.25; done
if command -v chromium >/dev/null 2>&1; then chromium --app="\$URL" --password-store=basic &
elif command -v google-chrome >/dev/null 2>&1; then google-chrome --app="\$URL" &
elif command -v google-chrome-stable >/dev/null 2>&1; then google-chrome-stable --app="\$URL" &
elif command -v firefox >/dev/null 2>&1; then firefox "\$URL" &
else xdg-open "\$URL"; fi
echo "AIOS5 is at \$URL"
EOF
chmod 755 /usr/local/bin/aios5

# 5) dependencies
echo "==> Checking dependencies…"
if command -v apt-get >/dev/null 2>&1; then
  dpkg --configure -a 2>/dev/null || true
  apt-get install -f -y 2>/dev/null || true
  # X + a WM for the kiosk (skip if already present)
  need=""
  command -v startx >/dev/null 2>&1 || need="$need xserver-xorg xinit"
  command -v matchbox-window-manager >/dev/null 2>&1 || need="$need matchbox-window-manager"
  command -v xset >/dev/null 2>&1 || need="$need x11-xserver-utils"
  if ! command -v firefox >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1 \
       && ! command -v google-chrome >/dev/null 2>&1 && ! command -v google-chrome-stable >/dev/null 2>&1; then
    need="$need firefox-esr"
  fi
  if [ -n "$need" ]; then
    echo "   installing:$need"
    DEBIAN_FRONTEND=noninteractive apt-get install -y $need 2>&1 | tail -n 3 || \
      echo "   (apt couldn't get everything — AIOS5 still installs; see notes at the end)"
  fi
fi
install -d /etc/X11 /etc/X11/xorg.conf.d
printf 'allowed_users=anybody\nneeds_root_rights=yes\n' > /etc/X11/Xwrapper.config
# Force the KMS modesetting driver so Xorg doesn't fall back to vesa ("no screens found").
cat > /etc/X11/xorg.conf.d/20-aios-modesetting.conf <<'EOF'
Section "Device"
    Identifier "AIOS GPU"
    Driver "modesetting"
EndSection
EOF
# A bare startx needs direct device access — add the user to the seat/device groups.
for grp in video render input tty seat; do
  getent group "$grp" >/dev/null 2>&1 && usermod -aG "$grp" "$TARGET_USER" 2>/dev/null || true
done

# 6) yt-dlp for offline video downloads (standalone binary — no pip needed)
if ! command -v yt-dlp >/dev/null 2>&1; then
  echo "==> Fetching yt-dlp (offline video downloader)…"
  if curl -fsSL https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp 2>/dev/null; then
    chmod 755 /usr/local/bin/yt-dlp
  else
    echo "   (couldn't fetch yt-dlp now — get it later: sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp && sudo chmod +x /usr/local/bin/yt-dlp)"
  fi
fi

# 7) Ollama autostart on the AIOS boot
if command -v ollama >/dev/null 2>&1; then
  systemctl enable ollama.service >/dev/null 2>&1 || true
  systemctl add-wants multi-user.target ollama.service >/dev/null 2>&1 || true
fi

# 8) boot service — reuses the existing `aios` kernel-cmdline + GRUB entry (replaces the old GUI)
systemctl disable aios.service >/dev/null 2>&1 || true
cat > /etc/systemd/system/aios.service <<EOF
[Unit]
Description=AIOS5 — offline AI operating system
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
ExecStart=/usr/local/bin/aios5-boot
Restart=no

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable aios.service >/dev/null 2>&1 || true

# 9) GRUB entry (add once; reused from a previous AIOS install if present)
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
  grep -q '^GRUB_TIMEOUT_STYLE=hidden' /etc/default/grub && sed -i 's/^GRUB_TIMEOUT_STYLE=hidden/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub || true
  grep -q '^GRUB_TIMEOUT=' /etc/default/grub || echo 'GRUB_TIMEOUT=6' >> /etc/default/grub
  update-grub >/dev/null 2>&1 || grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1 || true
  echo "==> Added the AIOS entry to the GRUB menu."
fi

# 10) pull a model if none
if command -v ollama >/dev/null 2>&1; then
  systemctl start ollama.service >/dev/null 2>&1 || true; sleep 2
  if ! sudo -u "$TARGET_USER" HOME="$HOME_DIR" ollama list 2>/dev/null | grep -q .; then
    echo "==> Pulling a small model ($MODEL)…"
    sudo -u "$TARGET_USER" HOME="$HOME_DIR" ollama pull "$MODEL" || echo "   (pull later: ollama pull $MODEL)"
  fi
fi

echo
echo "  ✅ AIOS5 is installed."
echo "     Try it NOW without rebooting:   aios5     (opens the desktop in a window)"
echo "     Or reboot and pick 'AIOS — boot the AI OS' at GRUB for the full-screen OS."
echo "     Your normal desktop still boots by default. If anything's missing at boot,"
echo "     AIOS5 drops to a text login instead of a blank screen."
echo
