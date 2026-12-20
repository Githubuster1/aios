"""AIOS entertainment module — games, animated 'videos', and quick fun.
Loaded by the AIOS core. Everything is offline and pure-stdlib.
The core passes a `ctx` with: out(s), poll(timeout)->token|None, key()->token,
rc()->(cols,rows), read_simple(prompt)->str|None, and C (colours)."""
import random, time, collections

def _dirtok(tok):
    k = tok[0]
    if k in ("up", "down", "left", "right"):
        return k
    if k == "char":
        c = tok[1].lower()
        return {"w": "up", "s": "down", "a": "left", "d": "right"}.get(c)
    return None

def _quit(tok):
    return tok[0] in ("esc", "ctrld") or (tok[0] == "char" and tok[1].lower() == "q")

# ------------------------------------------------------------------ Snake
def snake(ctx):
    C = ctx.C
    cols, rows = ctx.rc()
    W = min(cols - 2, 60); H = min(rows - 4, 20)
    if W < 10 or H < 6:
        ctx.out("  window too small\r\n"); time.sleep(1); return
    body = collections.deque([(W // 2, H // 2)])
    occ = set(body); dx, dy = 1, 0
    food = (random.randint(0, W - 1), random.randint(0, H - 1))
    score = 0; speed = 0.14
    while True:
        tok = ctx.poll(speed)
        if tok:
            if _quit(tok): return
            d = _dirtok(tok)
            if d == "up" and dy == 0: dx, dy = 0, -1
            elif d == "down" and dy == 0: dx, dy = 0, 1
            elif d == "left" and dx == 0: dx, dy = -1, 0
            elif d == "right" and dx == 0: dx, dy = 1, 0
        hx, hy = body[-1]; nx, ny = hx + dx, hy + dy
        if nx < 0 or nx >= W or ny < 0 or ny >= H or (nx, ny) in occ:
            ctx.out(f"\033[{H//2+2};1H{C.red}{C.b}   Game over — score {score}. any key…{C.r}")
            ctx.key(); return
        body.append((nx, ny)); occ.add((nx, ny))
        if (nx, ny) == food:
            score += 1; speed = max(0.05, speed - 0.004)
            while True:
                food = (random.randint(0, W - 1), random.randint(0, H - 1))
                if food not in occ: break
        else:
            occ.discard(body.popleft())
        buf = ["\033[H", f"{C.cyn}  Snake{C.r}  {C.gry}score {score} · arrows/wasd · q quit{C.r}\r\n"]
        buf.append("  +" + "-" * W + "+\r\n")
        grid = [[" "] * W for _ in range(H)]
        for (x, y) in occ: grid[y][x] = "o"
        hx, hy = body[-1]; grid[hy][hx] = "@"
        fx, fy = food; grid[fy][fx] = "*"
        for row in grid:
            buf.append("  |" + f"{C.grn}" + "".join(row).replace("*", f"{C.red}*{C.grn}") + f"{C.r}|\r\n")
        buf.append("  +" + "-" * W + "+")
        ctx.out("".join(buf))

# ------------------------------------------------------------------ 2048
def _2048_slide(row):
    t = [v for v in row if v]
    out = []; i = 0; gained = 0
    while i < len(t):
        if i + 1 < len(t) and t[i] == t[i + 1]:
            out.append(t[i] * 2); gained += t[i] * 2; i += 2
        else:
            out.append(t[i]); i += 1
    out += [0] * (4 - len(out))
    return out, gained

def g2048(ctx):
    C = ctx.C
    g = [[0] * 4 for _ in range(4)]
    def add():
        empt = [(r, c) for r in range(4) for c in range(4) if not g[r][c]]
        if empt:
            r, c = random.choice(empt); g[r][c] = 4 if random.random() < 0.1 else 2
    add(); add(); score = 0
    def draw(msg=""):
        buf = ["\033[H", f"{C.cyn}  2048{C.r}  {C.gry}arrows · q quit   score {score}{C.r}\r\n\r\n"]
        for row in g:
            buf.append("  " + "".join(f"{C.yel}{v or '.':>5}{C.r}" for v in row) + "\r\n")
        if msg: buf.append(f"\r\n  {msg}")
        ctx.out("".join(buf))
    while True:
        draw()
        tok = ctx.key()
        if _quit(tok): return
        d = _dirtok(tok)
        if not d: continue
        before = [r[:] for r in g]
        if d in ("left", "right"):
            for r in range(4):
                row = g[r][::-1] if d == "right" else g[r]
                new, gained = _2048_slide(row); score += gained
                g[r] = new[::-1] if d == "right" else new
        else:
            for c in range(4):
                col = [g[r][c] for r in range(4)]
                col = col[::-1] if d == "down" else col
                new, gained = _2048_slide(col); score += gained
                new = new[::-1] if d == "down" else new
                for r in range(4): g[r][c] = new[r]
        if g != before:
            add()
        if any(2048 in r for r in g):
            draw(f"{C.grn}You made 2048! any key…{C.r}"); ctx.key(); return
        moves = any(g[r][c] == 0 or (c < 3 and g[r][c] == g[r][c+1]) or (r < 3 and g[r][c] == g[r+1][c])
                    for r in range(4) for c in range(4))
        if not moves:
            draw(f"{C.red}No moves — game over. any key…{C.r}"); ctx.key(); return

# ------------------------------------------------------------------ Tic-tac-toe
def tictactoe(ctx):
    C = ctx.C
    b = [" "] * 9
    def win(p):
        L = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        return any(all(b[i] == p for i in t) for t in L)
    def ai():
        for p in ("O", "X"):
            for i in range(9):
                if b[i] == " ":
                    b[i] = p
                    if win(p): b[i] = "O"; return
                    b[i] = " "
        for i in (4, 0, 2, 6, 8, 1, 3, 5, 7):
            if b[i] == " ": b[i] = "O"; return
    def draw(msg=""):
        buf = ["\033[H", f"{C.cyn}  Tic-Tac-Toe{C.r}  {C.gry}you=X, keys 1-9 · q quit{C.r}\r\n\r\n"]
        for r in range(3):
            cells = []
            for c in range(3):
                i = r*3+c; v = b[i] if b[i] != " " else str(i+1)
                col = C.grn if b[i] == "X" else (C.red if b[i] == "O" else C.gry)
                cells.append(f"{col} {v} {C.r}")
            buf.append("   " + "|".join(cells) + "\r\n")
            if r < 2: buf.append("   " + "+".join(["---"]*3) + "\r\n")
        if msg: buf.append(f"\r\n  {msg}")
        ctx.out("".join(buf))
    while True:
        draw()
        tok = ctx.key()
        if _quit(tok): return
        if tok[0] != "char" or not tok[1].isdigit(): continue
        i = int(tok[1]) - 1
        if not (0 <= i < 9) or b[i] != " ": continue
        b[i] = "X"
        if win("X"): draw(f"{C.grn}You win! any key…{C.r}"); ctx.key(); return
        if " " not in b: draw(f"{C.yel}Draw. any key…{C.r}"); ctx.key(); return
        ai()
        if win("O"): draw(f"{C.red}AIOS wins! any key…{C.r}"); ctx.key(); return
        if " " not in b: draw(f"{C.yel}Draw. any key…{C.r}"); ctx.key(); return

# ------------------------------------------------------------------ Hangman
_WORDS = ("python linux kernel offline satellite terminal compiler keyboard "
          "network battery ollama widget browser penguin monitor diamond").split()

def hangman(ctx):
    C = ctx.C
    word = random.choice(_WORDS); guessed = set(); wrong = 0; MAX = 7
    while True:
        shown = " ".join(ch if ch in guessed else "_" for ch in word)
        ctx.out("\033[H" + f"{C.cyn}  Hangman{C.r}  {C.gry}guess a letter · q quit{C.r}\r\n\r\n")
        ctx.out(f"   {C.grn}{shown}{C.r}\r\n\r\n   {C.red}{'x'*wrong}{C.gry}{'.'*(MAX-wrong)}{C.r}  ({MAX-wrong} left)\r\n")
        if all(ch in guessed for ch in word):
            ctx.out(f"\r\n   {C.grn}Got it: {word}. any key…{C.r}"); ctx.key(); return
        if wrong >= MAX:
            ctx.out(f"\r\n   {C.red}Out of guesses — it was '{word}'. any key…{C.r}"); ctx.key(); return
        tok = ctx.key()
        if _quit(tok): return
        if tok[0] != "char" or not tok[1].isalpha(): continue
        ch = tok[1].lower()
        if ch in guessed: continue
        guessed.add(ch)
        if ch not in word: wrong += 1

# ------------------------------------------------------------------ animations ("videos")
def matrix(ctx):
    C = ctx.C
    cols, rows = ctx.rc()
    W = cols - 1; H = rows - 2
    drops = [random.randint(0, H) for _ in range(W)]
    chars = "01<>/\\|=+*abcdefklmnoqrstuvz$#@%"
    while True:
        if ctx.poll(0.07):
            return
        buf = ["\033[H"]
        line = [" "] * W
        scr = [[" "] * W for _ in range(H)]
        for x in range(W):
            y = drops[x]
            for t in range(6):
                yy = y - t
                if 0 <= yy < H:
                    scr[yy][x] = random.choice(chars)
            drops[x] = y + 1 if y < H + 6 else 0
        for r in range(H):
            buf.append(f"{C.grn}" + "".join(scr[r]) + f"{C.r}\r\n")
        ctx.out("".join(buf))

def starfield(ctx):
    C = ctx.C
    cols, rows = ctx.rc()
    W = cols - 1; H = rows - 2
    cx, cy = W / 2, H / 2
    stars = [[random.uniform(-cx, cx), random.uniform(-cy, cy), random.uniform(0.2, 1.0)] for _ in range(70)]
    while True:
        if ctx.poll(0.05):
            return
        scr = [[" "] * W for _ in range(H)]
        for s in stars:
            s[2] -= 0.02
            if s[2] <= 0.05:
                s[0] = random.uniform(-cx, cx); s[1] = random.uniform(-cy, cy); s[2] = 1.0
            x = int(cx + s[0] / s[2]); y = int(cy + s[1] / s[2])
            if 0 <= x < W and 0 <= y < H:
                scr[y][x] = "." if s[2] > 0.5 else ("+" if s[2] > 0.25 else "*")
        ctx.out("\033[H" + f"{C.b}" + "\r\n".join("".join(r) for r in scr) + f"{C.r}")

def life(ctx):
    C = ctx.C
    cols, rows = ctx.rc()
    W = cols - 2; H = rows - 3
    grid = [[random.random() < 0.22 for _ in range(W)] for _ in range(H)]
    gen = 0
    while True:
        if ctx.poll(0.09):
            return
        ctx.out("\033[H" + f"{C.cyn}  Game of Life{C.r} {C.gry}gen {gen} · any key to stop{C.r}\r\n")
        ctx.out("".join("  " + "".join(f"{C.grn}#{C.r}" if c else " " for c in row) + "\r\n" for row in grid))
        nxt = [[False] * W for _ in range(H)]
        for y in range(H):
            for x in range(W):
                n = sum(grid[(y+dy) % H][(x+dx) % W]
                        for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dx or dy))
                nxt[y][x] = n == 3 or (grid[y][x] and n == 2)
        grid = nxt; gen += 1
        if gen % 120 == 0:
            grid = [[random.random() < 0.22 for _ in range(W)] for _ in range(H)]

# ------------------------------------------------------------------ quick fun
_JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "A SQL query walks into a bar, walks up to two tables and asks: can I join you?",
    "I would tell you a UDP joke, but you might not get it.",
    "To understand recursion, you must first understand recursion.",
    "Why did the AI cross the road? It was following the gradient.",
    "My code doesn't work and I have no idea why. My code works and I have no idea why.",
]
_FORTUNES = [
    "The WiFi returns to those who stop refreshing.", "A patient compile avoids a frantic debug.",
    "Today, a semicolon saves you. Tomorrow, it betrays you.", "Offline is just online, resting.",
    "The bug you seek is one line above where you're looking.",
]
_8BALL = ["It is certain.", "Without a doubt.", "Yes.", "Signs point to yes.", "Ask again later.",
          "Cannot predict now.", "Don't count on it.", "My sources say no.", "Very doubtful.", "Outlook good."]

def joke(): return random.choice(_JOKES)
def fortune(): return random.choice(_FORTUNES)
def dice(n=6):
    try: n = int(n)
    except Exception: n = 6
    return f"🎲 {random.randint(1, max(2, n))}"
def flip(): return random.choice(("Heads", "Tails"))
def eightball(): return "🎱 " + random.choice(_8BALL)

# ------------------------------------------------------------------ menus
GAMES = [("Snake", snake), ("2048", g2048), ("Tic-Tac-Toe", tictactoe), ("Hangman", hangman)]
SHOWS = [("Matrix rain", matrix), ("Starfield", starfield), ("Game of Life", life)]

def _menu(ctx, title, items):
    C = ctx.C
    while True:
        ctx.out("\033[2J\033[H" + f"{C.cyn}{C.b}  {title}{C.r}\r\n\r\n")
        for i, (nm, _f) in enumerate(items, 1):
            ctx.out(f"   {C.b}{i}{C.r}) {nm}\r\n")
        ctx.out(f"\r\n   {C.gry}pick a number · q to go back{C.r}\r\n")
        tok = ctx.key()
        if _quit(tok):
            return
        if tok[0] == "char" and tok[1].isdigit():
            i = int(tok[1]) - 1
            if 0 <= i < len(items):
                try:
                    ctx.out("\033[2J\033[H")
                    items[i][1](ctx)
                except Exception as e:
                    ctx.out(f"\r\n  {C.red}(game hiccup: {e}){C.r}"); time.sleep(1)

def games_menu(ctx):
    _menu(ctx, "AIOS Arcade", GAMES)

def shows_menu(ctx):
    _menu(ctx, "AIOS — animations", SHOWS)
