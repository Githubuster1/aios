#!/usr/bin/env bash
# Builds AIOS5-x86_64.AppImage — double-click to install the AIOS5 web desktop.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
TOOL="$HERE/.appimagetool"
if [ ! -x "$TOOL" ]; then
  echo "==> fetching appimagetool…"
  curl -sSL -o "$TOOL" https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
rm -rf AppDir && mkdir -p AppDir/usr/bin/aios5
cp -f server.py AppDir/usr/bin/aios5/server.py
[ -f aios_gps.py ] && cp -f aios_gps.py AppDir/usr/bin/aios5/aios_gps.py
cp -r web AppDir/usr/bin/aios5/web
install -m755 install5.sh AppDir/install5.sh

# icon
python3 - <<'PY' 2>/dev/null || :
try:
    import cairocffi as cairo
except Exception:
    raise SystemExit
W=256;s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,W);c=cairo.Context(s)
c.set_source_rgb(0.03,0.05,0.09);c.paint()
c.select_font_face("monospace",0,1);c.set_font_size(58);c.set_source_rgb(0.2,0.84,0.77)
e=c.text_extents("AIOS5");c.move_to((W-e[2])/2-e[0],(W+e[3])/2);c.show_text("AIOS5")
s.write_to_png("AppDir/aios5.png")
PY
if [ ! -f AppDir/aios5.png ]; then python3 -c "import base64;open('AppDir/aios5.png','wb').write(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='))"; fi
cp AppDir/aios5.png AppDir/.DirIcon 2>/dev/null || true
cat > AppDir/aios5.desktop <<'D'
[Desktop Entry]
Type=Application
Name=AIOS5 Installer
Exec=AppRun
Icon=aios5
Categories=System;
Terminal=true
D
cat > AppDir/AppRun <<'R'
#!/bin/bash
HERE="$(dirname "$(readlink -f "$0")")"
TMP="$(mktemp -d)"
cp -r "$HERE/usr/bin/aios5" "$TMP/aios5"
cp "$HERE/install5.sh" "$TMP/install5.sh"
chmod +x "$TMP/install5.sh"
echo "Installing AIOS5 — you'll be asked for your password…"
if command -v pkexec >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    pkexec bash "$TMP/install5.sh" || sudo bash "$TMP/install5.sh"
else
    sudo bash "$TMP/install5.sh"
fi
rc=$?; rm -rf "$TMP"; echo; read -rp "Done (Enter to close)… " _; exit $rc
R
chmod +x AppDir/AppRun
echo "==> packing…"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run AppDir AIOS5-x86_64.AppImage >/dev/null 2>&1 || ARCH=x86_64 "$TOOL" AppDir AIOS5-x86_64.AppImage
chmod +x AIOS5-x86_64.AppImage
rm -rf AppDir
echo "  ✅ Built: $HERE/AIOS5-x86_64.AppImage"
