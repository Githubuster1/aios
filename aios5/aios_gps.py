"""AIOS GPS helpers — dependency-free NMEA parsing, gpsd/serial reading, geo math.
Imported by the AIOS core; everything here is pure stdlib and offline."""
import os, glob, time, math, socket, json

def _nmea_to_deg(v, hemi):
    try:
        v = float(v)
    except Exception:
        return None
    d = int(v // 100); m = v - d * 100
    dec = d + m / 60.0
    return -dec if hemi in ("S", "W") else dec

def _parse_nmea(line):
    if not line.startswith("$"):
        return None
    p = line.split(",")
    t = p[0][3:] if len(p[0]) >= 6 else ""
    if t == "GGA" and len(p) > 9 and p[6] not in ("", "0"):
        lat = _nmea_to_deg(p[2], p[3]); lon = _nmea_to_deg(p[4], p[5])
        if lat is None or lon is None:
            return None
        fx = {"lat": lat, "lon": lon}
        try: fx["alt"] = float(p[9])
        except Exception: pass
        try: fx["sats"] = int(p[7])
        except Exception: pass
        return fx
    if t == "RMC" and len(p) > 6 and p[2] == "A":
        lat = _nmea_to_deg(p[3], p[4]); lon = _nmea_to_deg(p[5], p[6])
        if lat is None or lon is None:
            return None
        return {"lat": lat, "lon": lon}
    return None

def _gpsd_fix():
    try:
        s = socket.create_connection(("127.0.0.1", 2947), timeout=1)
        s.sendall(b'?WATCH={"enable":true,"json":true};\n')
        s.settimeout(2)
        end = time.time() + 4; data = b""
        while time.time() < end:
            try:
                chunk = s.recv(4096)
            except socket.timeout:
                break
            if not chunk:
                break
            data += chunk
            for line in data.split(b"\n"):
                try:
                    j = json.loads(line)
                except Exception:
                    continue
                if j.get("class") == "TPV" and j.get("lat") is not None:
                    s.close()
                    return {"lat": j["lat"], "lon": j["lon"], "alt": j.get("alt"),
                            "sats": None, "source": "gpsd"}
            data = data[data.rfind(b"\n") + 1:]
        s.close()
    except Exception:
        pass
    return None

def _serial_fix():
    import select
    for dev in sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")) + ["/dev/ttyAMA0"]:
        if not os.path.exists(dev):
            continue
        try:
            fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
        except Exception:
            continue
        try:
            buf = b""; end = time.time() + 3
            while time.time() < end:
                r, _2, _3 = select.select([fd], [], [], 0.5)
                if not r:
                    continue
                try:
                    chunk = os.read(fd, 4096)
                except Exception:
                    break
                if not chunk:
                    continue
                buf += chunk
                while b"\n" in buf:
                    raw, buf = buf.split(b"\n", 1)
                    fx = _parse_nmea(raw.decode("ascii", "ignore").strip())
                    if fx:
                        fx["source"] = dev
                        return fx
        finally:
            try:
                os.close(fd)
            except Exception:
                pass
    return None

def gps_has_device():
    return bool(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")) or os.path.exists("/dev/ttyAMA0")

def _gpsd_running():
    try:
        s = socket.create_connection(("127.0.0.1", 2947), timeout=0.3)
        s.close(); return True
    except Exception:
        return False

def haversine(a, b):
    R = 6371000.0
    la1, lo1 = math.radians(a[0]), math.radians(a[1])
    la2, lo2 = math.radians(b[0]), math.radians(b[1])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def bearing(a, b):
    la1, lo1 = math.radians(a[0]), math.radians(a[1])
    la2, lo2 = math.radians(b[0]), math.radians(b[1])
    dlo = lo2 - lo1
    x = math.sin(dlo) * math.cos(la2)
    y = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dlo)
    return (math.degrees(math.atan2(x, y)) + 360) % 360

def compass(deg):
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int((deg + 22.5) % 360 // 45)]

def fmt_dist(m):
    return f"{m/1000:.2f} km" if m >= 1000 else f"{m:.0f} m"
