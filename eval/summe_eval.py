"""Measure MomentCam against people: the SumMe benchmark (Gygli et al., ECCV 2014).

SumMe has 25 user videos. For each one, 15 to 18 people marked the parts worth keeping
(each person kept 5-15% of the video). We ask three things:
  1. Do the seconds the model scores highest overlap with what people picked? (F-score at 15%)
  2. Does the model's score rise and fall with the share of people who picked a second? (Spearman)
  3. How does that compare with a random pick, and with how much people agree among themselves?

  python3 eval/summe_eval.py /path/to/SumMe [--cache DIR] [--out results.json]

/path/to/SumMe must contain GT/*.mat and videos/*.mp4 (see eval/README.md for the download).
Needs scipy, only to read the .mat label files and for the rank correlation.
"""
import argparse, glob, json, os, sys
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from momentcam import core  # noqa: E402

BUDGET = 0.15   # the benchmark's rule: a summary may use at most 15% of the video


def f_vs_users(sel, users):
    """sel: bool per frame. users: bool [frames, people]. Mean and best F-score, as in SumMe's own script."""
    inter = (users & sel[:, None]).sum(0).astype(float)
    p = inter / max(1, int(sel.sum()))
    r = inter / np.maximum(1, users.sum(0))
    f = np.where(p + r > 0, 2 * p * r / np.maximum(p + r, 1e-12), 0.0)
    return float(f.mean()), float(f.max())


def pick(score_sec, fps, n_frames, budget=BUDGET):
    """Keep the best-scoring seconds until `budget` of the video is used. Returns bool per frame."""
    sel = np.zeros(n_frames, bool)
    limit = budget * n_frames
    for s in np.argsort(-score_sec, kind="stable"):
        a, b = int(round(s * fps)), min(n_frames, int(round((s + 1) * fps)))
        if sel.sum() + (b - a) > limit:
            break
        sel[a:b] = True
    return sel


def to_seconds(per_frame, fps, seconds):
    """Mean of a per-frame signal inside each second."""
    out = np.zeros(seconds)
    idx = np.minimum(seconds - 1, (np.arange(len(per_frame)) / fps).astype(int))
    np.add.at(out, idx, per_frame)
    cnt = np.bincount(idx, minlength=seconds)
    return out / np.maximum(1, cnt)


def spearman(a, b):
    from scipy.stats import spearmanr
    if np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return 0.0
    return float(spearmanr(a, b).statistic)


def smooth3(x):
    return np.convolve(x, np.ones(3) / 3, mode="same")


def _features_job(args):
    video, cache = args
    f = os.path.join(cache, os.path.splitext(os.path.basename(video))[0] + ".npy")
    if not os.path.exists(f):
        np.save(f, core.features(video))
    return f


def load(root, cache):
    """Returns a list of videos: name, features X [seconds, 4], users [frames, people] bool, fps."""
    import scipy.io
    os.makedirs(cache, exist_ok=True)
    gts = sorted(glob.glob(os.path.join(root, "GT", "*.mat")))
    vids = [os.path.join(root, "videos", os.path.splitext(os.path.basename(g))[0] + ".mp4") for g in gts]
    with Pool(4) as pool:
        feats = pool.map(_features_job, [(v, cache) for v in vids])
    data = []
    for g, f in zip(gts, feats):
        m = scipy.io.loadmat(g)
        data.append({"name": os.path.splitext(os.path.basename(g))[0], "X": np.load(f),
                     "users": m["user_score"] > 0, "fps": float(m["FPS"].ravel()[0])})
    return data


def evaluate(data, scorer, rng=None):
    """scorer(video dict) -> score per second. Returns per-video rows and the averages."""
    rows = []
    for d in data:
        users, fps, n = d["users"], d["fps"], len(d["users"])
        sc = np.asarray(scorer(d), float)
        seconds = len(sc)
        f_mean, f_max = f_vs_users(pick(sc, fps, n), users)
        gt_sec = to_seconds(users.mean(1), fps, seconds)
        rows.append({"video": d["name"], "f": f_mean, "f_best_person": f_max, "rho": spearman(sc, gt_sec)})
    avg = {k: float(np.mean([r[k] for r in rows])) for k in ("f", "f_best_person", "rho")}
    return rows, avg


def human_reference(data):
    """Each person against all the OTHER people: the agreement a perfect method could hope for."""
    rows = []
    for d in data:
        users, fps = d["users"], d["fps"]
        seconds = len(d["X"])
        fs, rhos = [], []
        for u in range(users.shape[1]):
            others = np.delete(users, u, axis=1)
            fs.append(f_vs_users(users[:, u], others)[0])
            rhos.append(spearman(to_seconds(users[:, u].astype(float), fps, seconds),
                                 to_seconds(others.mean(1), fps, seconds)))
        rows.append({"video": d["name"], "f": float(np.mean(fs)), "rho": float(np.mean(rhos))})
    return rows, {k: float(np.mean([r[k] for r in rows])) for k in ("f", "rho")}


def random_reference(data, runs=100, seed=0):
    rng = np.random.default_rng(seed)
    avgs = [evaluate(data, lambda d: smooth3(rng.random(len(d["X"]))))[1] for _ in range(runs)]
    return {k: float(np.mean([a[k] for a in avgs])) for k in avgs[0]}, \
           {k: float(np.std([a[k] for a in avgs])) for k in avgs[0]}


def uniform_scorer(d):
    """Evenly spread 3-second pieces: the usual 'no brain' baseline."""
    s = np.zeros(len(d["X"]))
    step = int(round(3 / BUDGET))
    for a in range(step // 2, len(s), step):
        s[a:a + 3] = 1.0 - a * 1e-6
    return s


def fit_ridge(train, lam=1.0):
    """Least-squares weights from features to 'share of people who picked this second'."""
    Xs, ys = [], []
    for d in train:
        gt = to_seconds(d["users"].mean(1), d["fps"], len(d["X"]))
        Xs.append(d["X"]); ys.append((gt - gt.mean()) / (gt.std() + 1e-9))
    X, y = np.vstack(Xs).astype(float), np.concatenate(ys)
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y)


def leave_one_out(data, lam=1.0):
    """Learn weights on 24 videos, test on the one left out; repeat for each video."""
    rows = []
    for i, d in enumerate(data):
        w = fit_ridge(data[:i] + data[i + 1:], lam)
        rows += evaluate([d], lambda v: smooth3(v["X"] @ w))[0]
    return rows, {k: float(np.mean([r[k] for r in rows])) for k in ("f", "f_best_person", "rho")}


def product_pipeline(data, model):
    """The real thing (threshold, pre/post roll, merging), with no 15% limit: how much it keeps and what it catches."""
    rows = []
    for d in data:
        users, fps, n = d["users"], d["fps"], len(d["users"])
        X = d["X"]; sc = core.score(X, model)
        ms = core.moments(sc, model, len(sc), core.raw_score(X, model))
        sel = np.zeros(n, bool)
        for m in ms:
            sel[int(m["start"] * fps):int(m["end"] * fps)] = True
        gt = users.mean(1)
        # of everything people picked (weighted by how many picked it), how much did we keep?
        recall = float((gt * sel).sum() / max(1e-9, gt.sum()))
        rows.append({"video": d["name"], "kept": float(sel.mean()), "recall_of_human_picks": recall,
                     "moments": len(ms)})
    return rows, {k: float(np.mean([r[k] for r in rows])) for k in ("kept", "recall_of_human_picks")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root"); ap.add_argument("--cache", default=None); ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = load(a.root, a.cache or os.path.join(a.root, "_momentcam_cache"))
    model = dict(core.DEFAULT_MODEL)
    res = {"videos": len(data), "budget": BUDGET}

    rows, res["level0"] = evaluate(data, lambda d: core.score(d["X"], model))
    res["level0_per_video"] = rows
    for i, name in enumerate(core.FEATURES):
        res["only_" + name] = evaluate(data, lambda d: smooth3(d["X"][:, i]))[1]
    res["uniform"] = evaluate(data, uniform_scorer)[1]
    res["random_mean"], res["random_std"] = random_reference(data)
    res["human_per_video"], res["human"] = human_reference(data)
    res["learned_leave_one_out_per_video"], res["learned_leave_one_out"] = leave_one_out(data)
    res["learned_weights_all_videos"] = [float(v) for v in fit_ridge(data)]
    res["pipeline_per_video"], res["pipeline"] = product_pipeline(data, model)

    def line(name, r, extra=""):
        print(f"{name:<28} F={r['f']:.3f}  rho={r['rho']:+.3f} {extra}")
    print(f"SumMe, {len(data)} videos, summary = best {int(BUDGET * 100)}% of each video")
    line("random (100 runs)", res["random_mean"], f"(F spread ±{res['random_std']['f']:.3f})")
    line("uniform pieces", res["uniform"])
    for name in core.FEATURES:
        line("only " + name, res["only_" + name])
    line("level 0 (default weights)", res["level0"])
    line("learned, leave-one-out", res["learned_leave_one_out"])
    line("people vs other people", res["human"])
    print("weights learned on all videos (motion, shake, sound, sound_jump):",
          [round(w, 3) for w in res["learned_weights_all_videos"]])
    p = res["pipeline"]
    print(f"real pipeline, default model: keeps {100 * p['kept']:.0f}% of the video, "
          f"catches {100 * p['recall_of_human_picks']:.0f}% of what people picked")
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
