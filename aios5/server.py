#!/usr/bin/env python3
"""AIOS5 backend — a tiny local server that powers the web desktop.
Serves the UI, proxies the local Ollama model, launches real system apps,
lists files, and downloads videos for offline playback (yt-dlp).
Pure Python stdlib. Binds to localhost only. Offline-first.
See https://github.com/Githubuster1/aios"""
import os, sys, json, glob, time, socket, subprocess, threading, urllib.request, mimetypes, shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
sys.path.insert(0, HERE)
try:
    import aios_gps as GPS
except Exception:
    GPS = None

PORT = int(os.environ.get("AIOS5_PORT", "8777"))
OLLAMA = os.environ.get("AIOS_OLLAMA", "http://127.0.0.1:11434")
MODEL = os.environ.get("AIOS_MODEL", "")
HOME = os.path.expanduser("~")
VIDEO_DIR = os.path.join(HOME, "Videos", "AIOS5")
os.makedirs(VIDEO_DIR, exist_ok=True)

_MODEL_CACHE = {"name": "", "t": 0}
_YTDL = {"status": "idle", "line": "", "file": ""}


def which(*names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def detect_model():
    if time.time() - _MODEL_CACHE["t"] < 5 and _MODEL_CACHE["name"]:
        return _MODEL_CACHE["name"]
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=2) as r:
            models = [m["name"] for m in json.loads(r.read()).get("models", [])]
    except Exception:
        models = []
    name = ""
    if MODEL and (not models or MODEL in models):
        name = MODEL
    elif models:
        for p in ("qwen3:4b", "qwen3:1.7b", "llama3.2", "qwen2.5:3b", "qwen2.5:1.5b", "qwen2.5:0.5b"):
            name = next((m for m in models if m.startswith(p)), "")
            if name:
                break
        name = name or models[0]
    _MODEL_CACHE.update(name=name, t=time.time())
    return name


def read_battery():
    for b in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            cap = int(open(os.path.join(b, "capacity")).read().strip())
            st = open(os.path.join(b, "status")).read().strip()
            return {"pct": cap, "status": st}
        except Exception:
            pass
    return None


def is_online(host="1.1.1.1", port=53, timeout=0.6):
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except Exception:
        return False


def gps_fix():
    if not GPS:
        return None
    try:
        if GPS.gps_has_device() or GPS._gpsd_running():
            fx = GPS._gpsd_fix() or GPS._serial_fix()
            if fx:
                return {"lat": fx["lat"], "lon": fx["lon"], "source": fx.get("source", "gps")}
    except Exception:
        pass
    return None


# ---- system app launchers (open the user's real apps) ----
def launch_app(kind):
    env = dict(os.environ)
    if kind == "browser":
        b = which("x-www-browser", "firefox", "chromium", "chromium-browser", "google-chrome", "brave-browser")
        cmd = [b] if b else None
    elif kind == "files":
        b = which("dolphin", "nautilus", "pcmanfm", "nemo", "thunar", "xdg-open")
        cmd = [b, HOME] if b else None
    elif kind == "terminal":
        b = which("konsole", "x-terminal-emulator", "gnome-terminal", "xterm")
        cmd = [b] if b else None
    elif kind == "files-player":
        cmd = None
    else:
        cmd = None
    if not cmd:
        return False, "app not found on this system"
    try:
        subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, "launched"
    except Exception as e:
        return False, str(e)


def open_path(path):
    b = which("xdg-open")
    if not b or not os.path.exists(path):
        return False
    try:
        subprocess.Popen([b, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def list_dir(path):
    path = os.path.abspath(path or HOME)
    if not path.startswith("/"):
        path = HOME
    out = {"path": path, "parent": os.path.dirname(path), "dirs": [], "files": []}
    try:
        for name in sorted(os.listdir(path), key=str.lower):
            if name.startswith("."):
                continue
            full = os.path.join(path, name)
            if os.path.isdir(full):
                out["dirs"].append(name)
            else:
                try:
                    out["files"].append({"name": name, "size": os.path.getsize(full)})
                except Exception:
                    out["files"].append({"name": name, "size": 0})
    except Exception as e:
        out["error"] = str(e)
    return out


# ---- offline video download (yt-dlp) ----
def ytdl_worker(url):
    _YTDL.update(status="running", line="starting…", file="")
    ytdlp = which("yt-dlp") or which("yt-dlp_linux")
    if not ytdlp:
        _YTDL.update(status="error", line="yt-dlp not installed")
        return
    out_tmpl = os.path.join(VIDEO_DIR, "%(title).80s.%(ext)s")
    # prefer a single progressive mp4 so no ffmpeg merge is needed
    cmd = [ytdlp, "-f", "best[ext=mp4]/mp4/best", "-o", out_tmpl,
           "--no-playlist", "--newline", "--restrict-filenames", url]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        last = ""
        for line in p.stdout:
            line = line.strip()
            if line:
                last = line
                _YTDL.update(line=line)
            if "Destination:" in line:
                _YTDL["file"] = os.path.basename(line.split("Destination:", 1)[1].strip())
        p.wait()
        if p.returncode == 0:
            _YTDL.update(status="done", line="saved for offline viewing")
        else:
            _YTDL.update(status="error", line=last or "download failed")
    except Exception as e:
        _YTDL.update(status="error", line=str(e))


def list_videos():
    vids = []
    for f in sorted(glob.glob(os.path.join(VIDEO_DIR, "*")), key=os.path.getmtime, reverse=True):
        if os.path.isfile(f):
            vids.append({"name": os.path.basename(f), "size": os.path.getsize(f)})
    return vids


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        path = u.path
        if path == "/" or path == "":
            return self._serve_file(os.path.join(WEB, "index.html"))
        if path.startswith("/static/"):
            return self._serve_file(os.path.join(WEB, path[len("/static/"):]))
        if path == "/api/sys":
            return self._send(200, {
                "model": detect_model(), "battery": read_battery(),
                "online": is_online(), "gps": gps_fix(), "time": time.time()})
        if path == "/api/fs":
            return self._send(200, list_dir(unquote(q.get("path", [HOME])[0])))
        if path == "/api/videos":
            return self._send(200, {"dir": VIDEO_DIR, "videos": list_videos()})
        if path == "/api/ytdl/status":
            return self._send(200, dict(_YTDL))
        if path.startswith("/video/"):
            return self._serve_file(os.path.join(VIDEO_DIR, unquote(path[len("/video/"):])),
                                    download=False)
        return self._send(404, {"error": "not found"})

    # ---------- POST ----------
    def do_POST(self):
        u = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except Exception:
            data = {}
        path = u.path
        if path == "/api/chat":
            return self._chat(data)
        if path == "/api/launch":
            ok, msg = launch_app(data.get("app", ""))
            return self._send(200 if ok else 500, {"ok": ok, "msg": msg})
        if path == "/api/open":
            return self._send(200, {"ok": open_path(data.get("path", ""))})
        if path == "/api/ytdl":
            if _YTDL["status"] == "running":
                return self._send(200, {"ok": False, "msg": "a download is already running"})
            url = (data.get("url") or "").strip()
            if not url:
                return self._send(200, {"ok": False, "msg": "no URL"})
            threading.Thread(target=ytdl_worker, args=(url,), daemon=True).start()
            return self._send(200, {"ok": True})
        if path == "/api/power":
            act = data.get("action")
            if act == "poweroff":
                subprocess.Popen(["sh", "-c", "systemctl poweroff || poweroff"])
            elif act == "reboot":
                subprocess.Popen(["sh", "-c", "systemctl reboot || reboot"])
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})

    def _chat(self, data):
        model = detect_model()
        if not model:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "no model — start Ollama and pull one"}).encode())
            return
        payload = {"model": model, "messages": data.get("messages", []),
                   "stream": True, "options": {"temperature": 0.4}}
        if data.get("system"):
            payload["messages"] = [{"role": "system", "content": data["system"]}] + payload["messages"]
        try:
            req = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            with urllib.request.urlopen(req, timeout=180) as r:
                for line in r:
                    if not line.strip():
                        continue
                    try:
                        j = json.loads(line)
                    except Exception:
                        continue
                    tok = j.get("message", {}).get("content", "")
                    out = {"t": tok, "done": bool(j.get("done"))}
                    try:
                        self.wfile.write((json.dumps(out) + "\n").encode())
                        self.wfile.flush()
                    except Exception:
                        return
                    if j.get("done"):
                        return
        except Exception as e:
            try:
                self.wfile.write(json.dumps({"error": str(e)}).encode())
            except Exception:
                pass

    def _serve_file(self, fpath, download=False):
        if not os.path.isfile(fpath):
            return self._send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(fpath)[0] or "application/octet-stream"
        try:
            with open(fpath, "rb") as f:
                body = f.read()
        except Exception:
            return self._send(500, {"error": "read failed"})
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"AIOS5 server on http://127.0.0.1:{PORT}  (web: {WEB})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
