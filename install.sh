#!/usr/bin/env bash
# AIOS installer — sets up everything so AIOS "just works" on every boot.
# Run once:   sudo ./install.sh
# It is idempotent: safe to re-run to update.
set -euo pipefail

if [ "$(id -u)" != "0" ]; then
  echo "AIOS install needs root. Re-running with sudo…"
  exec sudo -E bash "$0" "$@"
fi

# Who is the real user (so the shell runs as them, not root)
TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || echo root)}"
HOME_DIR="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[ -n "$HOME_DIR" ] || HOME_DIR="/home/$TARGET_USER"
MODEL="${AIOS_MODEL:-qwen2.5:0.5b}"

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC=""
for cand in "$HERE/aios" "$HERE/src/aios" "$HERE/usr/bin/aios"; do
  [ -f "$cand" ] && SRC="$cand" && break
done
if [ -z "$SRC" ]; then
  echo "ERROR: can't find the 'aios' script next to this installer." >&2
  exit 1
fi
FUNSRC=""; GPSSRC=""
for cand in "$(dirname "$SRC")/aios_fun.py" "$HERE/aios_fun.py" "$HERE/src/aios_fun.py"; do
  [ -f "$cand" ] && FUNSRC="$cand" && break
done
for cand in "$(dirname "$SRC")/aios_gps.py" "$HERE/aios_gps.py" "$HERE/src/aios_gps.py"; do
  [ -f "$cand" ] && GPSSRC="$cand" && break
done

echo "==> Installing AIOS for user '$TARGET_USER' (home: $HOME_DIR)"

# 1) the shell itself -> boot path + the user's own ~/.local/bin
install -m755 "$SRC" /usr/local/bin/aios
install -d -o "$TARGET_USER" -g "$TARGET_USER" "$HOME_DIR/.local/bin"
install -m755 -o "$TARGET_USER" -g "$TARGET_USER" "$SRC" "$HOME_DIR/.local/bin/aios"
if [ -n "$FUNSRC" ]; then
  install -m644 "$FUNSRC" /usr/local/bin/aios_fun.py
  install -m644 -o "$TARGET_USER" -g "$TARGET_USER" "$FUNSRC" "$HOME_DIR/.local/bin/aios_fun.py"
fi
if [ -n "$GPSSRC" ]; then
  install -m644 "$GPSSRC" /usr/local/bin/aios_gps.py
  install -m644 -o "$TARGET_USER" -g "$TARGET_USER" "$GPSSRC" "$HOME_DIR/.local/bin/aios_gps.py"
fi

# 2) Ollama — install if missing, then make it start on the AIOS (multi-user) boot
if ! command -v ollama >/dev/null 2>&1; then
  echo "==> Ollama not found. Install it from https://ollama.com/download, then re-run." >&2
else
  systemctl enable ollama.service >/dev/null 2>&1 || true
  # ollama.service is normally wanted by default.target (graphical); the AIOS boot
  # uses multi-user.target, so pull it in there too:
  systemctl add-wants multi-user.target ollama.service >/dev/null 2>&1 || true
fi

# 3) the AIOS boot service — runs on tty1 only when the GRUB entry passes `aios`
cat > /etc/systemd/system/aios.service <<EOF
[Unit]
Description=AIOS — the AI that runs your computer
ConditionKernelCommandLine=aios
Conflicts=getty@tty1.service
After=ollama.service systemd-user-sessions.service plymouth-quit-wait.service

[Service]
Type=idle
User=$TARGET_USER
WorkingDirectory=$HOME_DIR
Environment=HOME=$HOME_DIR
Environment=AIOS_MODEL=$MODEL
Environment=TERM=linux
ExecStart=/usr/local/bin/aios
StandardInput=tty
StandardOutput=tty
StandardError=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
Restart=no

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable aios.service >/dev/null 2>&1 || true

# 4) a GRUB menu entry that boots into AIOS (only add if not already there)
UUID="$(findmnt -no UUID / 2>/dev/null || true)"
KVER="$(uname -r)"
if [ -n "$UUID" ] && ! grep -q "AI shell" /boot/grub/grub.cfg 2>/dev/null; then
  cat >> /etc/grub.d/40_custom <<EOF

menuentry 'AIOS — boot into the AI shell' {
    search --no-floppy --fs-uuid --set=root $UUID
    linux /boot/vmlinuz-$KVER root=UUID=$UUID ro systemd.unit=multi-user.target aios
    initrd /boot/initrd.img-$KVER
}
EOF
  chmod +x /etc/grub.d/40_custom
  # make sure the menu actually shows
  if grep -q '^GRUB_TIMEOUT_STYLE=hidden' /etc/default/grub; then
    sed -i 's/^GRUB_TIMEOUT_STYLE=hidden/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub
  fi
  grep -q '^GRUB_TIMEOUT=' /etc/default/grub || echo 'GRUB_TIMEOUT=6' >> /etc/default/grub
  update-grub >/dev/null 2>&1 || grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1 || true
  echo "==> Added the AIOS entry to the GRUB menu."
else
  echo "==> GRUB entry already present (or / UUID not found) — skipping."
fi

# 5) make sure there's a model to talk to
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
echo "  ✅ AIOS is installed."
echo "     Reboot, and pick  'AIOS — boot into the AI shell'  at the GRUB menu."
echo "     Ollama now starts automatically — no per-boot commands needed."
echo
