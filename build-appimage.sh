#!/usr/bin/env bash
# Builds AIOS-x86_64.AppImage — a single file you double-click to install AIOS.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
TOOL="$HERE/.appimagetool"
if [ ! -x "$TOOL" ]; then
  echo "==> fetching appimagetool…"
  curl -sSL -o "$TOOL" https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
rm -rf AppDir && mkdir -p AppDir/usr/bin
install -m755 aios AppDir/usr/bin/aios
for mod in aios_gui.py aios_fun.py aios_gps.py aios_survival.py; do
  [ -f "$mod" ] && install -m644 "$mod" "AppDir/usr/bin/$mod"
done
install -m755 install.sh AppDir/install.sh
# tiny icon
python3 - <<'PY' 2>/dev/null || : 
try:
    import cairocffi as cairo
except Exception:
    raise SystemExit
W=256;s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,W);c=cairo.Context(s)
c.set_source_rgb(0.04,0.05,0.09);c.paint()
c.select_font_face("monospace",0,1);c.set_font_size(66);c.set_source_rgb(0.29,0.56,0.95)
e=c.text_extents("AIOS");c.move_to((W-e[2])/2-e[0],(W+e[3])/2);c.show_text("AIOS")
s.write_to_png("AppDir/aios.png")
PY
if [ ! -f AppDir/aios.png ]; then python3 -c "import base64;open('AppDir/aios.png','wb').write(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='))"; fi
cp AppDir/aios.png AppDir/.DirIcon 2>/dev/null || true
cat > AppDir/aios.desktop <<'D'
[Desktop Entry]
Type=Application
Name=AIOS Installer
Exec=AppRun
Icon=aios
Categories=System;
Terminal=true
D
cat > AppDir/AppRun <<'R'
#!/bin/bash
HERE="$(dirname "$(readlink -f "$0")")"
TMP="$(mktemp -d)"
cp "$HERE/usr/bin/aios" "$TMP/aios"; cp "$HERE/install.sh" "$TMP/install.sh"
for mod in aios_gui.py aios_fun.py aios_gps.py aios_survival.py; do
    cp "$HERE/usr/bin/$mod" "$TMP/$mod" 2>/dev/null || true
done
chmod +x "$TMP/install.sh" "$TMP/aios"
echo "Installing AIOS — you'll be asked for your password…"
if command -v pkexec >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    pkexec bash "$TMP/install.sh" || sudo bash "$TMP/install.sh"
else
    sudo bash "$TMP/install.sh"
fi
rc=$?; rm -rf "$TMP"; echo; read -rp "Done (Enter to close)… " _; exit $rc
R
chmod +x AppDir/AppRun
echo "==> packing…"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run AppDir AIOS-x86_64.AppImage >/dev/null 2>&1 || ARCH=x86_64 "$TOOL" AppDir AIOS-x86_64.AppImage
chmod +x AIOS-x86_64.AppImage
rm -rf AppDir
echo "  ✅ Built: $HERE/AIOS-x86_64.AppImage  — double-click it (or ./AIOS-x86_64.AppImage) to install AIOS."
