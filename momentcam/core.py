"""MomentCam core: find the interesting moments in long action-camera footage.

Level 0 model, on purpose simple: every second of video gets a score from
  - motion   (how much the picture changes between frames)
  - shake    (how unevenly it changes: bumps, turns, jumps)
  - sound    (loudness: wind, speed, shouting)
  - sound_jump (sudden change in loudness)
Seconds whose score passes a threshold become "moments", with a few seconds kept
before and after. The weights and the threshold are a tiny model (model.json)
that `tune` re-fits from the user's feedback (moments it missed, clips that were boring).
"""
import json, math, os, subprocess
import numpy as np

W, H, FPS, SR = 160, 90, 5, 8000
FEATURES = ["motion", "shake", "sound", "sound_jump"]
DEFAULT_MODEL = {"weights": [1.0, 0.6, 0.6, 0.4], "bias": 0.0, "threshold": 1.0,
                 "pre_roll": 4.0, "post_roll": 3.0, "min_len": 3.0, "min_core": 3.0, "merge_gap": 4.0,
                 "trained_on": 0}


def load_model(path, default=None):
    m = dict(default or DEFAULT_MODEL)
    if path and os.path.exists(path):
        m.update(json.load(open(path)))
    return m


def duration(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", video], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _video_feats(video):
    cmd = ["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={FPS},scale={W}:{H},format=gray",
           "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W * H
    prev, motion, shake = None, [], []
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        f = np.frombuffer(buf, np.uint8).astype(np.float32)
        if prev is not None:
            d = np.abs(f - prev).reshape(H, W)
            motion.append(d.mean())
            # split into a 3x3 grid: uneven change between cells = shake / fast turn
            cells = d[: H // 3 * 3, : W // 3 * 3].reshape(3, H // 3, 3, W // 3).mean(axis=(1, 3))
            shake.append(cells.std())
        prev = f
    p.wait()
    return np.array(motion), np.array(shake)


def _audio_feats(video, seconds):
    cmd = ["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    rms = np.zeros(seconds, np.float32)
    for s in range(min(seconds, len(a) // SR)):
        rms[s] = math.sqrt(float(np.mean(a[s * SR:(s + 1) * SR] ** 2)) + 1e-12)
    return rms


def _per_second(x, seconds):
    out = np.zeros(seconds, np.float32)
    for s in range(seconds):
        seg = x[s * FPS:(s + 1) * FPS]
        if len(seg):
            out[s] = seg.mean()
    return out


def _z(x):
    """Robust z-score: compare each second to what is normal for THIS video."""
    med = np.median(x)
    # floor the spread: in a very still video tiny noise must not look like action
    mad = max(np.median(np.abs(x - med)) * 1.4826, 0.25 * float(np.std(x)), 0.02 * float(np.max(np.abs(x))), 1e-6)
    return np.clip((x - med) / mad, -3, 12)


def features(video):
    """Returns array [seconds, 4] of normalised features."""
    seconds = int(math.ceil(duration(video)))
    motion, shake = _video_feats(video)
    m, s = _per_second(motion, seconds), _per_second(shake, seconds)
    snd = _audio_feats(video, seconds)
    jump = np.abs(np.diff(snd, prepend=snd[:1]))
    X = np.stack([_z(m), _z(s), _z(snd), _z(jump)], axis=1)
    return X


def raw_score(X, model):
    """Per-second score before smoothing (used to measure how long the action really lasted)."""
    raw = X @ np.array(model["weights"], np.float32) + model["bias"]
    return raw / max(1e-6, sum(abs(w) for w in model["weights"]))


def score(X, model):
    raw = X @ np.array(model["weights"], np.float32) + model["bias"]
    k = np.ones(3) / 3                      # smooth over 3 seconds
    return np.convolve(raw, k, mode="same") / max(1e-6, sum(abs(w) for w in model["weights"]))


def moments(sc, model, total, raw=None):
    hot = sc >= model["threshold"]
    segs, start = [], None
    for i, h in enumerate(hot):
        if h and start is None:
            start = i
        if not h and start is not None:
            segs.append([start, i]); start = None
    if start is not None:
        segs.append([start, len(hot)])
    # a bump or a camera shake is short; real action lasts. Drop hot stretches shorter than min_core,
    # unless another hot stretch is close enough to be the same event.
    core_len = model.get("min_core", 0)
    keep = []
    for i, (a, b) in enumerate(segs):
        near = any(j != i and min(abs(a - segs[j][1]), abs(segs[j][0] - b)) <= model["merge_gap"] for j in range(len(segs)))
        true_len = int((raw[a:b] >= model["threshold"]).sum()) if raw is not None else b - a
        if true_len >= core_len or near:
            keep.append([a, b])
    segs = keep
    out = []
    for a, b in segs:
        a2, b2 = max(0.0, a - model["pre_roll"]), min(float(total), b + model["post_roll"])
        if out and a2 - out[-1]["end"] <= model["merge_gap"]:
            out[-1]["end"] = b2
            out[-1]["peak"] = max(out[-1]["peak"], float(sc[a:b].max()))
        else:
            out.append({"start": a2, "end": b2, "peak": float(sc[a:b].max())})
    return [m for m in out if m["end"] - m["start"] >= model["min_len"]]


def _concat(parts, dst):
    """Joins files that have the same format into one, without re-encoding."""
    lst = dst + ".txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/").replace("'", "'\\''"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst],
                   check=True)
    os.remove(lst)


def cut_span(chapters, start, end, dst):
    """Copies [start, end] (seconds on the recording's clock) out of the recording, without re-encoding.
    chapters: list of (file, start_second_in_recording, length). A span that crosses from one chapter file
    into the next is cut from both and joined."""
    from . import gopro                     # here, not at the top: gopro.py must stay usable on its own
    parts = []
    for i, (path, off, dur) in enumerate(chapters):
        a, b = max(start, off), min(end, off + dur)
        if b - a <= 0.05:
            continue
        piece = dst if not parts else "%s.part%d.mp4" % (dst, i)
        head = ["ffmpeg", "-v", "error", "-y", "-ss", f"{a - off:.2f}", "-i", path, "-t", f"{b - a:.2f}"]
        plain = head + ["-c", "copy", piece]
        track = gopro.sensor_track_index(path)
        done = False
        if track is not None:
            # keep the GoPro sensor track in the clip, so the clip can still be analysed or stabilised later
            keep = head + ["-map", "0:v:0", "-map", "0:a:0?", "-map", f"0:{track}", "-c", "copy",
                           "-copy_unknown", "-tag:d", "gpmd", piece]
            done = subprocess.run(keep, capture_output=True).returncode == 0 and os.path.getsize(piece) > 0
        if not done:
            subprocess.run(plain, check=True)
        parts.append(piece)
    if len(parts) > 1:
        first = dst + ".part_first.mp4"
        os.replace(parts[0], first)
        parts[0] = first
        _concat(parts, dst)
        for p in parts:
            os.remove(p)
    return dst if parts else None


def cut_recording(chapters, ms, outdir):
    os.makedirs(outdir, exist_ok=True)
    files = []
    for i, m in enumerate(ms, 1):
        dst = cut_span(chapters, m["start"], m["end"], os.path.join(outdir, f"moment_{i:03d}.mp4"))
        m["file"] = dst
        files.append(dst)
    return files


def cut(video, ms, outdir):
    return cut_recording([(video, 0.0, float("inf"))], ms, outdir)


def tune(samples, model, epochs=400, lr=0.1):
    """samples: list of (feature_vector, label 1=wanted / 0=boring). Tiny logistic regression."""
    X = np.array([s[0] for s in samples], np.float32)
    y = np.array([s[1] for s in samples], np.float32)
    w = np.array(model["weights"], np.float32); b = float(model["bias"]) - model["threshold"] * float(np.abs(w).sum())
    for _ in range(epochs):
        p = 1 / (1 + np.exp(-(X @ w + b)))
        g = p - y
        w -= lr * (X.T @ g / len(y) + 0.01 * w)
        w = np.maximum(w, 0.0)          # more motion or sound never counts AGAINST a moment
        b -= lr * float(g.mean())
    norm = float(np.abs(w).sum())
    if norm < 1e-3:                     # feedback contradicts itself: keep the old model
        return dict(model)
    new = dict(model)
    new.update({"weights": [float(v) for v in w], "bias": 0.0, "threshold": float(-b / norm),
                "trained_on": int(len(y))})
    return new


def backup_recording(sources, dst, height=180, kbps=70):
    """Small low-resolution copy of the WHOLE recording, so a missed moment can still be recovered
    (and learned from) after the big originals are gone. sources: the chapter files, in order."""
    lst = dst + ".txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in sources:
            f.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/").replace("'", "'\\''"))
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                        "-map", "0:v:0", "-map", "0:a:0?", "-vf", f"fps=12,scale=-2:{height}",
                        "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kbps}k", "-maxrate", f"{2 * kbps}k",
                        "-bufsize", f"{4 * kbps}k", "-c:a", "aac", "-b:a", "16k", "-ar", "16000",
                        "-ac", "1", dst], check=True)
    finally:
        os.remove(lst)
    return dst


def backup(video, dst, height=180, kbps=70):
    return backup_recording([video], dst, height, kbps)


def clip(src, start, end, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}", "-i", src,
                    "-t", f"{end - start:.2f}", "-c", "copy", dst], check=True)
    return dst
