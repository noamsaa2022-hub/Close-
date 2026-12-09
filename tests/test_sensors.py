"""Tests for level 1 (momentcam/sensors.py and the GoPro path of the command line).

    python3 tests/test_sensors.py            or            python3 -m pytest tests/test_sensors.py -q

Builds a fake GoPro recording of 4 minutes whose sensors tell a known story:
    0:00-1:00  walking          1:00-1:30  camera put down      1:30-2:00  riding fast downhill
    2:00       a jump (in the air, then a hard landing)        2:05-3:20  walking      3:20-4:00  camera put down
and checks that the features, the "camera is resting" rule, the GPS filter and the moments come out right.
"""
import json, os, struct, subprocess, sys, tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from momentcam import core, sensors  # noqa: E402
from test_gopro import box, klv, nest  # noqa: E402

SECONDS, RATE, GPS_RATE = 240, 200, 18


def story(seed=0):
    """Returns accl [s, RATE, 3] m/s2, gyro [s, RATE, 3] rad/s, gps [s, GPS_RATE, 5], fix [s], dop [s]."""
    rng = np.random.default_rng(seed)
    accl = np.zeros((SECONDS, RATE, 3)); gyro = np.zeros((SECONDS, RATE, 3))
    gps = np.zeros((SECONDS, GPS_RATE, 5)); fix = np.full(SECONDS, 3); dop = np.full(SECONDS, 1.5)
    height = 1000.0
    for s in range(SECONDS):
        if 60 <= s < 90 or s >= 200:
            jitter, spin, speed, fall = 0.01, 0.004, 0.0, 0.0          # put down
        elif 90 <= s < 125:
            jitter, spin, speed, fall = 2.5, 0.8, 12.0, 3.0            # riding downhill
        else:
            jitter, spin, speed, fall = 0.6, 0.2, 1.2, 0.0             # walking
        accl[s] = rng.normal(0, jitter, (RATE, 3)) + [0, 0, 9.81]
        gyro[s] = rng.normal(0, spin, (RATE, 3))
        height -= fall
        gps[s] = [32.7, 35.1, height, speed, speed]
    accl[120, 20:140] = rng.normal(0, 0.2, (120, 3))                   # 0.6 s in the air
    accl[120, 150] = [0, 0, 45.0]                                      # landing
    fix[150:160], dop[150:160] = 0, 99.99                              # GPS lost: the camera writes nonsense
    gps[150:160, :, 3] = 90.0
    return accl, gyro, gps, fix, dop


def write_gopro(path, accl, gyro, gps, fix, dop, hilights_ms=()):
    pays = []
    for s in range(len(accl)):
        a = np.round(accl[s] * 418).astype(">i2").tobytes()
        g = np.round(gyro[s] * 939).astype(">i2").tobytes()
        p = np.round(gps[s] * [1e7, 1e7, 1000, 1000, 100]).astype(">i4").tobytes()
        pays.append(nest(b"DEVC", klv(b"DVNM", "c", 1, 11, b"HERO8 Black") +
                         nest(b"STRM", klv(b"STNM", "c", 1, 13, b"Accelerometer") + klv(b"SIUN", "c", 4, 1, b"m/s\xb2") +
                              klv(b"SCAL", "s", 2, 1, struct.pack(">h", 418)) + klv(b"ACCL", "s", 6, RATE, a)) +
                         nest(b"STRM", klv(b"STNM", "c", 1, 9, b"Gyroscope") + klv(b"SIUN", "c", 5, 1, b"rad/s") +
                              klv(b"SCAL", "s", 2, 1, struct.pack(">h", 939)) + klv(b"GYRO", "s", 6, RATE, g)) +
                         nest(b"STRM", klv(b"GPSF", "L", 4, 1, struct.pack(">L", int(fix[s]))) +
                              klv(b"GPSP", "S", 2, 1, struct.pack(">H", int(round(dop[s] * 100)))) +
                              klv(b"SCAL", "l", 4, 5, struct.pack(">lllll", 10000000, 10000000, 1000, 1000, 100)) +
                              klv(b"GPS5", "l", 20, GPS_RATE, p))))
    ftyp = box(b"ftyp", b"mp41" + b"\0" * 8)
    offsets, pos = [], len(ftyp) + 8
    for p in pays:
        offsets.append(pos)
        pos += len(p)
    n = len(pays)
    stsd = struct.pack(">II", 0, 1) + struct.pack(">I4s", 16, b"gpmd") + b"\0" * 6 + struct.pack(">H", 1)
    stbl = box(b"stbl", box(b"stsd", stsd) +
               box(b"stts", struct.pack(">IIII", 0, 1, n, 1000)) +
               box(b"stsc", struct.pack(">IIIII", 0, 1, 1, 1, 1)) +
               box(b"stsz", struct.pack(">III", 0, 0, n) + b"".join(struct.pack(">I", len(p)) for p in pays)) +
               box(b"stco", struct.pack(">II", 0, n) + b"".join(struct.pack(">I", o) for o in offsets)))
    mdhd = struct.pack(">IIIII", 0, 0, 0, 1000, 1000 * n) + b"\0" * 4
    hdlr = struct.pack(">II4s", 0, 0, b"meta") + b"\0" * 12 + b"GoPro MET\0"
    trak = box(b"trak", box(b"mdia", box(b"mdhd", mdhd) + box(b"hdlr", hdlr) + box(b"minf", stbl)))
    mvhd = struct.pack(">IIIII", 0, 0, 0, 1000, 1000 * n) + b"\0" * 80
    hm = struct.pack(">I", len(hilights_ms)) + b"".join(struct.pack(">I", h) for h in hilights_ms) + b"\0" * 16
    moov = box(b"moov", box(b"mvhd", mvhd) + trak + box(b"udta", box(b"HMMT", hm)))
    with open(path, "wb") as f:
        f.write(ftyp + box(b"mdat", b"".join(pays)) + moov)


def _mean(x, a, b):
    return float(np.nanmean(x[a:b]))


def test_features_follow_the_story():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "GH010001.MP4")
        write_gopro(p, *story())
        r = sensors.read(p)
        F = r["F"]
        assert r["seconds"] == SECONDS and r["model"] == "HERO8 Black"
        assert 0.4 < _mean(F["shake"], 5, 55) < 0.8 and 2.0 < _mean(F["shake"], 92, 118) < 3.0     # walking, riding
        assert _mean(F["shake"], 62, 88) < 0.03 and _mean(F["turn"], 62, 88) < 0.02                # put down
        assert 1.0 < _mean(F["turn"], 92, 118) < 1.6
        assert F["airtime"][120] > 0.45 and np.nanmax(F["airtime"][:118]) < 0.05                   # the jump
        assert F["impact"][120] > 30
        assert 11 < _mean(F["speed"], 95, 118) < 13 and 1.0 < _mean(F["speed"], 10, 50) < 1.4
        assert np.all(np.isnan(F["speed"][148:162])), "GPS nonsense without a position must be thrown away"
        assert 2.0 < _mean(F["descent"], 98, 118) < 3.5 and _mean(F["descent"], 10, 50) < 0.2
        assert np.all(np.isnan(F["sound"]))                                                         # no audio track
        rest = sensors.resting(F)
        assert rest[63:87].all() and rest[203:238].all() and not rest[:58].any() and not rest[92:198].any()


def test_moments_from_sensors():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "GH010001.MP4")
        write_gopro(p, *story())
        r = sensors.read(p)
        X, rest = sensors.normalise(r["F"])
        assert not X[:, sensors.NAMES.index("sound")].any()            # missing feature: all zeros
        sc, raw = sensors.score(X, rest, sensors.DEFAULT_MODEL)
        ms = core.moments(sc, sensors.DEFAULT_MODEL, r["seconds"], raw)
        assert len(ms) == 1, ms
        assert ms[0]["start"] <= 91 and 121 <= ms[0]["end"] <= 133, ms  # the ride and the jump, with the rolls
        assert np.all(sc[rest] < 0)                                    # a resting camera never scores


def _run(home, *args):
    env = dict(os.environ, MOMENTCAM_HOME=home)
    r = subprocess.run([sys.executable, "-m", "momentcam", *args], capture_output=True, text=True, env=env,
                       cwd=os.path.dirname(HERE))
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_command_line_on_a_gopro_card():
    with tempfile.TemporaryDirectory() as d:
        card, out, home = os.path.join(d, "DCIM"), os.path.join(d, "out"), os.path.join(d, "home")
        os.makedirs(card)
        accl, gyro, gps, fix, dop = story()
        # one recording split by the camera into two chapter files, with a HiLight tag at 0:30
        write_gopro(os.path.join(card, "GH010007.MP4"), accl[:100], gyro[:100], gps[:100], fix[:100], dop[:100], (30000,))
        write_gopro(os.path.join(card, "GH020007.MP4"), accl[100:], gyro[100:], gps[100:], fix[100:], dop[100:])
        rep = json.loads(_run(home, "scan", card, "--out", out, "--no-cut"))
        assert rep["kind"] == "gopro" and rep["camera"] == "HERO8 Black" and rep["seconds"] == SECONDS
        assert len(rep["files"]) == 2 and rep["hilights"] == [30.0]
        why = {m["why"]: m for m in rep["moments"]}
        assert why["hilight"]["start"] == 18.0 and why["hilight"]["end"] == 35.0
        ride = why["score"]
        assert ride["start"] <= 91 and ride["end"] >= 121              # found across the chapter border at 1:40
        assert rep["resting_seconds"] > 55
        # feedback on a GoPro recording trains the GoPro model, not the picture-and-sound one
        first = os.path.join(card, "GH010007.MP4")
        _run(home, "missed", first, "0:45")
        _run(home, "boring", first, str(rep["moments"].index(ride) + 1))
        model = json.loads(_run(home, "tune"))
        assert len(model["weights"]) == len(sensors.NAMES) and min(model["weights"]) >= 0 and model["trained_on"] > 0
        assert os.path.exists(os.path.join(home, "model_gopro.json")) and not os.path.exists(os.path.join(home, "model.json"))


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok     ", name)
            except Exception as e:
                failed += 1
                print("FAILED ", name, "-", type(e).__name__, e)
    sys.exit(1 if failed else 0)
