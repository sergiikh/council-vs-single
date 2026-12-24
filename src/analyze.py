"""Three-vendor voting councils vs single-model options under a common dollar cap, on MathArena ArXivMath outputs.

  python src/fetch_matharena.py data/raw && python src/analyze.py data/raw

Writes results/*.csv, results/summary.json and figures/*.png. Costs nothing to run (no API calls).

Protocol (one definition used everywhere):
- A month's "problems" are all ArXivMath problems of that month. A model enters a month only if its attempt 0 exists
  for every problem. Accuracy and cost of a single call are taken from attempt 0.
- Options at a given budget: a single call of one model (k=1); self-consistency of one model over attempts 0-2
  (SC-3, only where three attempts exist for every problem); a council of three models from three vendors.
- Councils vote over normalized final answers without labels (vote.majority3); a three-way tie goes to the member
  with the best accuracy on the selection half. A label-assisted variant that merges all correct answers is kept as
  an optimistic upper bound only.
- Held-out evaluation: in each split, priors, costs, budget tiers and every choice use half A only; half B is used
  only to score. A chronological check chooses on earlier months and scores on the next month.
"""
from __future__ import annotations

import glob
import itertools
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vote import majority3, normalize  # noqa: E402

RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
RES, FIG = Path("results"), Path("figures")
RES.mkdir(exist_ok=True), FIG.mkdir(exist_ok=True)
SEED, SPLITS, BOOT, MARGIN = 0, 100, 5000, 0.03
TIERS = {"< $0.30": (0, 0.3), "$0.30-2": (0.3, 2), "> $2": (2, 1e9)}
BLUE, ORANGE, GRAY, INK = "#257de0", "#f47230", "#9a9a9a", "#191919"
rng = np.random.default_rng(SEED)

# ---------------- load ----------------
cols = ["problem_idx", "model_config", "idx_answer", "correct", "cost", "parsed_answer"]
frames = []
for f in sorted(glob.glob(str(RAW / "*.parquet"))):
    have = pq.read_schema(f).names
    frames.append(pd.read_parquet(f, columns=[c for c in cols if c in have]).assign(month=Path(f).name[:4]))
d = pd.concat(frames, ignore_index=True)
d["problem_idx"] = d.problem_idx.astype(str)
d["vendor"] = d.model_config.str.split("/").str[0]
d["norm"] = d.parsed_answer.map(normalize)
MONTHS = sorted(d.month.unique(), key=lambda m: (m[2:], m[:2]))


def month_data(m: str) -> dict:
    g = d[d.month == m]
    P = list(g.problem_idx.unique())
    n = len(P)
    a0 = g[g.idx_answer == 0]
    cov = a0.groupby("model_config").problem_idx.nunique()
    models = sorted(cov[cov == n].index)
    def mat(col, att):
        x = g[(g.idx_answer == att) & g.model_config.isin(models)].set_index(["model_config", "problem_idx"])[col]
        return x.unstack().reindex(index=models, columns=P)
    C = mat("correct", 0).values.astype(float)
    K = mat("cost", 0).values.astype(float)
    codes_all = {s: i for i, s in enumerate(pd.unique(g.norm))}
    A = mat("norm", 0).apply(lambda col: col.map(codes_all)).values
    vendor = np.array([x.split("/")[0] for x in models])
    # self-consistency over attempts 0-2 where complete
    sc = []
    for i, x in enumerate(models):
        cs = [mat("correct", t).loc[x] for t in range(3)]
        if all(c.notna().all() for c in cs):
            codes = np.stack([mat("norm", t).loc[x].map(codes_all).values for t in range(3)])[None]
            corr = np.stack([c.values for c in cs])[None]
            out = majority3(codes, corr)[0]
            out = np.where(out >= 0, out, corr[0, 0])          # tie -> first attempt
            cost = sum(mat("cost", t).loc[x].values for t in range(3))
            sc.append(dict(model=x, C=out.astype(float), K=cost.astype(float)))
    trip = np.array([t for t in itertools.combinations(range(len(models)), 3)
                     if len(set(vendor[list(t)])) == 3], dtype=int).reshape(-1, 3)
    codes = A[trip]                                           # (T, 3, n)
    corr = C[trip]
    maj = majority3(codes, corr)                              # label-free
    opt_codes = np.where(corr == 1, -1, codes)                # label-assisted: all correct answers merged
    maj_opt = majority3(opt_codes, corr)
    return dict(month=m, n=n, models=models, vendor=vendor, C=C, K=K, sc=sc, trip=trip, maj=maj, maj_opt=maj_opt)


MD = {m: month_data(m) for m in MONTHS}


def council_outcome(md: dict, prior: np.ndarray, opt: bool = False) -> np.ndarray:
    """(T, n) correctness of every council, ties broken by `prior` (one value per model)."""
    maj = md["maj_opt"] if opt else md["maj"]
    winner = md["trip"][np.arange(len(md["trip"])), np.argmax(prior[md["trip"]], axis=1)]
    return np.where(maj >= 0, maj, md["C"][winner]).astype(float)


def single_options(md: dict) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Per-problem correctness and cost of every single-model option (k=1 and SC-3)."""
    Cs = [md["C"]] + [s["C"][None] for s in md["sc"]]
    Ks = [md["K"]] + [s["K"][None] for s in md["sc"]]
    names = [f"{x} k=1" for x in md["models"]] + [f"{s['model']} SC-3" for s in md["sc"]]
    return np.vstack(Cs), np.vstack(Ks), names


# ---------------- 1. held-out halves ----------------
rows = []
for m, md in MD.items():
    n, T = md["n"], len(md["trip"])
    if T == 0:
        continue
    SC, SK, snames = single_options(md)
    k1 = np.arange(len(md["models"]))
    for s in range(SPLITS):
        idx = rng.permutation(n)
        a, b = idx[: n // 2], idx[n // 2:]
        prior = md["C"][:, a].mean(1)
        V = council_outcome(md, prior)
        Vopt = council_outcome(md, prior, opt=True)
        tcost = md["K"][:, a].mean(1)[md["trip"]].sum(1)
        scost = SK[:, a].mean(1)
        for tier, (lo, hi) in TIERS.items():
            cand = np.where((tcost >= lo) & (tcost < hi))[0]
            if len(cand) == 0:
                continue
            ti = cand[np.argmax(V[cand][:, a].mean(1))]
            ok = np.where(scost <= tcost[ti])[0]
            if len(ok) == 0:
                continue
            si = ok[np.argmax(SC[ok][:, a].mean(1))]
            ok1 = ok[np.isin(ok, k1)]
            s1 = ok1[np.argmax(SC[ok1][:, a].mean(1))] if len(ok1) else si
            mem = md["trip"][ti]
            best_mem = mem[np.argmax(md["C"][mem][:, a].mean(1))]
            rows.append(dict(month=m, tier=tier, split=s, council=V[ti, b].mean(), council_opt=Vopt[ti, b].mean(),
                             oracle=md["C"][mem][:, b].max(0).mean(), member=md["C"][best_mem, b].mean(),
                             single=SC[si, b].mean(), single_k1=SC[s1, b].mean(), single_is_sc="SC-3" in snames[si],
                             council_usd=md["K"][mem][:, b].mean(1).sum(), single_usd=SK[si, b].mean(),
                             candidates=len(cand)))
H = pd.DataFrame(rows)
H.to_csv(RES / "heldout_splits.csv", index=False)


def boot_ci(per_month: np.ndarray) -> list[float]:
    bs = [rng.choice(per_month, len(per_month)).mean() for _ in range(BOOT)]
    return [round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])]


heldout = {}
for tier in TIERS:
    t = H[H.tier == tier]
    if t.empty:
        continue
    pm = t.groupby("month").agg(g=("council", "mean"), s=("single", "mean"), s1=("single_k1", "mean"),
                                o=("council_opt", "mean"), orc=("oracle", "mean"), mem=("member", "mean"))
    gain = (pm.g - pm.s).values
    ci = boot_ci(gain)
    loo = [round(float(np.delete(gain, i).mean()), 4) for i in range(len(gain))]
    g_or, g_vote = (pm.orc - pm.mem).mean(), (pm.g - pm.mem).mean()
    heldout[tier] = dict(
        months=len(pm), problems_scored=int(sum(MD[m]["n"] - MD[m]["n"] // 2 for m in pm.index)),
        council=round(pm.g.mean(), 4), best_single_option=round(pm.s.mean(), 4), best_single_k1=round(pm.s1.mean(), 4),
        gain_vs_single_option=round(float(gain.mean()), 4), ci95=ci,
        within_margin=bool(ci[0] > -MARGIN and ci[1] < MARGIN),
        gain_vs_single_k1=round(float((pm.g - pm.s1).mean()), 4),
        gain_label_assisted=round(float((pm.o - pm.s).mean()), 4),
        leave_one_month_out=[min(loo), max(loo)],
        oracle_gain_over_member=round(float(g_or), 4), vote_gain_over_member=round(float(g_vote), 4),
        share_of_oracle_gain_realized=round(float(g_vote / g_or), 3) if g_or > 0 else None,
        council_usd=round(t.council_usd.mean(), 3), single_usd=round(t.single_usd.mean(), 3),
        single_choice_was_sc3=round(float(t.single_is_sc.mean()), 3),
        per_month_gain={m: round(float(v), 4) for m, v in zip(pm.index, gain)})

# ---------------- 2. chronological check ----------------
hist_c, hist_s, chrono = {}, {}, []
for m in MONTHS:
    md = MD[m]
    names = md["models"]
    prev_acc = d[(d.month.map(MONTHS.index) < MONTHS.index(m)) & (d.idx_answer == 0)].groupby("model_config").correct.mean()
    prior = np.array([prev_acc.get(x, 0.5) for x in names])
    SC, SK, snames = single_options(md)
    if len(md["trip"]) and hist_c:
        V = council_outcome(md, prior)
        keys = ["|".join(names[i] for i in t) for t in md["trip"]]
        for tier, (lo, hi) in TIERS.items():
            best = None
            for k, key in enumerate(keys):
                h = hist_c.get(key)
                if h and h[1] >= 20 and lo <= h[2] / h[1] < hi and (best is None or h[0] / h[1] > best[1]):
                    best = (k, h[0] / h[1], h[2] / h[1])
            if best is None:
                continue
            sbest = None
            for j, sn in enumerate(snames):
                h = hist_s.get(sn)
                if h and h[1] >= 20 and h[2] / h[1] <= best[2] and (sbest is None or h[0] / h[1] > sbest[1]):
                    sbest = (j, h[0] / h[1])
            if sbest is None:
                continue
            chrono.append(dict(month=m, tier=tier, council=V[best[0]].mean(), single=SC[sbest[0]].mean(),
                               council_name=keys[best[0]], single_name=snames[sbest[0]],
                               council_usd=md["K"][md["trip"][best[0]]].mean(1).sum(), single_usd=SK[sbest[0]].mean()))
    # add this month to history (in-month priors are fine here: this is training data for later months)
    if len(md["trip"]):
        V_in = council_outcome(md, md["C"].mean(1))
        for k, t in enumerate(md["trip"]):
            key = "|".join(names[i] for i in t)
            h = hist_c.setdefault(key, [0.0, 0, 0.0])
            h[0] += V_in[k].sum(); h[1] += md["n"]; h[2] += md["K"][t].sum(0).sum()
    for j, sn in enumerate(snames):
        h = hist_s.setdefault(sn, [0.0, 0, 0.0])
        h[0] += SC[j].sum(); h[1] += md["n"]; h[2] += SK[j].sum()
CH = pd.DataFrame(chrono)
CH.to_csv(RES / "chronological.csv", index=False)
chronological = {}
for tier, t in CH.groupby("tier"):
    gain = (t.council - t.single).values
    chronological[tier] = dict(months=len(t), gain=round(float(gain.mean()), 4), ci95=boot_ci(gain),
                               council_usd=round(t.council_usd.mean(), 3), single_usd=round(t.single_usd.mean(), 3))

# ---------------- 3. error overlap, pairs matched on BOTH accuracies ----------------
pairs = []
for m, md in MD.items():
    C, v = md["C"], md["vendor"]
    acc = C.mean(1)
    for i, j in itertools.combinations(range(len(acc)), 2):
        lo, hi = (i, j) if acc[i] <= acc[j] else (j, i)
        pairs.append(dict(month=m, a=md["models"][lo], b=md["models"][hi], acc_lo=acc[lo], acc_hi=acc[hi],
                          same_vendor=v[i] == v[j], both_wrong=((1 - C[i]) * (1 - C[j])).mean(),
                          indep=(1 - acc[i]) * (1 - acc[j])))
PR = pd.DataFrame(pairs)
PR.to_csv(RES / "pairs.csv", index=False)
diffs = []
for m, g in PR.groupby("month"):
    cross = g[~g.same_vendor]
    for _, r in g[g.same_vendor].iterrows():
        mt = cross[(abs(cross.acc_lo - r.acc_lo) <= 0.05) & (abs(cross.acc_hi - r.acc_hi) <= 0.05)]
        if len(mt):
            diffs.append(dict(month=m, same=r.both_wrong, cross=mt.both_wrong.mean(), indep=r.indep, matches=len(mt)))
DF = pd.DataFrame(diffs)
pm = DF.groupby("month").apply(lambda x: (x.same - x.cross).mean(), include_groups=False).values
overlap = dict(matched_same_vendor_pairs=len(DF), months=int(DF.month.nunique()),
               p_both_wrong_same_vendor=round(DF.same.mean(), 4), p_both_wrong_cross_vendor=round(DF.cross.mean(), 4),
               p_both_wrong_if_independent=round(DF.indep.mean(), 4),
               difference_same_minus_cross=round(float(pm.mean()), 4), ci95=boot_ci(pm))

summary = dict(
    data=dict(problems=int(sum(md["n"] for md in MD.values())), months=len(MONTHS),
              model_configs=int(d.model_config.nunique()), vendors=int(d.vendor.nunique()), graded_attempts=int(len(d)),
              three_vendor_councils=int(sum(len(md["trip"]) for md in MD.values())),
              sc3_options=int(sum(len(md["sc"]) for md in MD.values()))),
    heldout=heldout, chronological=chronological, error_overlap_matched=overlap,
    settings=dict(seed=SEED, splits=SPLITS, bootstrap=BOOT, equivalence_margin_post_hoc=MARGIN))
(RES / "summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))

# ---------------- figures ----------------
plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRAY, "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})
show = [m for m in MONTHS if len(MD[m]["trip"])][-6:]
fig, axes = plt.subplots(2, 3, figsize=(11, 6.4), sharey=True)
for ax, m in zip(axes.flat, show):
    md = MD[m]
    V = council_outcome(md, md["C"].mean(1))
    tc = md["K"].mean(1)[md["trip"]].sum(1)
    ax.scatter(tc, V.mean(1), s=8, color=ORANGE, alpha=0.25, linewidths=0, label="three-vendor council (vote)")
    SC, SK, _ = single_options(md)
    sacc, scost = SC.mean(1), SK.mean(1)
    ax.scatter(scost, sacc, s=26, color=BLUE, edgecolors="white", linewidths=1, zorder=3, label="single model (k=1 or SC-3)")
    o = np.argsort(scost)
    ax.step(scost[o], np.maximum.accumulate(sacc[o]), where="post", color=BLUE, lw=1.5, zorder=2)
    ax.set_xscale("log")
    ax.set_title(f"ArXivMath {m[:2]}/20{m[2:]} ({md['n']} problems)", fontsize=9, color=INK)
    ax.grid(alpha=0.2, lw=0.5)
for ax in axes[-1]:
    ax.set_xlabel("\\$ per problem (log scale)")
for ax in axes[:, 0]:
    ax.set_ylabel("accuracy")
axes.flat[0].legend(loc="lower right", frameon=False, fontsize=8)
fig.suptitle("In-sample view: councils vs the best single-model option at each price (blue step line)",
             x=0.01, ha="left", color=INK)
fig.tight_layout()
fig.savefig(FIG / "cost_frontier.png", dpi=160)

fig, ax = plt.subplots(figsize=(7.2, 3.4))
ax.axvspan(-MARGIN * 100, MARGIN * 100, color=GRAY, alpha=0.12, lw=0)
labels = []
for y, (tier, s) in enumerate(heldout.items()):
    lo, hi = s["ci95"]
    ax.plot([lo * 100, hi * 100], [y, y], color=ORANGE, lw=2, solid_capstyle="round")
    ax.scatter([s["gain_vs_single_option"] * 100], [y], color=ORANGE, s=50, zorder=3, edgecolors="white", linewidths=1.5)
    ax.text(hi * 100 + 0.4, y, f"{s['gain_vs_single_option'] * 100:+.1f} pp; council \\${s['council_usd']:.2f} "
            f"vs single \\${s['single_usd']:.2f}", va="center", fontsize=8, color=INK)
    labels.append(f"budget {tier}".replace("$", "\\$") + f"\n{s['months']} months")
ax.axvline(0, color=GRAY, lw=1)
ax.set_yticks(range(len(labels)), labels)
ax.set_xlabel("council minus best single-model option, held-out half (pp, 95% CI over months)")
ax.set_xlim(-6, 10)
ax.set_title(f"Both chosen on one half of each month, scored on the other (shaded: ±{MARGIN * 100:.0f} pp)",
             fontsize=9, color=INK, loc="left")
fig.tight_layout()
fig.savefig(FIG / "heldout_gain.png", dpi=160)

fig, ax = plt.subplots(figsize=(6.4, 3.2))
vals = [overlap["p_both_wrong_if_independent"], overlap["p_both_wrong_cross_vendor"], overlap["p_both_wrong_same_vendor"]]
names = ["if errors were\nindependent", "different vendors\n(matched accuracy)", "same vendor"]
ax.barh(range(3), [v * 100 for v in vals], color=[GRAY, BLUE, ORANGE], height=0.55)
for y, v in enumerate(vals):
    ax.text(v * 100 + 0.2, y, f"{v * 100:.1f}%", va="center", fontsize=8, color=INK)
ax.set_yticks(range(3), names)
ax.set_xlabel("share of problems where both models of a pair are wrong")
ax.set_title(f"{overlap['matched_same_vendor_pairs']} same-vendor pairs, each matched to cross-vendor pairs "
             "of similar accuracy", fontsize=9, color=INK, loc="left")
fig.tight_layout()
fig.savefig(FIG / "error_overlap.png", dpi=160)
