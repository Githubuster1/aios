"""AIOS survival logic — pure, offline, stdlib only.
Sun/moon times, exposure math, rationing, dead reckoning, Morse.
No network, no deps; safe to import anywhere (GUI or terminal)."""
import math, datetime

# ---------------------------------------------------------------- sun / moon
def _julian(dt):
    # dt: timezone-aware or naive UTC datetime -> Julian day number
    a = (14 - dt.month) // 12
    y = dt.year + 4800 - a
    m = dt.month + 12 * a - 3
    jdn = dt.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    frac = (dt.hour - 12) / 24 + dt.minute / 1440 + dt.second / 86400
    return jdn + frac

def sun_times(lat, lon, date, tz_offset_hours):
    """Return dict with sunrise/sunset/solar_noon as 'HH:MM' local strings and
    daylight minutes. Uses the NOAA solar algorithm. date: datetime.date."""
    noon_utc = datetime.datetime(date.year, date.month, date.day, 12, 0, 0)
    jd = _julian(noon_utc)
    n = jd - 2451545.0 + 0.0008
    # mean solar noon
    Jstar = n - lon / 360.0
    M = (357.5291 + 0.98560028 * Jstar) % 360
    Mr = math.radians(M)
    C = 1.9148 * math.sin(Mr) + 0.0200 * math.sin(2 * Mr) + 0.0003 * math.sin(3 * Mr)
    lam = (M + C + 180 + 102.9372) % 360
    lamr = math.radians(lam)
    Jtransit = 2451545.0 + Jstar + 0.0053 * math.sin(Mr) - 0.0069 * math.sin(2 * lamr)
    decl = math.asin(math.sin(lamr) * math.sin(math.radians(23.44)))
    latr = math.radians(lat)
    try:
        cosH = (math.sin(math.radians(-0.83)) - math.sin(latr) * math.sin(decl)) / (math.cos(latr) * math.cos(decl))
    except ZeroDivisionError:
        cosH = 2
    out = {"solar_noon": None, "sunrise": None, "sunset": None, "daylight_min": None,
           "polar": None}
    def to_local(jdt):
        days = jdt - 2440587.5
        utc = datetime.datetime(1970, 1, 1) + datetime.timedelta(days=days)
        loc = utc + datetime.timedelta(hours=tz_offset_hours)
        return loc
    noon_loc = to_local(Jtransit)
    out["solar_noon"] = noon_loc.strftime("%H:%M")
    if cosH >= 1:
        out["polar"] = "night"  # sun never rises
        out["daylight_min"] = 0
        return out
    if cosH <= -1:
        out["polar"] = "day"   # sun never sets
        out["daylight_min"] = 1440
        return out
    H = math.degrees(math.acos(cosH))
    Jrise = Jtransit - H / 360.0
    Jset = Jtransit + H / 360.0
    sr = to_local(Jrise); ss = to_local(Jset)
    out["sunrise"] = sr.strftime("%H:%M")
    out["sunset"] = ss.strftime("%H:%M")
    out["daylight_min"] = int(round((Jset - Jrise) * 1440))
    out["_sunset_dt"] = ss
    out["_sunrise_dt"] = sr
    return out

def minutes_until(target_dt, now_dt):
    return int(round((target_dt - now_dt).total_seconds() / 60))

def moon_phase(date):
    """Return (phase_name, illumination_fraction 0..1) for a datetime.date."""
    # reference new moon 2000-01-06 18:14 UTC
    ref = datetime.datetime(2000, 1, 6, 18, 14)
    now = datetime.datetime(date.year, date.month, date.day, 12)
    syn = 29.530588853
    age = ((now - ref).total_seconds() / 86400.0) % syn
    illum = (1 - math.cos(2 * math.pi * age / syn)) / 2
    names = ["New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous",
             "Full Moon", "Waning Gibbous", "Last Quarter", "Waning Crescent"]
    idx = int((age / syn) * 8 + 0.5) % 8
    return names[idx], illum, age

# ---------------------------------------------------------------- exposure math
def wind_chill(temp_c, wind_kmh):
    """Environment Canada wind chill (°C). Valid temp<=10, wind>=5."""
    if temp_c > 10 or wind_kmh < 5:
        return temp_c
    v = wind_kmh ** 0.16
    return round(13.12 + 0.6215 * temp_c - 11.37 * v + 0.3965 * temp_c * v, 1)

def heat_index(temp_c, humidity):
    """NOAA heat index (°C). Meaningful for temp>=27."""
    T = temp_c * 9 / 5 + 32
    R = humidity
    if T < 80:
        hi = T
    else:
        hi = (-42.379 + 2.04901523 * T + 10.14333127 * R - 0.22475541 * T * R
              - 6.83783e-3 * T * T - 5.481717e-2 * R * R + 1.22874e-3 * T * T * R
              + 8.5282e-4 * T * R * R - 1.99e-6 * T * T * R * R)
    return round((hi - 32) * 5 / 9, 1)

def ration(total, per_period):
    """How many periods a supply lasts. Returns float periods."""
    if per_period <= 0:
        return float("inf")
    return total / per_period

# recommended daily minimums (rules of thumb)
WATER_L_PER_DAY = 3.0      # drinking, temperate; more in heat/exertion
KCAL_PER_DAY = 2000.0

# ---------------------------------------------------------------- dead reckoning
def dead_reckoning(start_lat, start_lon, heading_deg, speed_kmh, hours):
    """Estimate new position after travelling. Returns (lat, lon, distance_km)."""
    dist_km = speed_kmh * hours
    R = 6371.0
    d = dist_km / R
    brng = math.radians(heading_deg)
    la1 = math.radians(start_lat); lo1 = math.radians(start_lon)
    la2 = math.asin(math.sin(la1) * math.cos(d) + math.cos(la1) * math.sin(d) * math.cos(brng))
    lo2 = lo1 + math.atan2(math.sin(brng) * math.sin(d) * math.cos(la1),
                           math.cos(d) - math.sin(la1) * math.sin(la2))
    return math.degrees(la2), (math.degrees(lo2) + 540) % 360 - 180, dist_km

# ---------------------------------------------------------------- morse
MORSE = {
    'A': '.-', 'B': '-...', 'C': '-.-.', 'D': '-..', 'E': '.', 'F': '..-.',
    'G': '--.', 'H': '....', 'I': '..', 'J': '.---', 'K': '-.-', 'L': '.-..',
    'M': '--', 'N': '-.', 'O': '---', 'P': '.--.', 'Q': '--.-', 'R': '.-.',
    'S': '...', 'T': '-', 'U': '..-', 'V': '...-', 'W': '.--', 'X': '-..-',
    'Y': '-.--', 'Z': '--..', '0': '-----', '1': '.----', '2': '..---',
    '3': '...--', '4': '....-', '5': '.....', '6': '-....', '7': '--...',
    '8': '---..', '9': '----.', '.': '.-.-.-', ',': '--..--', '?': '..--..',
    '/': '-..-.', '-': '-....-', '(': '-.--.', ')': '-.--.-', "'": '.----.',
    ':': '---...', '=': '-...-', '+': '.-.-.', '@': '.--.-.', ' ': '/'}
_MORSE_REV = {v: k for k, v in MORSE.items()}

def to_morse(text):
    return ' '.join(MORSE.get(ch.upper(), '') for ch in text).strip()

def from_morse(code):
    out = []
    for word in code.strip().split(' / '):
        letters = [_MORSE_REV.get(c, '') for c in word.split()]
        out.append(''.join(letters))
    return ' '.join(out)

SOS = '... --- ...'

# morse timing units (seconds) at given words-per-minute-ish base
def morse_timeline(code, unit=0.12):
    """Yield (on/off, seconds) pairs to drive a light/beep."""
    seq = []
    for i, sym in enumerate(code):
        if sym == '.':
            seq.append((True, unit)); seq.append((False, unit))
        elif sym == '-':
            seq.append((True, 3 * unit)); seq.append((False, unit))
        elif sym == ' ':
            seq.append((False, 2 * unit))   # letter gap (total ~3u)
        elif sym == '/':
            seq.append((False, 6 * unit))   # word gap (total ~7u)
    return seq
