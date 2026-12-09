"""MomentCam command line.

  python -m momentcam scan PATH              finds the moments and cuts them into clips
        PATH is one video, or a folder (for example DCIM/100GOPRO on the camera's SD card).
        --out DIR     write the results there instead of next to the videos
        --backup      also keep a small low-resolution copy of everything
        --discard     delete the originals, only after clips and backup are safely written
        --no-cut      only report, do not cut
  python -m momentcam missed VIDEO 12:30     "you missed the moment at 12:30" (saved for learning)
  python -m momentcam boring VIDEO 3         "clip number 3 was boring"
  python -m momentcam tune                   re-fit the model from all feedback so far
  python -m momentcam info FILE              what a GoPro file holds: camera, sensors, HiLight tags

GoPro files are scored from the camera's own motion sensors (fast, no video decoding). Any other video is
scored from the picture and the sound.
"""
import argparse, json, os, subprocess, sys, time
import numpy as np
from . import core, gopro, sensors

HOME = os.environ.get("MOMENTCAM_HOME", os.path.expanduser("~/.momentcam"))
LABELS = os.path.join(HOME, "labels.jsonl")
MODEL_FILE = {"video": os.path.join(HOME, "model.json"), "gopro": os.path.join(HOME, "model_gopro.json")}
DEFAULTS = {"video": core.DEFAULT_MODEL, "gopro": sensors.DEFAULT_MODEL}
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".360")
HILIGHT_BEFORE, HILIGHT_AFTER = 12.0, 5.0      # people press the button just after the thing happened


def _t(s):
    parts = [float(p) for p in str(s).split(":")]
    return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))


def _model(kind):
    return core.load_model(MODEL_FILE[kind], DEFAULTS[kind])


def _recordings(path):
    """One file is one recording. A folder holds many; chapters of one GoPro recording are joined."""
    if os.path.isdir(path):
        vids = sorted(os.path.join(path, n) for n in os.listdir(path)
                      if n.lower().endswith(VIDEO_EXT) and not n.startswith("."))
        return gopro.group_chapters(vids)
    return [[path]]


def _dir(first, out=None):
    """Folder that holds everything about one recording (clips, backup, report, cached features)."""
    name = os.path.splitext(os.path.basename(first))[0] + "_moments"
    return os.path.join(out, name) if out else os.path.join(os.path.dirname(first) or ".", name)


def _find_dir(video):
    """Where an earlier scan of this video put its results (remembered in HOME/scans.json)."""
    try:
        return json.load(open(os.path.join(HOME, "scans.json")))[os.path.abspath(video)]
    except (OSError, KeyError, ValueError):
        return _dir(video)


def _remember(video, d):
    os.makedirs(HOME, exist_ok=True)
    f = os.path.join(HOME, "scans.json")
    try:
        m = json.load(open(f))
    except (OSError, ValueError):
        m = {}
    m[os.path.abspath(video)] = os.path.abspath(d)
    json.dump(m, open(f, "w"), indent=1)


def _analyse(rec, d):
    """Features of one recording, cached in its folder. Returns a dict with kind, X, rest, seconds, chapters."""
    os.makedirs(d, exist_ok=True)
    fx, fm = os.path.join(d, "features.npy"), os.path.join(d, "features.json")
    fresh = os.path.exists(fx) and os.path.exists(fm) and all(
        not os.path.exists(p) or os.path.getmtime(fx) >= os.path.getmtime(p) for p in rec)
    if fresh:
        a = json.load(open(fm))
        a["X"] = np.load(fx)
        a["rest"] = np.array(a["rest"], bool)
        return a
    if gopro.is_gopro(rec[0]):
        r = sensors.read(rec)
        X, rest = sensors.normalise(r["F"])
        a = {"kind": "gopro", "camera": r["model"], "seconds": r["seconds"],
             "chapters": [[p, float(off), float(dur)] for p, off, dur in r["chapters"]],
             "hilights": [float(off + t) for p, off, _ in r["chapters"] for t in gopro.read_hilights(p)]}
    else:
        X = core.features(rec[0])
        rest = np.zeros(len(X), bool)
        a = {"kind": "video", "camera": None, "seconds": len(X), "chapters": [[rec[0], 0.0, float(len(X))]],
             "hilights": []}
    np.save(fx, X)
    json.dump(dict(a, rest=[bool(v) for v in rest]), open(fm, "w"))
    a["X"], a["rest"] = X, rest
    return a


def _score(a, model):
    if a["kind"] == "gopro":
        return sensors.score(a["X"], a["rest"], model)
    return core.score(a["X"], model), core.raw_score(a["X"], model)


def _moments(a, model):
    sc, raw = _score(a, model)
    ms = core.moments(sc, model, a["seconds"], raw)
    for m in ms:
        m["why"] = "score"
    # a HiLight tag is the owner saying "keep this": always a moment, whatever the score
    for t in a["hilights"]:
        ms.append({"start": max(0.0, t - HILIGHT_BEFORE), "end": min(float(a["seconds"]), t + HILIGHT_AFTER),
                   "peak": float(sc[min(len(sc) - 1, int(t))]), "why": "hilight"})
    ms.sort(key=lambda m: m["start"])
    out = []
    for m in ms:
        if out and m["start"] <= out[-1]["end"]:
            out[-1]["end"] = max(out[-1]["end"], m["end"])
            out[-1]["peak"] = max(out[-1]["peak"], m["peak"])
            if m["why"] == "hilight":
                out[-1]["why"] = "hilight"
        else:
            out.append(m)
    return out, sc


def _size(f):
    return os.path.getsize(f) if f and os.path.exists(f) else 0


def scan_one(rec, a_out, cut=True, backup=False, discard=False):
    """Scans one recording (a list of chapter files). Returns the report (also written as moments.json)."""
    d = _dir(rec[0], a_out)
    a = _analyse(rec, d)
    model = _model(a["kind"])
    ms, sc = _moments(a, model)
    chapters = [(p, off, dur) for p, off, dur in a["chapters"]]
    if cut:
        core.cut_recording(chapters, ms, d)
    bk = os.path.join(d, "backup_lowres.mp4")
    if backup or discard:
        # the camera's own small proxy files decode much faster than the full-size ones
        core.backup_recording([gopro.find_proxy(p) or p for p, _, _ in chapters], bk)
    kept = sum(m["end"] - m["start"] for m in ms)
    rep = {"video": rec[0], "files": list(rec), "kind": a["kind"], "camera": a["camera"], "seconds": a["seconds"],
           "moments": ms, "kept_seconds": round(kept, 1),
           "saved_percent": round(100 * (1 - kept / max(1, a["seconds"])), 1),
           "resting_seconds": int(np.sum(a["rest"])), "hilights": a["hilights"],
           "model_trained_on": model["trained_on"],
           "original_mb": round(sum(_size(p) for p in rec) / 1e6, 1),
           "clips_mb": round(sum(_size(m.get("file")) for m in ms) / 1e6, 1),
           "backup_mb": round(_size(bk) / 1e6, 1)}
    np.save(os.path.join(d, "score.npy"), sc)
    if discard:
        # delete the big originals only after the clips and the backup are really on disk
        safe = _size(bk) > 0 and (not cut or all(_size(m.get("file")) > 0 for m in ms))
        if safe:
            for p in rec:
                os.remove(p)
        rep["original_deleted"] = bool(safe)
    json.dump(rep, open(os.path.join(d, "moments.json"), "w"), indent=1)
    for p in rec:
        _remember(p, d)
    return rep


def scan(a):
    recs = _recordings(a.video)
    if not recs:
        sys.exit("no video files found in " + a.video)
    reports = []
    for rec in recs:
        try:
            reports.append(scan_one(rec, a.out, not a.no_cut, a.backup, a.discard))
        except Exception as e:                      # one broken file must not stop a whole card
            if len(recs) == 1:
                raise
            reports.append({"video": rec[0], "error": f"{type(e).__name__}: {e}"})
    if len(reports) == 1:
        print(json.dumps(reports[0], indent=1))
        return
    good = [r for r in reports if "error" not in r]
    total = {"recordings": len(reports), "failed": len(reports) - len(good),
             "seconds": sum(r["seconds"] for r in good), "kept_seconds": round(sum(r["kept_seconds"] for r in good), 1),
             "moments": sum(len(r["moments"]) for r in good),
             "original_mb": round(sum(r["original_mb"] for r in good), 1),
             "clips_mb": round(sum(r["clips_mb"] for r in good), 1),
             "backup_mb": round(sum(r["backup_mb"] for r in good), 1)}
    print(json.dumps({"total": total, "recordings": [
        {k: r.get(k) for k in ("video", "kind", "camera", "seconds", "kept_seconds", "error") if k in r}
        | {"moments": len(r.get("moments", []))} for r in reports]}, indent=1))


def _label(video, d, start, end, y, kind):
    os.makedirs(HOME, exist_ok=True)
    with open(LABELS, "a") as f:
        f.write(json.dumps({"video": os.path.abspath(video), "dir": os.path.abspath(d), "kind": kind,
                            "start": start, "end": end, "label": y, "at": time.time()}) + "\n")
    print("saved feedback:", "wanted" if y else "boring", f"{start:.0f}-{end:.0f}s")


def _report(d):
    f = os.path.join(d, "moments.json")
    return json.load(open(f)) if os.path.exists(f) else {}


def missed(a):
    t = _t(a.time)
    d = _find_dir(a.video)
    rep = _report(d)
    _label(a.video, d, max(0, t - 3), t + 3, 1, rep.get("kind", "video"))
    # give the moment back: from the original if it still exists, else from the low-res backup
    bk = os.path.join(d, "backup_lowres.mp4")
    dst = os.path.join(d, "recovered_%04d.mp4" % int(t))
    files = rep.get("files") or [a.video]
    try:
        if all(os.path.exists(p) for p in files):
            fm = os.path.join(d, "features.json")
            chapters = json.load(open(fm))["chapters"] if os.path.exists(fm) else [[a.video, 0.0, 1e9]]
            core.cut_span(chapters, max(0, t - 6), t + 6, dst)
            print("recovered clip:", dst, "(from original)")
        elif os.path.exists(bk):
            core.clip(bk, max(0, t - 6), t + 6, dst)
            print("recovered clip:", dst, "(from low-res backup)")
        else:
            print("nothing to recover from: no original and no backup")
    except subprocess.CalledProcessError:
        print("the feedback is saved, but cutting the clip failed")


def boring(a):
    d = _find_dir(a.video)
    rep = _report(d)
    m = rep["moments"][a.clip - 1]
    _label(a.video, d, m["start"], m["end"], 0, rep.get("kind", "video"))


def _features_of(L):
    f = os.path.join(L.get("dir") or _dir(L["video"]), "features.npy")
    return np.load(f) if os.path.exists(f) else None


def tune(a):
    if not os.path.exists(LABELS):
        sys.exit("no feedback yet")
    labels = [json.loads(line) for line in open(LABELS)]
    done = {}
    for kind in ("video", "gopro"):
        mine = [L for L in labels if L.get("kind", "video") == kind]
        samples = []
        for L in mine:
            X = _features_of(L)
            if X is None:
                continue
            for s in range(int(L["start"]), min(len(X), int(L["end"]) + 1)):
                samples.append((X[s], L["label"]))
        if not samples:
            continue
        if len({s[1] for s in samples}) < 2:
            # only one kind of feedback: add the recordings' calmest (or wildest) seconds as the other class
            other = 0 if samples[0][1] == 1 else 1
            n = len(samples)
            for d in {L.get("dir") or _dir(L["video"]) for L in mine}:
                f = os.path.join(d, "features.npy")
                if os.path.exists(f):
                    X = np.load(f)
                    idx = np.argsort(X.sum(axis=1))
                    pick = idx[:n] if other == 0 else idx[-n:]
                    samples += [(X[i], other) for i in pick]
        new = core.tune(samples, _model(kind))
        os.makedirs(HOME, exist_ok=True)
        json.dump(new, open(MODEL_FILE[kind], "w"), indent=1)
        done[kind] = new
    if not done:
        sys.exit("feedback exists, but the scanned recordings it points to are gone")
    print(json.dumps(done if len(done) > 1 else next(iter(done.values())), indent=1))


def info(a):
    i = gopro.read_info(a.file)
    i["hilights"] = gopro.read_hilights(a.file)
    i["proxy"] = gopro.find_proxy(a.file)
    print(json.dumps(i, indent=1, ensure_ascii=False))


def main(argv=None):
    p = argparse.ArgumentParser(prog="momentcam")
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("scan")
    s.add_argument("video", help="a video file, or a folder of videos (an SD card's DCIM/100GOPRO)")
    s.add_argument("--out", help="folder for the results (default: next to each video)")
    s.add_argument("--no-cut", action="store_true")
    s.add_argument("--backup", action="store_true", help="also keep a small low-res copy of everything")
    s.add_argument("--discard", action="store_true", help="delete the originals after clips and backup are saved")
    s.set_defaults(f=scan)
    s = sub.add_parser("missed"); s.add_argument("video"); s.add_argument("time"); s.set_defaults(f=missed)
    s = sub.add_parser("boring"); s.add_argument("video"); s.add_argument("clip", type=int); s.set_defaults(f=boring)
    s = sub.add_parser("tune"); s.set_defaults(f=tune)
    s = sub.add_parser("info"); s.add_argument("file"); s.set_defaults(f=info)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
