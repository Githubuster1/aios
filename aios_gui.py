#!/usr/bin/env python3
"""AIOS GUI — a simple fullscreen graphical OS front-end.
Boots into X, talks to a local Ollama model, and bundles games + an offline
survival kit. Pure Python + Tkinter (no heavy deps). Offline-first.
See https://github.com/Githubuster1/aios"""
import os, sys, json, time, math, threading, queue, glob, datetime, urllib.request
import tkinter as tk
from tkinter import font as tkfont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import aios_survival as SV
except Exception: SV = None
try: import aios_gps as GPSMOD
except Exception: GPSMOD = None
try: import aios_fun as FUN
except Exception: FUN = None

VERSION = "2.0"
OLLAMA = os.environ.get("AIOS_OLLAMA", "http://127.0.0.1:11434")
MODEL = os.environ.get("AIOS_MODEL", "")
STATE_DIR = os.path.join(os.path.expanduser("~"), ".config", "aios")
os.makedirs(STATE_DIR, exist_ok=True)

# palette
BG = "#0a0d17"; PANEL = "#121726"; CARD = "#1a2033"; FG = "#e8ecf5"
MUTED = "#8b93a7"; ACCENT = "#4b8ef1"; GOOD = "#49d08b"; WARN = "#f1c24b"; BAD = "#f16b6b"
MONO = ("DejaVu Sans Mono", 12)

def load_json(name, default):
    try:
        return json.load(open(os.path.join(STATE_DIR, name)))
    except Exception:
        return default

def save_json(name, data):
    try:
        json.dump(data, open(os.path.join(STATE_DIR, name), "w"))
    except Exception:
        pass

# ---------------------------------------------------------------- system reads
def read_battery():
    base = "/sys/class/power_supply"
    try:
        for b in sorted(glob.glob(base + "/BAT*")):
            cap = open(os.path.join(b, "capacity")).read().strip()
            status = ""
            try: status = open(os.path.join(b, "status")).read().strip()
            except Exception: pass
            return int(cap), status
    except Exception:
        pass
    return None, None

def ollama_models():
    try:
        req = urllib.request.Request(OLLAMA + "/api/tags")
        with urllib.request.urlopen(req, timeout=2) as r:
            return [m["name"] for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return None

def pick_model(models):
    if MODEL and (not models or MODEL in models):
        return MODEL
    if not models:
        return ""
    for p in ("qwen3:4b", "qwen3:1.7b", "llama3.2", "qwen2.5:3b", "qwen2.5:1.5b", "qwen2.5:0.5b"):
        for m in models:
            if m.startswith(p):
                return m
    return models[0]

# ================================================================ main app
class AIOS(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AIOS")
        self.configure(bg=BG)
        try:
            self.attributes("-fullscreen", True)
        except Exception:
            pass
        # also set explicit full geometry so it fills the screen even with no WM
        try:
            self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
        except Exception:
            self.geometry("1024x640")
        self.bind("<F11>", lambda e: self.attributes("-fullscreen",
                 not self.attributes("-fullscreen")))
        self.bind("<Escape>", lambda e: self._esc())
        self.model = ""
        self.gps = {}           # {lat, lon, source}
        self.waypoints = load_json("waypoints.json", {})
        self.tzoff = -time.timezone / 3600 + (3600 if time.localtime().tm_isdst else 0) / 3600
        self._after_ids = []
        self._build()
        self._tick()
        threading.Thread(target=self._detect_model, daemon=True).start()
        threading.Thread(target=self._gps_loop, daemon=True).start()

    # -------- layout
    def _build(self):
        bar = tk.Frame(self, bg=PANEL, height=46); bar.pack(side="top", fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="  ◆ AIOS", bg=PANEL, fg=ACCENT,
                 font=("DejaVu Sans", 16, "bold")).pack(side="left")
        self.status = tk.Label(bar, text="", bg=PANEL, fg=MUTED, font=("DejaVu Sans Mono", 12))
        self.status.pack(side="right", padx=14)

        body = tk.Frame(self, bg=BG); body.pack(side="top", fill="both", expand=True)
        side = tk.Frame(body, bg=PANEL, width=150); side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.main = tk.Frame(body, bg=BG); self.main.pack(side="left", fill="both", expand=True)

        self._navbtns = {}
        for name in ("Chat", "Games", "Survival", "Signal", "Settings"):
            b = tk.Button(side, text=name, bg=PANEL, fg=FG, bd=0, font=("DejaVu Sans", 13),
                          activebackground=CARD, activeforeground=FG, anchor="w", padx=18,
                          command=lambda n=name: self.show(n))
            b.pack(side="top", fill="x", ipady=10)
            self._navbtns[name] = b
        tk.Button(side, text="Power off", bg=PANEL, fg=BAD, bd=0, font=("DejaVu Sans", 12),
                  activebackground=CARD, anchor="w", padx=18,
                  command=self._poweroff).pack(side="bottom", fill="x", ipady=8)
        tk.Button(side, text="Exit to terminal", bg=PANEL, fg=MUTED, bd=0,
                  font=("DejaVu Sans", 11), activebackground=CARD, anchor="w", padx=18,
                  command=self._exit_term).pack(side="bottom", fill="x", ipady=8)
        self.show("Chat")

    def _clear_main(self):
        for a in self._after_ids:
            try: self.after_cancel(a)
            except Exception: pass
        self._after_ids = []
        self.unbind("<Key>")
        for w in self.main.winfo_children():
            w.destroy()

    def show(self, name):
        self._clear_main()
        for n, b in self._navbtns.items():
            b.configure(bg=(CARD if n == name else PANEL))
        getattr(self, "panel_" + name.lower())()

    def after_tracked(self, ms, fn):
        a = self.after(ms, fn); self._after_ids.append(a); return a

    # -------- status bar tick
    def _tick(self):
        now = time.strftime("%a %d %b  %H:%M:%S")
        cap, st = read_battery()
        if cap is not None:
            icon = "⚡" if st == "Charging" else "▮"
            bt = f"{icon} {cap}%"
        else:
            bt = "▮ AC"
        g = ""
        if self.gps.get("lat") is not None:
            g = f"  📍 {self.gps['lat']:.3f},{self.gps['lon']:.3f}"
        m = f"  ⬢ {self.model or '…'}"
        self.status.configure(text=f"{bt}{g}{m}   {now}")
        self.after(1000, self._tick)

    def _detect_model(self):
        models = ollama_models()
        self.model = pick_model(models) if models else ""
        if not models:
            self.model = ""

    def _gps_loop(self):
        if not GPSMOD:
            return
        lf = load_json("lastfix.json", None)
        if lf and "lat" in lf:
            self.gps = lf
        while True:
            try:
                if GPSMOD.gps_has_device() or GPSMOD._gpsd_running():
                    fx = GPSMOD._gpsd_fix() or GPSMOD._serial_fix()
                    if fx:
                        self.gps = fx
            except Exception:
                pass
            time.sleep(6)

    def _esc(self):
        if self.attributes("-fullscreen"):
            self.attributes("-fullscreen", False)

    def _poweroff(self):
        if self._confirm("Power off the machine?"):
            os.system("systemctl poweroff || poweroff")

    def _exit_term(self):
        if self._confirm("Quit the GUI to a terminal?"):
            self.destroy()

    def _confirm(self, msg):
        win = tk.Toplevel(self, bg=CARD); win.transient(self); win.grab_set()
        win.title(""); tk.Label(win, text=msg, bg=CARD, fg=FG, font=("DejaVu Sans", 14),
                                padx=24, pady=18).pack()
        res = {"ok": False}
        row = tk.Frame(win, bg=CARD); row.pack(pady=10)
        tk.Button(row, text="Yes", bg=BAD, fg="#fff", bd=0, padx=18, pady=6,
                  command=lambda: (res.__setitem__("ok", True), win.destroy())).pack(side="left", padx=8)
        tk.Button(row, text="No", bg=PANEL, fg=FG, bd=0, padx=18, pady=6,
                  command=win.destroy).pack(side="left", padx=8)
        self.wait_window(win)
        return res["ok"]

    def _cover(self, win):
        try:
            win.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
            win.overrideredirect(True)
            win.focus_force()
        except Exception:
            pass

    def _card(self, parent, title):
        c = tk.Frame(parent, bg=CARD, padx=16, pady=14)
        if title:
            tk.Label(c, text=title, bg=CARD, fg=ACCENT, font=("DejaVu Sans", 14, "bold")).pack(anchor="w")
        return c

    # ============================================================ CHAT
    def panel_chat(self):
        wrap = tk.Frame(self.main, bg=BG); wrap.pack(fill="both", expand=True, padx=16, pady=16)
        self.chatlog = tk.Text(wrap, bg=PANEL, fg=FG, bd=0, wrap="word",
                               font=MONO, insertbackground=FG, padx=14, pady=12)
        self.chatlog.pack(fill="both", expand=True)
        self.chatlog.tag_config("you", foreground=ACCENT)
        self.chatlog.tag_config("ai", foreground=GOOD)
        self.chatlog.tag_config("sys", foreground=MUTED)
        self.chatlog.configure(state="disabled")
        row = tk.Frame(wrap, bg=BG); row.pack(fill="x", pady=(10, 0))
        self.chatentry = tk.Entry(row, bg=CARD, fg=FG, bd=0, font=MONO, insertbackground=FG)
        self.chatentry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        self.chatentry.bind("<Return>", lambda e: self._send())
        tk.Button(row, text="Send", bg=ACCENT, fg="#fff", bd=0, font=("DejaVu Sans", 12, "bold"),
                  padx=20, command=self._send).pack(side="right")
        self.messages = []
        self._chatq = queue.Queue()
        if not hasattr(self, "_greeted"):
            self._greeted = True
        self._log("sys", f"AIOS v{VERSION}. " + ("Talking to your local model offline." if True else ""))
        self._log("sys", "Type below. If no model is loaded, start Ollama and pull one.\n")
        self.chatentry.focus_set()

    def _log(self, tag, text):
        self.chatlog.configure(state="normal")
        self.chatlog.insert("end", text + "\n", tag)
        self.chatlog.see("end"); self.chatlog.configure(state="disabled")

    def _send(self):
        text = self.chatentry.get().strip()
        if not text:
            return
        self.chatentry.delete(0, "end")
        self._log("you", "you ▸ " + text)
        self.messages.append({"role": "user", "content": text})
        if not self.model:
            self._log("sys", "(no model found — is Ollama running with a model pulled?)")
            return
        self.chatlog.configure(state="normal"); self.chatlog.insert("end", "ai  ▸ ", "ai")
        self.chatlog.configure(state="disabled")
        threading.Thread(target=self._stream, args=(list(self.messages),), daemon=True).start()
        self._pump()

    def _stream(self, msgs):
        try:
            payload = {"model": self.model, "messages": msgs, "stream": True,
                       "options": {"temperature": 0.4}}
            req = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
            acc = []
            with urllib.request.urlopen(req, timeout=120) as r:
                for line in r:
                    if not line.strip():
                        continue
                    try: j = json.loads(line)
                    except Exception: continue
                    tok = j.get("message", {}).get("content", "")
                    if tok:
                        acc.append(tok); self._chatq.put(("tok", tok))
                    if j.get("done"):
                        break
            self._chatq.put(("done", "".join(acc)))
        except Exception as e:
            self._chatq.put(("err", str(e)))

    def _pump(self):
        try:
            while True:
                kind, val = self._chatq.get_nowait()
                self.chatlog.configure(state="normal")
                if kind == "tok":
                    self.chatlog.insert("end", val, "ai")
                elif kind == "done":
                    self.chatlog.insert("end", "\n\n", "ai")
                    self.messages.append({"role": "assistant", "content": val})
                    self.chatlog.configure(state="disabled"); self.chatlog.see("end")
                    return
                elif kind == "err":
                    self.chatlog.insert("end", f"\n(connection error: {val})\n\n", "sys")
                    self.chatlog.configure(state="disabled"); self.chatlog.see("end")
                    return
                self.chatlog.see("end"); self.chatlog.configure(state="disabled")
        except queue.Empty:
            pass
        self.after_tracked(40, self._pump)

    # ============================================================ GAMES
    def panel_games(self):
        wrap = tk.Frame(self.main, bg=BG); wrap.pack(fill="both", expand=True, padx=24, pady=24)
        tk.Label(wrap, text="Arcade", bg=BG, fg=FG, font=("DejaVu Sans", 20, "bold")).pack(anchor="w")
        grid = tk.Frame(wrap, bg=BG); grid.pack(anchor="w", pady=16)
        games = [("🐍 Snake", self.game_snake), ("🔢 2048", self.game_2048),
                 ("⭕ Tic-Tac-Toe", self.game_ttt), ("🔤 Hangman", self.game_hangman)]
        for i, (label, fn) in enumerate(games):
            tk.Button(grid, text=label, bg=CARD, fg=FG, bd=0, font=("DejaVu Sans", 15),
                      width=16, height=4, activebackground=ACCENT, activeforeground="#fff",
                      command=fn).grid(row=i // 2, column=i % 2, padx=10, pady=10)

    def _game_shell(self, title):
        self._clear_main()
        top = tk.Frame(self.main, bg=BG); top.pack(fill="x", padx=16, pady=10)
        tk.Button(top, text="‹ Back", bg=PANEL, fg=FG, bd=0, padx=12, pady=4,
                  command=lambda: self.show("Games")).pack(side="left")
        self.gstatus = tk.Label(top, text=title, bg=BG, fg=MUTED, font=("DejaVu Sans", 13))
        self.gstatus.pack(side="left", padx=16)
        return tk.Frame(self.main, bg=BG)

    # ---- Snake
    def game_snake(self):
        frame = self._game_shell("Snake — arrows, eat the food"); frame.pack(fill="both", expand=True)
        W, H, CELL = 28, 20, 22
        cv = tk.Canvas(frame, width=W * CELL, height=H * CELL, bg=PANEL, highlightthickness=0)
        cv.pack(pady=10)
        st = {"body": [(W // 2, H // 2)], "dx": 1, "dy": 0, "food": (5, 5), "score": 0, "dead": False, "speed": 130}
        import random
        st["food"] = (random.randint(0, W - 1), random.randint(0, H - 1))
        def setdir(dx, dy):
            if (dx, dy) != (-st["dx"], -st["dy"]):
                st["dx"], st["dy"] = dx, dy
        self.bind("<Key>", lambda e: (
            setdir(0, -1) if e.keysym in ("Up", "w") else
            setdir(0, 1) if e.keysym in ("Down", "s") else
            setdir(-1, 0) if e.keysym in ("Left", "a") else
            setdir(1, 0) if e.keysym in ("Right", "d") else None))
        def step():
            if st["dead"]:
                return
            hx, hy = st["body"][-1]; nx, ny = hx + st["dx"], hy + st["dy"]
            if nx < 0 or nx >= W or ny < 0 or ny >= H or (nx, ny) in st["body"]:
                st["dead"] = True
                cv.create_text(W * CELL / 2, H * CELL / 2, fill=BAD,
                               font=("DejaVu Sans", 22, "bold"),
                               text=f"Game over — {st['score']}\n(press Back)")
                return
            st["body"].append((nx, ny))
            if (nx, ny) == st["food"]:
                st["score"] += 1; st["speed"] = max(60, st["speed"] - 3)
                while True:
                    st["food"] = (random.randint(0, W - 1), random.randint(0, H - 1))
                    if st["food"] not in st["body"]:
                        break
            else:
                st["body"].pop(0)
            cv.delete("all")
            fx, fy = st["food"]
            cv.create_oval(fx * CELL + 3, fy * CELL + 3, fx * CELL + CELL - 3, fy * CELL + CELL - 3, fill=BAD, width=0)
            for i, (x, y) in enumerate(st["body"]):
                col = GOOD if i == len(st["body"]) - 1 else "#2f9e6a"
                cv.create_rectangle(x * CELL + 1, y * CELL + 1, x * CELL + CELL - 1, y * CELL + CELL - 1, fill=col, width=0)
            self.gstatus.configure(text=f"Snake — score {st['score']}")
            self.after_tracked(st["speed"], step)
        self.after_tracked(300, step)

    # ---- 2048
    def game_2048(self):
        frame = self._game_shell("2048 — arrows to merge"); frame.pack(fill="both", expand=True)
        import random
        g = [[0] * 4 for _ in range(4)]; sc = {"v": 0}
        wrap = tk.Frame(frame, bg=PANEL, padx=10, pady=10); wrap.pack(pady=16)
        cells = [[tk.Label(wrap, text="", width=5, height=2, bg=CARD, fg=FG,
                           font=("DejaVu Sans", 20, "bold")) for _ in range(4)] for _ in range(4)]
        for r in range(4):
            for c in range(4):
                cells[r][c].grid(row=r, column=c, padx=5, pady=5)
        def add():
            e = [(r, c) for r in range(4) for c in range(4) if not g[r][c]]
            if e:
                r, c = random.choice(e); g[r][c] = 4 if random.random() < 0.1 else 2
        def draw():
            for r in range(4):
                for c in range(4):
                    v = g[r][c]
                    cells[r][c].configure(text=str(v) if v else "",
                                          bg=CARD if not v else ("#394267" if v < 64 else ACCENT),
                                          fg=FG if v < 64 else "#fff")
            self.gstatus.configure(text=f"2048 — score {sc['v']}")
        slide = FUN._2048_slide if FUN else None
        def move(d):
            if not slide:
                return
            before = [row[:] for row in g]
            if d in ("Left", "Right"):
                for r in range(4):
                    row = g[r][::-1] if d == "Right" else g[r]
                    new, gained = slide(row); sc["v"] += gained
                    g[r] = new[::-1] if d == "Right" else new
            else:
                for c in range(4):
                    col = [g[r][c] for r in range(4)]
                    col = col[::-1] if d == "Down" else col
                    new, gained = slide(col); sc["v"] += gained
                    new = new[::-1] if d == "Down" else new
                    for r in range(4):
                        g[r][c] = new[r]
            if g != before:
                add()
            draw()
            if any(2048 in row for row in g):
                self.gstatus.configure(text=f"2048 — you win! score {sc['v']}")
        self.bind("<Key>", lambda e: move(e.keysym) if e.keysym in ("Left", "Right", "Up", "Down") else None)
        add(); add(); draw()

    # ---- Tic-Tac-Toe
    def game_ttt(self):
        frame = self._game_shell("Tic-Tac-Toe — you are X"); frame.pack(fill="both", expand=True)
        b = [""] * 9
        wrap = tk.Frame(frame, bg=BG); wrap.pack(pady=16)
        btns = []
        def wins(p):
            L = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
            return any(all(b[i] == p for i in t) for t in L)
        def ai():
            import random
            for p in ("O", "X"):
                for i in range(9):
                    if not b[i]:
                        b[i] = p
                        if wins(p): b[i] = "O"; return
                        b[i] = ""
            for i in (4, 0, 2, 6, 8, 1, 3, 5, 7):
                if not b[i]: b[i] = "O"; return
        def refresh():
            for i in range(9):
                btns[i].configure(text=b[i], fg=ACCENT if b[i] == "X" else BAD)
        def done(msg):
            self.gstatus.configure(text="Tic-Tac-Toe — " + msg)
        def click(i):
            if b[i] or wins("X") or wins("O"):
                return
            b[i] = "X"; refresh()
            if wins("X"): done("you win!"); return
            if "" not in b: done("draw"); return
            ai(); refresh()
            if wins("O"): done("AIOS wins"); return
            if "" not in b: done("draw")
        for i in range(9):
            bt = tk.Button(wrap, text="", width=4, height=2, bg=CARD, fg=FG,
                           font=("DejaVu Sans", 26, "bold"), bd=0, activebackground=PANEL,
                           command=lambda i=i: click(i))
            bt.grid(row=i // 3, column=i % 3, padx=5, pady=5); btns.append(bt)

    # ---- Hangman
    def game_hangman(self):
        frame = self._game_shell("Hangman"); frame.pack(fill="both", expand=True)
        import random
        words = FUN._WORDS if FUN else ["python", "offline", "survival"]
        word = random.choice(words); guessed = set(); wrong = {"n": 0}; MAXW = 7
        disp = tk.Label(frame, text="", bg=BG, fg=GOOD, font=("DejaVu Sans Mono", 30, "bold")); disp.pack(pady=20)
        info = tk.Label(frame, text="", bg=BG, fg=MUTED, font=("DejaVu Sans", 14)); info.pack()
        kbframe = tk.Frame(frame, bg=BG); kbframe.pack(pady=16)
        kbtns = {}
        def refresh():
            disp.configure(text=" ".join(ch.upper() if ch in guessed else "_" for ch in word))
            info.configure(text=f"wrong: {wrong['n']}/{MAXW}")
            if all(ch in guessed for ch in word):
                self.gstatus.configure(text="Hangman — solved! 🎉"); info.configure(text="You got it!")
            elif wrong["n"] >= MAXW:
                self.gstatus.configure(text="Hangman — out of guesses")
                disp.configure(text=word.upper(), fg=BAD)
        def guess(ch):
            if ch in guessed or wrong["n"] >= MAXW or all(c in guessed for c in word):
                return
            guessed.add(ch)
            if ch not in word:
                wrong["n"] += 1
            kbtns[ch].configure(state="disabled",
                                bg=(GOOD if ch in word else BAD))
            refresh()
        letters = "abcdefghijklmnopqrstuvwxyz"
        for i, ch in enumerate(letters):
            bt = tk.Button(kbframe, text=ch.upper(), width=3, bg=CARD, fg=FG, bd=0,
                           font=("DejaVu Sans", 12), command=lambda c=ch: guess(c))
            bt.grid(row=i // 9, column=i % 9, padx=3, pady=3); kbtns[ch] = bt
        refresh()

    # ============================================================ SURVIVAL
    def panel_survival(self):
        wrap = tk.Frame(self.main, bg=BG); wrap.pack(fill="both", expand=True, padx=24, pady=20)
        tk.Label(wrap, text="Survival kit", bg=BG, fg=FG, font=("DejaVu Sans", 20, "bold")).pack(anchor="w")
        tk.Label(wrap, text="Everything here works with no internet and no signal.",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(anchor="w", pady=(2, 10))
        grid = tk.Frame(wrap, bg=BG); grid.pack(anchor="w")
        tiles = [("☀ Sun & Moon", self.sv_sun), ("🧭 GPS & waypoints", self.sv_gps),
                 ("🌡 Field math", self.sv_math), ("🩺 Medical ID", self.sv_medical),
                 ("✓ Checklists", self.sv_checklist), ("🔋 Power saver", self.sv_power)]
        for i, (label, fn) in enumerate(tiles):
            tk.Button(grid, text=label, bg=CARD, fg=FG, bd=0, font=("DejaVu Sans", 14),
                      width=18, height=3, activebackground=ACCENT, activeforeground="#fff",
                      command=fn).grid(row=i // 3, column=i % 3, padx=10, pady=10)

    def _sv_shell(self, title):
        self._clear_main()
        top = tk.Frame(self.main, bg=BG); top.pack(fill="x", padx=16, pady=10)
        tk.Button(top, text="‹ Back", bg=PANEL, fg=FG, bd=0, padx=12, pady=4,
                  command=lambda: self.show("Survival")).pack(side="left")
        tk.Label(top, text=title, bg=BG, fg=ACCENT, font=("DejaVu Sans", 16, "bold")).pack(side="left", padx=16)
        f = tk.Frame(self.main, bg=BG); f.pack(fill="both", expand=True, padx=24, pady=10)
        return f

    def _latlon(self):
        if self.gps.get("lat") is not None:
            return self.gps["lat"], self.gps["lon"]
        man = load_json("manual_loc.json", None)
        if man:
            return man["lat"], man["lon"]
        return None

    def sv_sun(self):
        f = self._sv_shell("Sun & Moon")
        out = tk.Label(f, bg=BG, fg=FG, font=("DejaVu Sans Mono", 15), justify="left"); out.pack(anchor="w", pady=10)
        def refresh():
            ll = self._latlon()
            if not SV:
                out.configure(text="survival module missing"); return
            today = datetime.date.today()
            name, illum, age = SV.moon_phase(today)
            lines = []
            if ll:
                t = SV.sun_times(ll[0], ll[1], today, self.tzoff)
                if t.get("polar") == "night":
                    lines.append("Polar night — sun does not rise today.")
                elif t.get("polar") == "day":
                    lines.append("Midnight sun — sun does not set today.")
                else:
                    lines += [f"Sunrise     {t['sunrise']}", f"Solar noon  {t['solar_noon']}",
                              f"Sunset      {t['sunset']}",
                              f"Daylight    {t['daylight_min']//60}h {t['daylight_min']%60}m"]
                    ss = t.get("_sunset_dt")
                    if ss:
                        mins = SV.minutes_until(ss, datetime.datetime.now())
                        if mins > 0:
                            lines.append(f"Until dark  {mins//60}h {mins%60}m")
                        else:
                            lines.append("After sunset.")
                lines.append(f"\nLocation    {ll[0]:.3f}, {ll[1]:.3f}")
            else:
                lines.append("No location yet. Set one in GPS & waypoints,\nor plug in a GPS receiver.")
            lines.append(f"\nMoon        {name}  ({illum*100:.0f}% lit)")
            out.configure(text="\n".join(lines))
            self.after_tracked(30000, refresh)
        refresh()

    def sv_gps(self):
        f = self._sv_shell("GPS & waypoints")
        info = tk.Label(f, bg=BG, fg=FG, font=("DejaVu Sans Mono", 14), justify="left"); info.pack(anchor="w")
        wpf = tk.Frame(f, bg=BG); wpf.pack(anchor="w", pady=10, fill="x")
        def refresh():
            ll = self._latlon()
            src = self.gps.get("source", "manual" if load_json("manual_loc.json", None) else "—")
            info.configure(text=(f"Position: {ll[0]:.5f}, {ll[1]:.5f}   (source: {src})" if ll
                                 else "No fix. Plug in a USB GPS or set a manual location below."))
            for w in wpf.winfo_children():
                w.destroy()
            if self.waypoints:
                tk.Label(wpf, text="Waypoints:", bg=BG, fg=ACCENT, font=("DejaVu Sans", 13, "bold")).pack(anchor="w")
            for nm, (la, lo) in self.waypoints.items():
                txt = f"  {nm}:  {la:.4f}, {lo:.4f}"
                if ll and GPSMOD:
                    d = GPSMOD.haversine(ll, (la, lo)); br = GPSMOD.bearing(ll, (la, lo))
                    txt += f"   →  {GPSMOD.fmt_dist(d)} {GPSMOD.compass(br)} ({br:.0f}°)"
                tk.Label(wpf, text=txt, bg=BG, fg=FG, font=("DejaVu Sans Mono", 12)).pack(anchor="w")
        row = tk.Frame(f, bg=BG); row.pack(anchor="w", pady=12)
        tk.Label(row, text="Set location (lat,lon):", bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(side="left")
        e = tk.Entry(row, bg=CARD, fg=FG, bd=0, font=MONO, width=20, insertbackground=FG); e.pack(side="left", padx=8, ipady=4)
        def setloc():
            try:
                la, lo = [float(x) for x in e.get().replace(" ", "").split(",")]
                save_json("manual_loc.json", {"lat": la, "lon": lo})
                self.gps = {"lat": la, "lon": lo, "source": "manual"}
                save_json("lastfix.json", self.gps); refresh()
            except Exception:
                info.configure(text="format: 44.43,26.10")
        tk.Button(row, text="Set", bg=ACCENT, fg="#fff", bd=0, padx=14, command=setloc).pack(side="left")
        row2 = tk.Frame(f, bg=BG); row2.pack(anchor="w")
        tk.Label(row2, text="Save current as:", bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(side="left")
        e2 = tk.Entry(row2, bg=CARD, fg=FG, bd=0, font=MONO, width=14, insertbackground=FG); e2.pack(side="left", padx=8, ipady=4)
        def savewp():
            ll = self._latlon()
            if ll and e2.get().strip():
                self.waypoints[e2.get().strip()] = [ll[0], ll[1]]
                save_json("waypoints.json", self.waypoints); e2.delete(0, "end"); refresh()
        tk.Button(row2, text="Save", bg=CARD, fg=FG, bd=0, padx=14, command=savewp).pack(side="left")
        refresh()

    def sv_math(self):
        f = self._sv_shell("Field math")
        res = tk.Label(f, bg=BG, fg=GOOD, font=("DejaVu Sans Mono", 15), justify="left"); res.pack(anchor="w", pady=(0, 14))
        def mkrow(label, fields):
            r = tk.Frame(f, bg=BG); r.pack(anchor="w", pady=4)
            tk.Label(r, text=label, bg=BG, fg=FG, font=("DejaVu Sans", 12), width=16, anchor="w").pack(side="left")
            ents = []
            for ph in fields:
                tk.Label(r, text=ph, bg=BG, fg=MUTED, font=("DejaVu Sans", 11)).pack(side="left", padx=(6, 2))
                e = tk.Entry(r, bg=CARD, fg=FG, bd=0, font=MONO, width=7, insertbackground=FG); e.pack(side="left", ipady=3); ents.append(e)
            return r, ents
        _, wc = mkrow("Wind chill", ["temp°C", "wind km/h"])
        tk.Button(wc[-1].master, text="=", bg=ACCENT, fg="#fff", bd=0, padx=10,
                  command=lambda: res.configure(text=f"Wind chill: {SV.wind_chill(float(wc[0].get()), float(wc[1].get()))} °C")).pack(side="left", padx=8)
        _, hi = mkrow("Heat index", ["temp°C", "humid %"])
        tk.Button(hi[-1].master, text="=", bg=ACCENT, fg="#fff", bd=0, padx=10,
                  command=lambda: res.configure(text=f"Heat index: {SV.heat_index(float(hi[0].get()), float(hi[1].get()))} °C")).pack(side="left", padx=8)
        _, rt = mkrow("Rationing", ["have", "per day"])
        tk.Button(rt[-1].master, text="=", bg=ACCENT, fg="#fff", bd=0, padx=10,
                  command=lambda: res.configure(text=f"Lasts: {SV.ration(float(rt[0].get()), float(rt[1].get())):.1f} days")).pack(side="left", padx=8)
        _, dr = mkrow("Dead reckoning", ["head°", "km/h", "hours"])
        def dorr():
            ll = self._latlon() or (0.0, 0.0)
            la, lo, d = SV.dead_reckoning(ll[0], ll[1], float(dr[0].get()), float(dr[1].get()), float(dr[2].get()))
            res.configure(text=f"After {d:.1f} km: {la:.4f}, {lo:.4f}")
        tk.Button(dr[-1].master, text="=", bg=ACCENT, fg="#fff", bd=0, padx=10, command=dorr).pack(side="left", padx=8)
        tk.Label(f, text="Rules of thumb: ~3 L water/day, ~2000 kcal/day.", bg=BG, fg=MUTED,
                 font=("DejaVu Sans", 11)).pack(anchor="w", pady=(16, 0))

    def sv_medical(self):
        f = self._sv_shell("Medical ID")
        data = load_json("medical.json", {"Name": "", "Blood type": "", "Allergies": "",
                                          "Medications": "", "Conditions": "", "Emergency contact": ""})
        ents = {}
        for k in ("Name", "Blood type", "Allergies", "Medications", "Conditions", "Emergency contact"):
            r = tk.Frame(f, bg=BG); r.pack(anchor="w", pady=5, fill="x")
            tk.Label(r, text=k, bg=BG, fg=ACCENT, font=("DejaVu Sans", 12), width=16, anchor="w").pack(side="left")
            e = tk.Entry(r, bg=CARD, fg=FG, bd=0, font=MONO, width=46, insertbackground=FG)
            e.insert(0, data.get(k, "")); e.pack(side="left", ipady=4); ents[k] = e
        def save():
            save_json("medical.json", {k: e.get() for k, e in ents.items()})
            saved.configure(text="saved ✓")
        tk.Button(f, text="Save", bg=ACCENT, fg="#fff", bd=0, padx=20, pady=6, command=save).pack(anchor="w", pady=14)
        saved = tk.Label(f, text="", bg=BG, fg=GOOD, font=("DejaVu Sans", 12)); saved.pack(anchor="w")

    def sv_checklist(self):
        f = self._sv_shell("Checklists")
        data = load_json("checklist.json", {"items": [
            ["Water (3L/person/day)", False], ["Food / rations", False], ["First-aid kit", False],
            ["Flashlight + batteries", False], ["Power bank charged", False], ["Warm layers", False],
            ["Lighter / matches", False], ["Documents + cash", False]]})
        box = tk.Frame(f, bg=BG); box.pack(anchor="w", fill="both", expand=True)
        def redraw():
            for w in box.winfo_children():
                w.destroy()
            for idx, (txt, done) in enumerate(data["items"]):
                r = tk.Frame(box, bg=BG); r.pack(anchor="w", fill="x")
                v = tk.IntVar(value=1 if done else 0)
                def toggle(i=idx, var=v):
                    data["items"][i][1] = bool(var.get()); save_json("checklist.json", data)
                tk.Checkbutton(r, text=txt, variable=v, command=toggle, bg=BG, fg=FG,
                               selectcolor=CARD, activebackground=BG, activeforeground=FG,
                               font=("DejaVu Sans", 13)).pack(side="left", anchor="w")
        addr = tk.Frame(f, bg=BG); addr.pack(anchor="w", pady=10)
        e = tk.Entry(addr, bg=CARD, fg=FG, bd=0, font=MONO, width=30, insertbackground=FG); e.pack(side="left", ipady=4)
        def add():
            if e.get().strip():
                data["items"].append([e.get().strip(), False]); save_json("checklist.json", data)
                e.delete(0, "end"); redraw()
        tk.Button(addr, text="Add item", bg=ACCENT, fg="#fff", bd=0, padx=14, command=add).pack(side="left", padx=8)
        redraw()

    def sv_power(self):
        f = self._sv_shell("Power saver")
        cap, st = read_battery()
        info = tk.Label(f, bg=BG, fg=FG, font=("DejaVu Sans Mono", 15), justify="left"); info.pack(anchor="w", pady=10)
        info.configure(text=(f"Battery: {cap}%  ({st})" if cap is not None else "On AC power (no battery detected)."))
        tk.Label(f, text="Dim the screen and cut background work to stretch the battery:",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(anchor="w")
        row = tk.Frame(f, bg=BG); row.pack(anchor="w", pady=12)
        def dim(level):
            # try backlight via brightnessctl or sysfs
            os.system(f"brightnessctl set {level}% 2>/dev/null || "
                      f"(for b in /sys/class/backlight/*/; do echo {level} > $b/brightness 2>/dev/null; done)")
            info.configure(text=f"Brightness set toward {level}%.")
        for lvl in (15, 40, 70, 100):
            tk.Button(row, text=f"{lvl}%", bg=CARD, fg=FG, bd=0, padx=16, pady=8,
                      command=lambda l=lvl: dim(l)).pack(side="left", padx=6)
        tk.Label(f, text="Tip: lower brightness is the single biggest battery saver on a laptop.",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 11)).pack(anchor="w", pady=(16, 0))

    # ============================================================ SIGNAL
    def panel_signal(self):
        wrap = tk.Frame(self.main, bg=BG); wrap.pack(fill="both", expand=True, padx=24, pady=24)
        tk.Label(wrap, text="Signal & rescue", bg=BG, fg=FG, font=("DejaVu Sans", 20, "bold")).pack(anchor="w")
        tk.Label(wrap, text="Turn the screen into a light to be seen in the dark.",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(anchor="w", pady=(2, 14))
        grid = tk.Frame(wrap, bg=BG); grid.pack(anchor="w")
        tiles = [("🔦 Torch", lambda: self._fullscreen_light("torch")),
                 ("⚡ Strobe", lambda: self._fullscreen_light("strobe")),
                 ("🆘 SOS flash", lambda: self._fullscreen_light("sos")),
                 ("📻 Morse sender", self.sig_morse),
                 ("📍 Rescue beacon", self.sig_beacon)]
        for i, (label, fn) in enumerate(tiles):
            tk.Button(grid, text=label, bg=CARD, fg=FG, bd=0, font=("DejaVu Sans", 15),
                      width=16, height=4, activebackground=ACCENT, activeforeground="#fff",
                      command=fn).grid(row=i // 3, column=i % 3, padx=10, pady=10)

    def _fullscreen_light(self, mode, text=None):
        win = tk.Toplevel(self, bg="#ffffff"); win.attributes("-fullscreen", True); self._cover(win)
        lbl = tk.Label(win, text="tap / Esc to stop", bg="#ffffff", fg="#bbbbbb",
                       font=("DejaVu Sans", 14)); lbl.pack(expand=True)
        state = {"on": True, "job": None}
        def stop(*_):
            state["on"] = False
            if state["job"]:
                try: win.after_cancel(state["job"])
                except Exception: pass
            win.destroy()
        win.bind("<Escape>", stop); win.bind("<Button-1>", stop)
        if mode == "torch":
            return
        if mode == "strobe":
            def blink():
                if not state["on"]:
                    return
                cur = win.cget("bg")
                nb = "#000000" if cur == "#ffffff" else "#ffffff"
                win.configure(bg=nb); lbl.configure(bg=nb)
                state["job"] = win.after(90, blink)
            blink()
        if mode == "sos":
            if not SV:
                return
            seq = SV.morse_timeline(SV.SOS, unit=0.25)
            idx = {"i": 0}
            def run():
                if not state["on"]:
                    return
                if idx["i"] >= len(seq):
                    idx["i"] = 0
                on, dur = seq[idx["i"]]; idx["i"] += 1
                col = "#ffffff" if on else "#000000"
                win.configure(bg=col); lbl.configure(bg=col)
                state["job"] = win.after(int(dur * 1000), run)
            run()

    def sig_morse(self):
        f = self._sv_shell("Morse sender") if False else None
        self._clear_main()
        top = tk.Frame(self.main, bg=BG); top.pack(fill="x", padx=16, pady=10)
        tk.Button(top, text="‹ Back", bg=PANEL, fg=FG, bd=0, padx=12, pady=4,
                  command=lambda: self.show("Signal")).pack(side="left")
        tk.Label(top, text="Morse sender", bg=BG, fg=ACCENT, font=("DejaVu Sans", 16, "bold")).pack(side="left", padx=16)
        f = tk.Frame(self.main, bg=BG); f.pack(fill="both", expand=True, padx=24, pady=10)
        tk.Label(f, text="Type a message — it shows the code and can flash the screen.",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(anchor="w")
        e = tk.Entry(f, bg=CARD, fg=FG, bd=0, font=MONO, width=40, insertbackground=FG); e.pack(anchor="w", pady=10, ipady=5)
        code = tk.Label(f, text="", bg=BG, fg=GOOD, font=("DejaVu Sans Mono", 16), wraplength=700, justify="left"); code.pack(anchor="w", pady=10)
        def show_code():
            if SV:
                code.configure(text=SV.to_morse(e.get()))
        def flash():
            if not SV or not e.get().strip():
                return
            seq = SV.morse_timeline(SV.to_morse(e.get()), unit=0.2)
            win = tk.Toplevel(self, bg="#000000"); win.attributes("-fullscreen", True); self._cover(win)
            tk.Label(win, text="Esc to stop", bg="#000000", fg="#333", font=("DejaVu Sans", 12)).pack(expand=True)
            st = {"i": 0, "on": True}
            win.bind("<Escape>", lambda e: (st.__setitem__("on", False), win.destroy()))
            def run():
                if not st["on"] or st["i"] >= len(seq):
                    if st["on"]: win.destroy()
                    return
                on, dur = seq[st["i"]]; st["i"] += 1
                win.configure(bg="#ffffff" if on else "#000000")
                win.after(int(dur * 1000), run)
            run()
        row = tk.Frame(f, bg=BG); row.pack(anchor="w", pady=8)
        tk.Button(row, text="Show code", bg=CARD, fg=FG, bd=0, padx=16, pady=6, command=show_code).pack(side="left", padx=6)
        tk.Button(row, text="Flash screen", bg=ACCENT, fg="#fff", bd=0, padx=16, pady=6, command=flash).pack(side="left", padx=6)
        e.insert(0, "SOS"); show_code()

    def sig_beacon(self):
        ll = self._latlon()
        win = tk.Toplevel(self, bg="#001a00"); win.attributes("-fullscreen", True); self._cover(win)
        win.bind("<Escape>", lambda e: win.destroy()); win.bind("<Button-1>", lambda e: win.destroy())
        tk.Label(win, text="⚠  NEED HELP  ⚠", bg="#001a00", fg="#49ff8b",
                 font=("DejaVu Sans", 40, "bold")).pack(pady=(80, 20))
        med = load_json("medical.json", {})
        coords = (f"{ll[0]:.5f}, {ll[1]:.5f}" if ll else "location unknown")
        tk.Label(win, text=coords, bg="#001a00", fg="#ffffff",
                 font=("DejaVu Sans Mono", 34, "bold")).pack(pady=10)
        extra = []
        if med.get("Name"): extra.append("Name: " + med["Name"])
        if med.get("Blood type"): extra.append("Blood: " + med["Blood type"])
        if med.get("Allergies"): extra.append("Allergies: " + med["Allergies"])
        tk.Label(win, text="\n".join(extra), bg="#001a00", fg="#9fe9bf",
                 font=("DejaVu Sans", 18)).pack(pady=20)
        tk.Label(win, text="tap / Esc to close", bg="#001a00", fg="#2f6f4a",
                 font=("DejaVu Sans", 12)).pack(side="bottom", pady=20)

    # ============================================================ SETTINGS
    def panel_settings(self):
        f = tk.Frame(self.main, bg=BG); f.pack(fill="both", expand=True, padx=24, pady=20)
        tk.Label(f, text="Settings", bg=BG, fg=FG, font=("DejaVu Sans", 20, "bold")).pack(anchor="w")
        models = ollama_models()
        txt = (f"Model: {self.model or '(none)'}\nOllama: {OLLAMA}\n"
               f"Models available: {', '.join(models) if models else 'none — start Ollama & pull one'}\n"
               f"Timezone offset: UTC{self.tzoff:+.0f}\nAIOS GUI v{VERSION}")
        tk.Label(f, text=txt, bg=BG, fg=MUTED, font=("DejaVu Sans Mono", 13), justify="left").pack(anchor="w", pady=14)
        tk.Label(f, text="F11 toggles fullscreen. Esc leaves fullscreen.",
                 bg=BG, fg=MUTED, font=("DejaVu Sans", 12)).pack(anchor="w")


def main():
    app = AIOS()
    app.mainloop()


if __name__ == "__main__":
    main()
