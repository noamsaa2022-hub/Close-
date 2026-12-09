"""Read what a GoPro stores next to the picture: sensor data, HiLight tags, chapters, proxies.

Why this matters: the camera already measured how it moved (accelerometer, gyroscope) and where it was
(GPS), hundreds of times a second, and wrote that into the MP4 file in a format GoPro calls GPMF.
Reading it takes about a second even for a 4 GB file, while decoding the video takes minutes.

Pure Python + numpy. No ffmpeg needed here. Only the bytes that are needed are read from disk.

    info = read_info("GH010123.MP4")              # camera model, which sensors, how fast they sample
    tel  = read_telemetry("GH010123.MP4", ["ACCL", "GYRO", "GPS5"])
    tel["ACCL"]["t"], tel["ACCL"]["v"]            # seconds from the start of the file, values in m/s2
    read_hilights("GH010123.MP4")                 # moments the user marked with the HiLight button

Format reference: https://github.com/gopro/gpmf-parser (GoPro's own description of GPMF).
"""
import os, re, struct
import numpy as np

# GPMF value types (one letter each) -> how numpy reads them. Everything is big-endian.
_NUM = {"b": ">i1", "B": ">u1", "s": ">i2", "S": ">u2", "l": ">i4", "L": ">u4",
        "f": ">f4", "d": ">f8", "j": ">i8", "J": ">u8", "q": ">i4", "Q": ">i8"}
_FIXED = {"q": 65536.0, "Q": 4294967296.0}                 # fixed-point numbers: divide to get the value
_TEXT = {"c": "S1", "F": "S4", "U": "S16", "G": "S16"}     # non-number fields inside a mixed structure


# ---------------------------------------------------------------- MP4 container

def _boxes(f, start, end):
    """An MP4 file is a tree of boxes: 4 bytes size, 4 bytes name, then the content.
    Yields (name, content_start, box_end) for each box between start and end."""
    pos = start
    while pos + 8 <= end:
        f.seek(pos)
        head = f.read(8)
        if len(head) < 8:
            return
        size, name = struct.unpack(">I4s", head)
        body = pos + 8
        if size == 1:                        # the real size is in the next 8 bytes (boxes over 4 GB)
            big = f.read(8)
            if len(big) < 8:
                return
            size, body = struct.unpack(">Q", big)[0], pos + 16
        elif size == 0:                      # "this box runs to the end of the file"
            size = end - pos
        if size < body - pos:                # damaged file: stop instead of looping forever
            return
        yield name, body, min(end, pos + size)
        pos += size


def _find(f, start, end, *path):
    """Follow box names downwards, e.g. _find(f, 0, size, b'moov', b'udta'). Returns (start, end) or None."""
    for want in path:
        for name, body, stop in _boxes(f, start, end):
            if name == want:
                start, end = body, stop
                break
        else:
            return None
    return start, end


def _size(f):
    return os.fstat(f.fileno()).st_size


def _moov(f):
    moov = _find(f, 0, _size(f), b"moov")
    if not moov:
        raise ValueError("no index (moov box) found: not an MP4 file, or the recording was cut off")
    return moov


def _tracks(f):
    """For every track: what kind it is, its sample format, its clock, and where its sample tables are."""
    out = []
    for name, body, stop in _boxes(f, *_moov(f)):
        if name != b"trak":
            continue
        mdia = _find(f, body, stop, b"mdia")
        if not mdia:
            continue
        t = {"handler": b"", "format": b"", "timescale": 1, "duration": 0, "stbl": None}
        for k, b, e in _boxes(f, *mdia):
            if k == b"mdhd":
                f.seek(b)
                d = f.read(min(e - b, 36))
                if len(d) >= 32 and d[0] == 1:
                    t["timescale"], t["duration"] = struct.unpack(">IQ", d[20:32])
                elif len(d) >= 20:
                    t["timescale"], t["duration"] = struct.unpack(">II", d[12:20])
            elif k == b"hdlr":
                f.seek(b + 8)
                t["handler"] = f.read(4)
            elif k == b"minf":
                stbl = _find(f, b, e, b"stbl")
                if stbl:
                    t["stbl"] = stbl
                    stsd = _find(f, *stbl, b"stsd")
                    if stsd:
                        f.seek(stsd[0] + 12)
                        t["format"] = f.read(4)
        out.append(t)
    return out


def _gpmd_track(f):
    for t in _tracks(f):
        if t["format"] == b"gpmd" and t["stbl"]:
            return t
    return None


def _sample_table(f, track):
    """For every sample of a track: where it is in the file, how big, when it starts and how long it lasts.
    In the GoPro sensor track one sample = one GPMF payload = about one second of sensor data."""
    def box(name):
        found = _find(f, *track["stbl"], name)
        if not found:
            return None
        f.seek(found[0])
        return f.read(found[1] - found[0])

    stts, stsc, stsz, stco, co64 = box(b"stts"), box(b"stsc"), box(b"stsz"), box(b"stco"), box(b"co64")
    if not (stts and stsc and stsz and (stco or co64)):
        raise ValueError("the sensor track has no sample tables: the file is damaged")

    fixed, n = struct.unpack(">II", stsz[4:12])
    if fixed:
        sizes = np.full(n, fixed, np.int64)
    else:
        n = min(n, (len(stsz) - 12) // 4)
        sizes = np.frombuffer(stsz, ">u4", n, 12).astype(np.int64)

    if stco:                                  # chunk offsets: 32-bit, or 64-bit in files over 4 GB
        c = min(struct.unpack(">I", stco[4:8])[0], (len(stco) - 8) // 4)
        chunks = np.frombuffer(stco, ">u4", c, 8).astype(np.int64)
    else:
        c = min(struct.unpack(">I", co64[4:8])[0], (len(co64) - 8) // 8)
        chunks = np.frombuffer(co64, ">u8", c, 8).astype(np.int64)

    # stsc says how many samples sit in each chunk, as runs: (first chunk, samples per chunk, ...)
    r = min(struct.unpack(">I", stsc[4:8])[0], (len(stsc) - 8) // 12)
    runs = np.frombuffer(stsc, ">u4", 3 * r, 8).reshape(-1, 3).astype(np.int64)
    per_chunk = np.zeros(len(chunks), np.int64)
    for i in range(len(runs)):
        last = runs[i + 1][0] - 1 if i + 1 < len(runs) else len(chunks)
        per_chunk[max(0, runs[i][0] - 1):last] = runs[i][1]

    offsets, s = np.zeros(n, np.int64), 0
    for ci in range(len(chunks)):
        k = int(min(per_chunk[ci], n - s))
        if k <= 0:
            continue
        inside = np.concatenate([[0], np.cumsum(sizes[s:s + k - 1])])   # samples follow each other in a chunk
        offsets[s:s + k] = chunks[ci] + inside
        s += k
    n = s                                     # samples that really have a place in the file

    e = min(struct.unpack(">I", stts[4:8])[0], (len(stts) - 8) // 8)
    ent = np.frombuffer(stts, ">u4", 2 * e, 8).reshape(-1, 2).astype(np.int64)
    durs = np.repeat(ent[:, 1], np.minimum(ent[:, 0], n))[:n].astype(np.float64)
    if len(durs) < n:
        durs = np.concatenate([durs, np.full(n - len(durs), durs[-1] if len(durs) else 0.0)])
    starts = np.concatenate([[0.0], np.cumsum(durs[:-1])]) if n else np.zeros(0)
    scale = float(track["timescale"] or 1)
    return offsets[:n], sizes[:n], starts / scale, durs / scale


# ---------------------------------------------------------------- GPMF (the sensor data itself)

def _klv(buf, start, end):
    """GPMF is a list of items: 4-letter key, 1 letter type, 1 byte sample size, 2 bytes sample count, then
    the values, padded to a multiple of 4 bytes. Yields (key, type, sample_size, count, value_start)."""
    pos = start
    while pos + 8 <= end:
        key = buf[pos:pos + 4]
        typ, size = buf[pos + 4], buf[pos + 5]
        count = (buf[pos + 6] << 8) | buf[pos + 7]
        length = size * count
        if key == b"\0\0\0\0" or pos + 8 + length > end:     # padding, or damage: stop
            return
        yield key, typ, size, count, pos + 8
        pos += 8 + ((length + 3) & ~3)


def _expand(type_string):
    """'LLf[3]S' -> 'LLfffS': a number in brackets repeats the letter before it."""
    return re.sub(r"(.)\[(\d+)\]", lambda m: m.group(1) * int(m.group(2)), type_string)


def _decode(buf, typ, size, count, at, mixed=None):
    """One item's values as a float array [count, columns]. Returns None if the item is not numbers.
    `mixed` is the TYPE string for items whose samples mix several types (type '?')."""
    t = chr(typ)
    if t in _NUM:
        dt = np.dtype(_NUM[t])
        if size == 0 or size % dt.itemsize:
            return None
        a = np.frombuffer(buf, dt, count * size // dt.itemsize, at).astype(np.float64)
        if t in _FIXED:
            a /= _FIXED[t]
        return a.reshape(-1, size // dt.itemsize)
    if t == "?" and mixed:
        fields = _expand(mixed)
        try:
            dt = np.dtype([("f%d" % i, _NUM.get(c) or _TEXT[c]) for i, c in enumerate(fields)])
        except KeyError:
            return None
        if dt.itemsize != size:
            return None
        rec = np.frombuffer(buf, dt, count, at)
        cols = [rec["f%d" % i].astype(np.float64) / _FIXED.get(c, 1.0) for i, c in enumerate(fields) if c in _NUM]
        return np.stack(cols, axis=1) if cols else None
    return None


def _text(buf, at, length):
    return buf[at:at + length].split(b"\0")[0].decode("latin-1").strip()


def _streams(buf):
    """Each payload holds devices (DEVC), each device holds streams (STRM). Inside a stream the LAST item
    is the data and the items before it describe it (name, units, scale...).
    Yields (fourcc, description, values [n, columns]) for every stream with number data."""
    for key, typ, size, count, at in _klv(buf, 0, len(buf)):
        if key != b"DEVC" or typ != 0:
            continue
        device = ""
        for k2, t2, s2, c2, a2 in _klv(buf, at, at + size * count):
            if k2 == b"DVNM":
                device = _text(buf, a2, s2 * c2)
            if k2 != b"STRM" or t2 != 0:
                continue
            items = list(_klv(buf, a2, a2 + s2 * c2))
            if not items:
                continue
            data_key = items[-1][0]
            d = {"device": device, "name": "", "units": "", "scale": None, "mixed": None}
            parts = []
            for k3, t3, s3, c3, a3 in items:
                if k3 == data_key:
                    v = _decode(buf, t3, s3, c3, a3, d["mixed"])
                    if v is not None and len(v):
                        parts.append(v)
                elif k3 == b"STNM":
                    d["name"] = _text(buf, a3, s3 * c3)
                elif k3 in (b"SIUN", b"UNIT"):
                    units = [_text(buf, a3 + i * s3, s3) for i in range(c3)]
                    d["units"] = units[0] if len(set(units)) == 1 else ",".join(units)
                elif k3 == b"TYPE":
                    d["mixed"] = _text(buf, a3, s3 * c3)
                elif k3 == b"SCAL":
                    sc = _decode(buf, t3, s3, c3, a3)
                    d["scale"] = None if sc is None else sc.ravel()
                elif k3 in (b"GPSF", b"GPSP", b"TSMP", b"TMPC"):
                    one = _decode(buf, t3, s3, c3, a3)
                    if one is not None and one.size:
                        d[k3.decode()] = float(one.ravel()[0])
            if not parts or len({p.shape[1] for p in parts}) != 1:
                continue
            v = np.vstack(parts)
            sc = d["scale"]
            if sc is not None:
                if d["mixed"] and len(sc) != v.shape[1]:
                    # one scale per field of the structure: keep those that belong to number fields
                    fields = _expand(d["mixed"])
                    if len(sc) == len(fields):
                        sc = sc[[c in _NUM for c in fields]]
                if len(sc) == 1 or len(sc) == v.shape[1]:
                    v = v / np.where(sc == 0, 1.0, sc)
            yield data_key.decode("latin-1"), d, v


def _payloads(f):
    """Yields (bytes, start_seconds, duration_seconds) for every GPMF payload of the file."""
    track = _gpmd_track(f)
    if not track:
        raise ValueError("no GoPro sensor track (gpmd) in this file")
    offsets, sizes, starts, durs = _sample_table(f, track)
    total = _size(f)
    for off, size, t0, dur in zip(offsets, sizes, starts, durs):
        if off + size > total:               # file cut off: return what could be read
            return
        f.seek(int(off))
        yield f.read(int(size)), float(t0), float(dur)


# ---------------------------------------------------------------- public functions

def is_gopro(path):
    """True if the file has a GoPro sensor track."""
    try:
        with open(path, "rb") as f:
            return _gpmd_track(f) is not None
    except (OSError, ValueError, struct.error):
        return False


def sensor_track_index(path):
    """Position of the sensor track among the file's tracks (the stream number ffmpeg uses), or None."""
    try:
        with open(path, "rb") as f:
            for i, t in enumerate(_tracks(f)):
                if t["format"] == b"gpmd" and t["stbl"]:
                    return i
    except (OSError, ValueError, struct.error):
        pass
    return None


def read_telemetry(path, streams=None):
    """Sensor streams of one file: {fourcc: {"t": seconds [n], "v": values [n, columns], "units", "name"}}.
    `streams`: which ones to return (e.g. ["ACCL", "GYRO"]); None = every stream that holds numbers.
    GPS streams also get "fix" (0 = no position, 2 = 2D, 3 = 3D) and "dop" (smaller = more exact).

    Timing: the samples of a payload are spread evenly over that payload's time slot in the MP4 index.
    That is exact to a few hundredths of a second, plenty for per-second features. (GoPro's own tools
    refine it further with the TSMP sample counters and the STMP time stamps.)"""
    want = None if streams is None else set(streams)
    acc = {}
    with open(path, "rb") as f:
        for buf, t0, dur in _payloads(f):
            for key, d, v in _streams(buf):
                if want is not None and key not in want:
                    continue
                a = acc.setdefault(key, {"t": [], "v": [], "fix": [], "dop": [], "units": d["units"],
                                         "name": d["name"], "cols": v.shape[1]})
                if v.shape[1] != a["cols"]:
                    continue
                n = len(v)
                a["t"].append(t0 + dur * np.arange(n) / n)
                a["v"].append(v)
                if key == "GPS5":
                    a["fix"].append(np.full(n, int(d.get("GPSF", 0))))
                    a["dop"].append(np.full(n, d.get("GPSP", 9999.0) / 100.0))
                elif key == "GPS9" and v.shape[1] >= 9:
                    a["fix"].append(v[:, 8].astype(int))
                    a["dop"].append(v[:, 7])
    out = {}
    for key, a in acc.items():
        o = {"t": np.concatenate(a["t"]), "v": np.vstack(a["v"]), "units": a["units"], "name": a["name"]}
        if a["fix"]:
            o["fix"], o["dop"] = np.concatenate(a["fix"]), np.concatenate(a["dop"])
        out[key] = o
    return out


def read_info(path):
    """Camera model, firmware, length, and which sensor streams the file holds (with their rates)."""
    with open(path, "rb") as f:
        moov = _moov(f)
        duration = 0.0
        mvhd = _find(f, *moov, b"mvhd")
        if mvhd:
            f.seek(mvhd[0])
            d = f.read(32)
            if len(d) >= 32 and d[0] == 1:
                scale, dur = struct.unpack(">IQ", d[20:32])
            else:
                scale, dur = struct.unpack(">II", d[12:20])
            duration = dur / float(scale or 1)
        firmware = None
        firm = _find(f, *moov, b"udta", b"FIRM")
        if firm:
            f.seek(firm[0])
            firmware = f.read(min(64, firm[1] - firm[0])).split(b"\0")[0].decode("latin-1").strip() or None
        model = None
        for buf, _, _ in _payloads(f):
            for _, d, _ in _streams(buf):
                model = d["device"] or None
                break
            break
    tel = read_telemetry(path)
    info = {"model": model, "firmware": firmware, "duration": duration, "streams": {},
            "has_gps": any(k in tel and len(tel[k]["t"]) for k in ("GPS5", "GPS9"))}
    for key, s in tel.items():
        info["streams"][key] = {"name": s["name"], "units": s["units"], "samples": int(len(s["t"])),
                                "columns": int(s["v"].shape[1]),
                                "rate_hz": round(len(s["t"]) / duration, 2) if duration else 0.0}
    return info


def read_hilights(path):
    """Moments the user marked with the HiLight button (or by voice), in seconds from the start of the file.
    The camera keeps them in the box moov/udta/HMMT: a count, then one time in milliseconds per tag."""
    with open(path, "rb") as f:
        box = _find(f, *_moov(f), b"udta", b"HMMT")
        if not box:
            return []
        f.seek(box[0])
        d = f.read(min(box[1] - box[0], 4 + 4 * 100000))
    if len(d) < 8:
        return []
    count = struct.unpack(">I", d[:4])[0]
    times = []
    for (ms,) in struct.iter_unpack(">I", d[4:4 + 4 * ((len(d) - 4) // 4)]):
        if ms == 0 or len(times) >= count:     # the box is padded with zeros after the last tag
            break
        times.append(ms / 1000.0)
    return times


# File names. HERO6 and later: GH010123.MP4 = chapter 01 of recording 0123 (GH = H.264, GX = HEVC).
# HERO5 and earlier: GOPR0123.MP4 is the first chapter, then GP010123.MP4, GP020123.MP4 ...
_NEW = re.compile(r"^G([HXM])(\d\d)(\d{4})$", re.I)
_LOOP = re.compile(r"^G([HXM])([A-Z]{2})(\d{4})$", re.I)       # looping video: GHAA0001, GHAA0002 ...
_OLD_FIRST = re.compile(r"^GOPR(\d{4})$", re.I)
_OLD_NEXT = re.compile(r"^GP(\d\d)(\d{4})$", re.I)


def _name_key(path):
    """(recording id, order inside the recording) for a GoPro file name, or None for any other name."""
    folder, base = os.path.split(os.path.abspath(path))
    stem, ext = os.path.splitext(base)
    ext = ext.lower()
    m = _NEW.match(stem)
    if m:
        return (folder, ext, "new", m.group(1).upper(), m.group(3)), int(m.group(2))
    m = _LOOP.match(stem)
    if m:
        return (folder, ext, "loop", m.group(1).upper(), m.group(2).upper()), int(m.group(3))
    m = _OLD_FIRST.match(stem)
    if m:
        return (folder, ext, "old", "", m.group(1)), 0
    m = _OLD_NEXT.match(stem)
    if m:
        return (folder, ext, "old", "", m.group(2)), int(m.group(1))
    return None


def group_chapters(paths):
    """A long recording is split by the camera into chapter files. Returns the recordings, each as the list
    of its chapter files in order. A file whose name is not a GoPro name is a recording of its own."""
    groups, singles = {}, []
    for p in paths:
        k = _name_key(p)
        if k is None:
            singles.append([p])
        else:
            groups.setdefault(k[0], []).append((k[1], p))
    out = [[p for _, p in sorted(v)] for v in groups.values()] + singles
    return sorted(out, key=lambda rec: rec[0])


def find_proxy(path):
    """The small low-resolution copy (.LRV) the camera saved next to a video, or None.
    Analysing it is many times faster than analysing the full-size file."""
    folder, base = os.path.split(os.path.abspath(path))
    stem = os.path.splitext(base)[0]
    wanted = {stem.upper() + ".LRV"}
    m = _NEW.match(stem) or _LOOP.match(stem)
    if m:                                              # GH010123.MP4 / GX010123.MP4 -> GL010123.LRV
        wanted.add("GL" + stem[2:].upper() + ".LRV")
    try:
        for name in os.listdir(folder):
            if name.upper() in wanted:
                return os.path.join(folder, name)
    except OSError:
        pass
    return None
