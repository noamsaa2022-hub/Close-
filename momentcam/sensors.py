"""Level 1: describe every second of a GoPro recording from the camera's own sensors.

The numbers are in physical units, so some rules can be absolute instead of "compared with the rest of
this video": a camera lying on a table measures no shaking and no turning, whatever else is in the file.

    shake    m/s2   how much the acceleration jitters inside the second (rough ground, running, vibration)
    impact   m/s2   the hardest hit in the second (landing, bump)
    turn     rad/s  how fast the camera rotates (looking around, carving, spinning)
    airtime  s      time in the second with almost no felt gravity (in the air during a jump or a drop)
    speed    m/s    GPS speed, only where the GPS really had a position
    descent  m/s    how fast the GPS height drops (downhill run: positive; lift going up: zero)
    sound, sound_jump   loudness and sudden change of loudness, from the audio track (as in level 0)
"""
import math, os, subprocess
import numpy as np
from . import gopro

NAMES = ["shake", "impact", "turn", "airtime", "speed", "descent", "sound", "sound_jump"]
G = 9.81
SR = 8000
# A camera that is not on anybody: put down, in a bag on a table, on a tripod.
REST_SHAKE, REST_TURN = 0.08, 0.05
# The smallest spread worth noticing, per feature. Without it, a recording where nothing happens would
# have its tiny differences blown up into "moments".
FLOOR = {"shake": 0.5, "impact": 4.0, "turn": 0.4, "airtime": 0.05, "speed": 1.5, "descent": 0.7,
         "sound": 0.02, "sound_jump": 0.02}


def _by_second(t, x, seconds, how="mean"):
    """Reduce samples with time stamps t to one number per second (NaN for a second with no samples)."""
    idx = np.clip(t.astype(np.int64), 0, seconds - 1)
    n = np.bincount(idx, minlength=seconds).astype(float)
    if how == "max":
        out = np.full(seconds, -np.inf)
        np.maximum.at(out, idx, x)
        return np.where(n > 0, out, np.nan)
    mean = np.bincount(idx, weights=x, minlength=seconds) / np.maximum(n, 1)
    if how == "mean":
        return np.where(n > 0, mean, np.nan)
    if how == "sum":
        return np.where(n > 0, mean * n, np.nan)
    var = np.bincount(idx, weights=x * x, minlength=seconds) / np.maximum(n, 1) - mean * mean     # how == "std"
    return np.where(n > 1, np.sqrt(np.maximum(var, 0.0)), np.nan)


def _audio(path, seconds):
    """Loudness (RMS) per second from the audio track; zeros if there is no audio or no ffmpeg."""
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                              "-f", "s16le", "-"], capture_output=True).stdout
    except OSError:
        raw = b""
    a = np.frombuffer(raw[: len(raw) // 2 * 2], np.int16).astype(np.float32) / 32768.0
    n = min(seconds, len(a) // SR)
    rms = np.full(seconds, np.nan)
    if n:
        rms[:n] = np.sqrt(np.mean(a[: n * SR].reshape(n, SR) ** 2, axis=1) + 1e-12)
    return rms


def read(paths, audio=True):
    """paths: the chapter files of ONE recording, in order (or a single file).
    Returns {"seconds": n, "F": {name: array [n]}, "chapters": [(path, start_second, length)], "model": str}.
    A feature the camera cannot give (no GPS, no audio) is all NaN."""
    if isinstance(paths, str):
        paths = [paths]
    chapters, pieces, offset, model = [], [], 0.0, None
    for p in paths:
        info = gopro.read_info(p)
        model = model or info["model"]
        tel = gopro.read_telemetry(p, ["ACCL", "GYRO", "GPS5", "GPS9"])
        pieces.append((offset, tel, p))
        chapters.append((p, offset, info["duration"]))
        offset += info["duration"]
    seconds = max(1, int(math.ceil(offset)))

    def joined(key, col=None, extra=None):
        ts, vs = [], []
        for off, tel, _ in pieces:
            if key in tel:
                ts.append(tel[key]["t"] + off)
                vs.append(tel[key][extra] if extra else tel[key]["v"] if col is None else tel[key]["v"][:, col])
        if not ts:
            return np.zeros(0), np.zeros((0, 3)) if col is None and not extra else np.zeros(0)
        return np.concatenate(ts), np.concatenate(vs)

    F = {k: np.full(seconds, np.nan) for k in NAMES}
    t, a = joined("ACCL")
    if len(t):
        mag = np.linalg.norm(a, axis=1)
        F["shake"] = _by_second(t, mag, seconds, "std")
        F["impact"] = _by_second(t, np.abs(mag - G), seconds, "max")
        rate = len(t) / max(1e-6, t[-1] - t[0])
        F["airtime"] = _by_second(t, (mag < 0.35 * G).astype(float), seconds, "sum") / max(1.0, rate)
    t, w = joined("GYRO")
    if len(t):
        F["turn"] = _by_second(t, np.linalg.norm(w, axis=1), seconds, "mean")

    gps = "GPS9" if any("GPS9" in tel for _, tel, _ in pieces) else "GPS5"
    t, speed = joined(gps, 3)
    if len(t):
        _, alt = joined(gps, 2)
        _, fix = joined(gps, extra="fix")
        _, dop = joined(gps, extra="dop")
        ok = (fix >= 3) & (dop <= 5.0)                       # the camera writes numbers even with no position
        good = np.nan_to_num(_by_second(t, ok.astype(float), seconds, "mean"), nan=0.0) >= 0.8
        # a lock that has just come back, or is about to go, gives wild numbers: drop 2 seconds at each end
        good = np.convolve(good.astype(float), np.ones(5), mode="same") >= 5
        if good.sum() >= 5:
            sp = _by_second(t[ok], speed[ok], seconds, "mean")
            sp[~good] = np.nan
            # nothing a person rides gains or loses 15 m/s within one second: such a jump is a GPS error
            wild = np.abs(np.diff(sp, prepend=sp[:1])) > 15
            sp[wild | np.roll(wild, -1)] = np.nan
            F["speed"] = sp
            height = _by_second(t[ok], alt[ok], seconds, "mean")
            height[np.isnan(sp)] = np.nan
            have = ~np.isnan(height)
            if have.sum() >= 12:
                # GPS height is noisy: average over 9 seconds before looking at how fast it changes
                filled = np.interp(np.arange(seconds), np.flatnonzero(have), height[have])
                smooth = np.convolve(np.pad(filled, 4, mode="edge"), np.ones(9) / 9, mode="valid")
                drop = np.maximum(0.0, -np.gradient(smooth))
                F["descent"] = np.where(have, drop, np.nan)

    if audio:
        rms = np.full(seconds, np.nan)
        for p, off, dur in chapters:
            src = gopro.find_proxy(p) or p               # the small proxy has the same sound and reads faster
            part = _audio(src, int(math.ceil(dur)))
            a0 = int(round(off))
            n = min(len(part), seconds - a0)
            rms[a0:a0 + n] = part[:n]
        if not np.all(np.isnan(rms)):
            F["sound"] = rms
            F["sound_jump"] = np.abs(np.diff(rms, prepend=rms[:1]))
    return {"seconds": seconds, "F": F, "chapters": chapters, "model": model}


# Starting weights, one per feature in NAMES, before any feedback. Time in the air is rare and almost always
# worth keeping, so it weighs most. `tune` re-fits these from the owner's feedback.
DEFAULT_MODEL = {"weights": [1.0, 0.5, 0.6, 2.0, 1.0, 0.7, 0.4, 0.3], "bias": 0.0, "threshold": 1.0,
                 "pre_roll": 4.0, "post_roll": 3.0, "min_len": 3.0, "min_core": 3.0, "merge_gap": 4.0,
                 "trained_on": 0}


def resting(F):
    """True for seconds where the camera is not on anybody (no shaking and no turning at all)."""
    shake, turn = np.nan_to_num(F["shake"], nan=1.0), np.nan_to_num(F["turn"], nan=1.0)
    still = (shake < REST_SHAKE) & (turn < REST_TURN)
    # one twitch inside a long rest is still rest; one still second while moving is not rest
    k = np.convolve(still.astype(float), np.ones(5) / 5, mode="same")
    return k >= 0.6


def normalise(F):
    """[seconds, len(NAMES)] of z-scores. Each feature is compared with what is normal for THIS recording while
    the camera is in use (resting seconds do not count), with a floor on the spread in physical units.
    A missing feature (no GPS, no audio) becomes a column of zeros, so it neither helps nor hurts."""
    rest = resting(F)
    cols = []
    for name in NAMES:
        x = F[name]
        ok = ~np.isnan(x)
        if ok.sum() < 3:
            cols.append(np.zeros(len(x)))
            continue
        ref = x[ok & ~rest] if (ok & ~rest).sum() >= 10 else x[ok]
        med = np.median(ref)
        spread = max(np.median(np.abs(ref - med)) * 1.4826, 0.25 * float(np.std(ref)), FLOOR[name])
        z = np.clip((np.where(ok, x, med) - med) / spread, -3, 12)
        cols.append(z)
    return np.stack(cols, axis=1), rest


def score(X, rest, model):
    """Returns (smoothed score, raw score) per second. Resting seconds can never become a moment.
    The weights of features this camera does not have are left out of the average."""
    w = np.array(model["weights"], float)
    have = np.abs(X).sum(axis=0) > 0
    raw = (X @ w + model["bias"]) / max(1e-6, float(np.abs(w[have]).sum()))
    raw = np.where(rest, -3.0, raw)
    return np.convolve(raw, np.ones(3) / 3, mode="same"), raw
