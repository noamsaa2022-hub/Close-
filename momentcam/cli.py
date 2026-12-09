"""MomentCam command line.

  python -m momentcam scan  ride.mp4            -> finds moments, cuts clips into ride_moments/
  python -m momentcam missed ride.mp4 12:30     -> "you missed the moment at 12:30" (saved for learning)
  python -m momentcam boring ride.mp4 3         -> "clip number 3 was boring"
  python -m momentcam tune                      -> re-fit the model from all feedback so far
"""
import argparse, json, os, sys, time
import numpy as np
from . import core

HOME = os.environ.get("MOMENTCAM_HOME", os.path.expanduser("~/.momentcam"))
MODEL, LABELS = os.path.join(HOME, "model.json"), os.path.join(HOME, "labels.jsonl")


def _t(s):
    parts = [float(p) for p in str(s).split(":")]
    return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))


def _cache(video):
    return os.path.splitext(video)[0] + "_moments"


def _feats(video):
    d = _cache(video); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "features.npy")
    if os.path.exists(f) and (not os.path.exists(video) or os.path.getmtime(f) >= os.path.getmtime(video)):
        return np.load(f)
    X = core.features(video); np.save(f, X); return X


def scan(a):
    model = core.load_model(MODEL)
    X = _feats(a.video); sc = core.score(X, model)
    ms = core.moments(sc, model, len(sc), core.raw_score(X, model))
    if not a.no_cut:
        core.cut(a.video, ms, _cache(a.video))
    bk = os.path.join(_cache(a.video), "backup_lowres.mp4")
    if a.backup or a.discard:
        core.backup(a.video, bk)
    kept = sum(m["end"] - m["start"] for m in ms)
    rep = {"video": a.video, "seconds": len(sc), "moments": ms, "kept_seconds": round(kept, 1),
           "saved_percent": round(100 * (1 - kept / max(1, len(sc))), 1), "model_trained_on": model["trained_on"]}
    size = lambda f: os.path.getsize(f) if os.path.exists(f) else 0
    rep["original_mb"] = round(size(a.video) / 1e6, 1)
    rep["clips_mb"] = round(sum(size(m.get("file", "")) for m in ms) / 1e6, 1)
    rep["backup_mb"] = round(size(bk) / 1e6, 1)
    json.dump(rep, open(os.path.join(_cache(a.video), "moments.json"), "w"), indent=1)
    if a.discard:
        # delete the big original only after the clips and the backup are really on disk
        if size(bk) > 0 and (a.no_cut or all(size(m.get("file", "")) > 0 for m in ms)):
            os.remove(a.video); rep["original_deleted"] = True
        else:
            rep["original_deleted"] = False
    print(json.dumps(rep, indent=1))


def _label(video, start, end, y):
    os.makedirs(HOME, exist_ok=True)
    with open(LABELS, "a") as f:
        f.write(json.dumps({"video": os.path.abspath(video), "start": start, "end": end, "label": y, "at": time.time()}) + "\n")
    print("saved feedback:", "wanted" if y else "boring", f"{start:.0f}-{end:.0f}s")


def missed(a):
    t = _t(a.time); _label(a.video, max(0, t - 3), t + 3, 1)
    # give the moment back: from the original if it still exists, else from the low-res backup
    d = _cache(a.video); bk = os.path.join(d, "backup_lowres.mp4")
    src = a.video if os.path.exists(a.video) else (bk if os.path.exists(bk) else None)
    if src:
        dst = os.path.join(d, "recovered_%04d.mp4" % int(t))
        core.clip(src, max(0, t - 6), t + 6, dst)
        print("recovered clip:", dst, "(from", "original)" if src == a.video else "low-res backup)")
    else:
        print("nothing to recover from: no original and no backup")


def boring(a):
    rep = json.load(open(os.path.join(_cache(a.video), "moments.json")))
    m = rep["moments"][a.clip - 1]; _label(a.video, m["start"], m["end"], 0)


def tune(a):
    if not os.path.exists(LABELS):
        sys.exit("no feedback yet")
    model, samples = core.load_model(MODEL), []
    for line in open(LABELS):
        L = json.loads(line)
        if not os.path.exists(L["video"]) and not os.path.exists(os.path.join(_cache(L["video"]), "features.npy")):
            continue
        X = _feats(L["video"])
        for s in range(int(L["start"]), min(len(X), int(L["end"]) + 1)):
            samples.append((X[s], L["label"]))
    if len({s[1] for s in samples}) < 2:
        # only one kind of feedback: add the video's calmest/most typical seconds as the other class
        for line in open(LABELS):
            L = json.loads(line)
            if os.path.exists(os.path.join(_cache(L["video"]), "features.npy")):
                X = _feats(L["video"]); other = 0 if samples[0][1] == 1 else 1
                idx = np.argsort(X.sum(axis=1)); pick = idx[: len(samples)] if other == 0 else idx[-len(samples):]
                samples += [(X[i], other) for i in pick]
    new = core.tune(samples, model)
    os.makedirs(HOME, exist_ok=True); json.dump(new, open(MODEL, "w"), indent=1)
    print(json.dumps(new, indent=1))


def main(argv=None):
    p = argparse.ArgumentParser(prog="momentcam"); sub = p.add_subparsers(required=True)
    s = sub.add_parser("scan"); s.add_argument("video"); s.add_argument("--no-cut", action="store_true"); s.add_argument("--backup", action="store_true", help="also keep a small low-res copy of everything"); s.add_argument("--discard", action="store_true", help="delete the original after clips and backup are saved"); s.set_defaults(f=scan)
    s = sub.add_parser("missed"); s.add_argument("video"); s.add_argument("time"); s.set_defaults(f=missed)
    s = sub.add_parser("boring"); s.add_argument("video"); s.add_argument("clip", type=int); s.set_defaults(f=boring)
    s = sub.add_parser("tune"); s.set_defaults(f=tune)
    a = p.parse_args(argv); a.f(a)


if __name__ == "__main__":
    main()
