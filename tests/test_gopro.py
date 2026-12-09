"""Tests for momentcam/gopro.py.

    python3 tests/test_gopro.py                      (no extra packages needed)
    python3 -m pytest tests/test_gopro.py -q         (also works)

Part 1 builds a small fake GoPro file and checks every value that comes back.
Part 2 checks the file-name rules (chapters, proxies).
Part 3 runs on GoPro's official sample files, if MOMENTCAM_SAMPLES points at them
(get them with tests/fetch_gopro_samples.sh); otherwise it is skipped.
"""
import os, struct, sys, tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from momentcam import gopro  # noqa: E402

try:
    import pytest

    def skip(why):
        pytest.skip(why)
except ImportError:
    class _Skip(Exception):
        pass

    def skip(why):
        raise _Skip(why)


# ------------------------------------------------------------ building a fake GoPro file

def box(name, body, big=False):
    if big:                                   # 64-bit size form, as used in files over 4 GB
        return struct.pack(">I4sQ", 1, name, 16 + len(body)) + body
    return struct.pack(">I4s", 8 + len(body), name) + body


def klv(key, typ, size, count, data):
    return key + bytes([ord(typ) if typ else 0, size]) + struct.pack(">H", count) + data + b"\0" * (-len(data) % 4)


def nest(key, body):
    return klv(key, None, 1, len(body), body)


def payload(i, samples=10):
    accl = b"".join(struct.pack(">hhh", i * 10 + j, -(i * 10 + j), 7) for j in range(samples))
    gps = b"".join(struct.pack(">lllll", 327000000 + j, 351000000 - j, 123456, 5000 + i, 600) for j in range(2))
    mixed = b"".join(struct.pack(">l4sHH", 1000 * i + j, b"MANL", 3, j) for j in range(2))
    return nest(b"DEVC",
                klv(b"DVID", "L", 4, 1, struct.pack(">L", 1)) +
                klv(b"DVNM", "c", 1, 7, b"TestCam") +
                nest(b"STRM",
                     klv(b"STNM", "c", 1, 13, b"Accelerometer") +
                     klv(b"SIUN", "c", 4, 1, b"m/s\xb2") +
                     klv(b"SCAL", "s", 2, 1, struct.pack(">h", 100)) +
                     klv(b"ACCL", "s", 6, samples, accl)) +
                nest(b"STRM",
                     klv(b"GPSF", "L", 4, 1, struct.pack(">L", 3)) +
                     klv(b"GPSP", "S", 2, 1, struct.pack(">H", 150)) +
                     klv(b"SCAL", "l", 4, 5, struct.pack(">lllll", 10000000, 10000000, 1000, 1000, 100)) +
                     klv(b"GPS5", "l", 20, 2, gps)) +
                nest(b"STRM",                  # a structure that mixes types, with one scale per field
                     klv(b"TYPE", "c", 1, 6, b"lFS[2]") +
                     klv(b"SCAL", "l", 4, 4, struct.pack(">llll", 10, 1, 1, 2)) +
                     klv(b"MIXD", "?", 12, 2, mixed)) +
                nest(b"STRM",                  # an empty stream (a second with no faces): must not break anything
                     klv(b"FACE", "f", 4, 0, b"")))


def fake_gopro(path, seconds=5, moov_first=False, big=False, per_chunk=(2, 1), hilights=(1500, 4000)):
    """Writes a file with one sensor track. per_chunk: how many payloads share a chunk (cycled)."""
    pays = [payload(i) for i in range(seconds)]

    def moov(mdat_start):
        offsets, pos, i, k = [], mdat_start, 0, 0
        runs = []                              # (first chunk, samples in chunk)
        while i < len(pays):
            n = min(per_chunk[k % len(per_chunk)], len(pays) - i)
            offsets.append(pos)
            if not runs or runs[-1][1] != n:
                runs.append((len(offsets), n))
            pos += sum(len(p) for p in pays[i:i + n])
            i += n
            k += 1
        stsd = struct.pack(">II", 0, 1) + struct.pack(">I4s", 16, b"gpmd") + b"\0" * 6 + struct.pack(">H", 1)
        stts = struct.pack(">III", 0, 1, len(pays)) + struct.pack(">I", 1001)
        stsc = struct.pack(">II", 0, len(runs)) + b"".join(struct.pack(">III", a, n, 1) for a, n in runs)
        stsz = struct.pack(">III", 0, 0, len(pays)) + b"".join(struct.pack(">I", len(p)) for p in pays)
        if big:
            stco = box(b"co64", struct.pack(">II", 0, len(offsets)) + b"".join(struct.pack(">Q", o) for o in offsets))
        else:
            stco = box(b"stco", struct.pack(">II", 0, len(offsets)) + b"".join(struct.pack(">I", o) for o in offsets))
        stbl = box(b"stbl", box(b"stsd", stsd) + box(b"stts", stts) + box(b"stsc", stsc) + box(b"stsz", stsz) + stco)
        mdhd = struct.pack(">IIIII", 0, 0, 0, 1000, 1001 * len(pays)) + b"\0" * 4
        hdlr = struct.pack(">II4s", 0, 0, b"meta") + b"\0" * 12 + b"GoPro MET\0"
        trak = box(b"trak", box(b"mdia", box(b"mdhd", mdhd) + box(b"hdlr", hdlr) + box(b"minf", stbl)))
        mvhd = struct.pack(">IIIII", 0, 0, 0, 1000, 1001 * len(pays) + 500) + b"\0" * 80
        hm = struct.pack(">I", len(hilights)) + b"".join(struct.pack(">I", h) for h in hilights) + b"\0" * 40
        udta = box(b"udta", box(b"FIRM", b"HD9.99.99.99.00\0") + box(b"HMMT", hm))
        return box(b"moov", box(b"mvhd", mvhd) + trak + udta)

    ftyp = box(b"ftyp", b"mp41" + b"\0" * 8)
    head = 16 if big else 8
    if moov_first:
        start = len(ftyp) + len(moov(0)) + head
        data = ftyp + moov(start) + box(b"mdat", b"".join(pays), big)
    else:
        data = ftyp + box(b"mdat", b"".join(pays), big) + moov(len(ftyp) + head)
    with open(path, "wb") as f:
        f.write(data)
    return data


def _check_fake(path, seconds=5):
    assert gopro.is_gopro(path)
    tel = gopro.read_telemetry(path)
    a = tel["ACCL"]
    assert a["v"].shape == (10 * seconds, 3) and a["units"] == "m/s\xb2" and a["name"] == "Accelerometer"
    for i in range(seconds):
        for j in range(10):
            row, t = a["v"][i * 10 + j], a["t"][i * 10 + j]
            assert np.allclose(row, [(i * 10 + j) / 100, -(i * 10 + j) / 100, 0.07])
            assert abs(t - (i * 1.001 + 1.001 * j / 10)) < 1e-9          # spread evenly inside its second
    g = tel["GPS5"]
    assert g["v"].shape == (2 * seconds, 5)
    assert np.allclose(g["v"][1], [32.7000001, 35.0999999, 123.456, 5.0, 6.0])
    assert list(g["fix"]) == [3] * (2 * seconds) and np.allclose(g["dop"], 1.5)
    m = tel["MIXD"]                           # l F S S with scales 10, 1, 1, 2: the text field F is left out
    assert m["v"].shape == (2 * seconds, 3)
    assert np.allclose(m["v"][3], [(1000 * 1 + 1) / 10, 3, 1 / 2])
    assert "FACE" not in tel                  # nothing in it
    assert set(gopro.read_telemetry(path, ["ACCL"])) == {"ACCL"}
    info = gopro.read_info(path)
    assert info["model"] == "TestCam" and info["firmware"] == "HD9.99.99.99.00" and info["has_gps"]
    assert abs(info["duration"] - (1.001 * seconds + 0.5)) < 1e-9
    assert info["streams"]["ACCL"]["samples"] == 10 * seconds and info["streams"]["ACCL"]["columns"] == 3
    assert gopro.read_hilights(path) == [1.5, 4.0]


def test_fake_file_all_layouts():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "GH010001.MP4")
        for moov_first in (False, True):
            for big in (False, True):
                for per_chunk in ((1,), (2, 1), (5,)):
                    fake_gopro(p, moov_first=moov_first, big=big, per_chunk=per_chunk)
                    _check_fake(p)


def test_no_hilights_and_not_gopro():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.mp4")
        fake_gopro(p, hilights=())
        assert gopro.read_hilights(p) == []
        q = os.path.join(d, "b.mp4")
        open(q, "wb").write(box(b"ftyp", b"mp41" + b"\0" * 8) + box(b"moov", box(b"mvhd", b"\0" * 100)))
        assert not gopro.is_gopro(q)
        open(q, "wb").write(b"this is not a video at all")
        assert not gopro.is_gopro(q)
        assert not gopro.is_gopro(os.path.join(d, "missing.mp4"))


def test_cut_off_files():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.mp4")
        data = fake_gopro(p, seconds=6, moov_first=True, per_chunk=(1,))
        one = len(payload(0))
        open(p, "wb").write(data[: len(data) - 2 * one - 5])       # index intact, last payloads missing
        tel = gopro.read_telemetry(p)
        assert len(tel["ACCL"]["t"]) == 30                          # the 3 whole payloads that are left
        data = fake_gopro(p, seconds=6, moov_first=False)
        moov_at = data.index(b"moov") - 4
        open(p, "wb").write(data[:moov_at + 4])                     # the whole index is gone: say so clearly
        try:
            gopro.read_telemetry(p)
            raise AssertionError("expected an error for a file with no index")
        except ValueError:
            pass
        assert not gopro.is_gopro(p)
        for cut in range(moov_at + 8, len(data), 7):                # index cut anywhere: part of the data or a
            open(p, "wb").write(data[:cut])                         # clear error, never a crash or a hang
            try:
                n = len(gopro.read_telemetry(p).get("ACCL", {"t": []})["t"])
                assert n <= 60
            except (ValueError, struct.error):
                pass

def test_garbage_does_not_hang():
    rng = np.random.default_rng(1)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.mp4")
        good = bytearray(fake_gopro(p, seconds=4))
        for _ in range(300):                                        # flip random bytes: must end, never loop
            bad = bytearray(good)
            for pos in rng.integers(0, len(bad), 8):
                bad[pos] = int(rng.integers(0, 256))
            open(p, "wb").write(bad)
            try:
                gopro.read_telemetry(p)
                gopro.read_hilights(p)
            except (ValueError, struct.error):
                pass


# ------------------------------------------------------------ file names

def _touch(d, *names):
    out = []
    for n in names:
        p = os.path.join(d, n)
        open(p, "wb").close()
        out.append(p)
    return out


def test_group_chapters():
    with tempfile.TemporaryDirectory() as d:
        names = ["GH020123.MP4", "GH010123.MP4", "GH030123.MP4", "GH010124.MP4", "GX010200.MP4", "GX020200.MP4",
                 "GOPR0042.MP4", "GP020042.MP4", "GP010042.MP4", "GOPR0043.MP4", "holiday.mp4",
                 "GHAA0002.MP4", "GHAA0001.MP4"]
        got = [[os.path.basename(p) for p in rec] for rec in gopro.group_chapters(_touch(d, *names))]
        assert ["GH010123.MP4", "GH020123.MP4", "GH030123.MP4"] in got
        assert ["GH010124.MP4"] in got
        assert ["GX010200.MP4", "GX020200.MP4"] in got
        assert ["GOPR0042.MP4", "GP010042.MP4", "GP020042.MP4"] in got
        assert ["GOPR0043.MP4"] in got
        assert ["holiday.mp4"] in got
        assert ["GHAA0001.MP4", "GHAA0002.MP4"] in got
        assert sum(len(r) for r in got) == len(names) and len(got) == 7


def test_find_proxy():
    with tempfile.TemporaryDirectory() as d:
        a, b, c, e, *_ = _touch(d, "GH010123.MP4", "GX020200.MP4", "GOPR0042.MP4", "GP010042.MP4",
                                "GL010123.LRV", "gl020200.lrv", "GOPR0042.LRV")
        assert os.path.basename(gopro.find_proxy(a)) == "GL010123.LRV"
        assert os.path.basename(gopro.find_proxy(b)) == "gl020200.lrv"      # upper or lower case
        assert os.path.basename(gopro.find_proxy(c)) == "GOPR0042.LRV"
        assert gopro.find_proxy(e) is None


# ------------------------------------------------------------ GoPro's official sample files

# name: (model, firmware, ACCL samples, GYRO samples, GPS5 samples). Counts cross-checked on 9.12.2026 against
# the independent parser `telemetry-parser` 0.4.0 (identical values) and ffmpeg (identical payload bytes).
SAMPLES = {
    "hero5.mp4": ("Camera", "HD5.02.02.00.00", 6870, 13741, 618),
    "hero6.mp4": ("Hero6 Black", "HD6.01.01.60.00", 4667, 4668, 417),
    "hero6+ble.mp4": ("Hero6 Black", "HD6.01.02.01.00", 2187, 2187, 199),
    "hero7.mp4": ("Hero7 Black", "HD7.01.01.80.00", 2379, 2379, 219),
    "hero8.mp4": ("HERO8 Black", "HD8.01.01.20.00", 2567, 2567, 231),
    "Fusion.mp4": ("Fusion", "FS1.04.01.70.00", 2854, 48200, 275),
    "karma.mp4": ("Camera", "HD5.02.02.00.00", 2397, 4795, 0),
    "max-360mode.mp4": ("GoPro Max", "H19.03.01.30.00", 2304, 9215, 211),
    "max-heromode.mp4": ("GoPro Max", "H19.03.01.30.00", 2082, 2082, 191),
}


def _samples():
    d = os.environ.get("MOMENTCAM_SAMPLES", "")
    if not d or not os.path.exists(os.path.join(d, "hero8.mp4")):
        skip("set MOMENTCAM_SAMPLES to the folder made by tests/fetch_gopro_samples.sh")
    return d


def test_official_samples():
    d = _samples()
    for name, (model, firmware, n_accl, n_gyro, n_gps) in SAMPLES.items():
        p = os.path.join(d, name)
        assert gopro.is_gopro(p), name
        info = gopro.read_info(p)
        assert (info["model"], info["firmware"]) == (model, firmware), name
        tel = gopro.read_telemetry(p)
        assert len(tel["ACCL"]["t"]) == n_accl and len(tel["GYRO"]["t"]) == n_gyro, name
        assert (len(tel["GPS5"]["t"]) if "GPS5" in tel else 0) == n_gps, name
        assert info["has_gps"] == (n_gps > 0), name
        for s in tel.values():                                   # times rise and end about where the video ends
            assert np.all(np.diff(s["t"]) >= 0) and s["t"][-1] <= info["duration"] + 1.5, name
        assert isinstance(gopro.read_hilights(p), list)
        # a camera lying or held still feels gravity: about 9.8 m/s2 in total
        g = np.median(np.linalg.norm(tel["ACCL"]["v"], axis=1))
        assert 8.5 < g < 11.5, (name, g)


def test_official_sample_values():
    d = _samples()
    tel = gopro.read_telemetry(os.path.join(d, "hero8.mp4"), ["ACCL", "GYRO", "GPS5"])
    assert np.allclose(tel["ACCL"]["v"][0], [-4100 / 417, -433 / 417, -22 / 417])        # raw value / scale
    assert np.allclose(tel["GYRO"]["v"][0], [-35 / 939, 66 / 939, 1 / 939])
    assert np.allclose(tel["ACCL"]["v"][202], [-3973 / 417, -795 / 417, 391 / 417])      # first sample of second 2
    assert tel["ACCL"]["units"] == "m/s\xb2" and tel["GYRO"]["units"] == "rad/s"
    assert tel["ACCL"]["t"][0] == 0.0 and abs(tel["ACCL"]["t"][202] - 1.001) < 1e-9
    gps = tel["GPS5"]
    assert np.allclose(gps["v"][0], [42.0266244, -129.2943386, 9540.240, 0.0, 0.0])
    assert gps["fix"][0] == 0 and abs(gps["dop"][0] - 99.99) < 1e-9                       # no GPS lock in this file

if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok     ", name)
            except BaseException as e:                              # pytest's skip is a BaseException
                if type(e).__name__ in ("_Skip", "Skipped"):
                    print("skipped", name, "-", e)
                elif isinstance(e, KeyboardInterrupt):
                    raise
                else:
                    failed += 1
                    print("FAILED ", name, "-", type(e).__name__, e)
    sys.exit(1 if failed else 0)
