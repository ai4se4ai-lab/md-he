"""Generate the paper's statistical figures from recorded run data (no values are typed in by hand).

Every figure reads artefacts written by the experiment code: E2-seq rows (rows.jsonl), runtime and
fault-injection probe JSON, the 1024-mask matrix JSON and SWE-CI episode summaries. Figures are written
to paper/figures/pdf/ and the numbers behind each figure to paper/generated/figures.json so that the
claims ledger can cite them.  Run:  .venv/bin/python paper/scripts/gen_figures.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ART = REPO / "artifacts"
OUT = REPO / "paper" / "figures" / "pdf"
GEN = REPO / "paper" / "generated"

# E2-seq v4 runs (same IDs as gen_exhibits.V4_RUNS)
V4 = {"qwen3.8:27b": "20261221T014343_seqedit_qwen3.8_27b",
      "qwen3-coder:30b (strict)": "20261220T222308_seqedit_qwen3-coder_30b",
      "qwen3-coder:30b (lenient)": "20261221T053347_seqedit_qwen3-coder_30b",
      "devstral:24b (lenient)": "20261222T104914_seqedit_devstral_24b"}
ARMS = ["PY", "DSL-U", "DSL-C", "TYPED", "RULES"]
# reference categorical palette, slots 1-5 in fixed order (validated on the adjacent pairlist);
# unchecked arms are dashed and every arm has its own marker, so identity never rests on colour alone
COL = {"PY": "#257de0", "DSL-U": "#f47230", "DSL-C": "#00b894", "TYPED": "#f2a600", "RULES": "#ee7fac"}
MRK = {"PY": "o", "DSL-U": "s", "DSL-C": "^", "TYPED": "D", "RULES": "v"}
LS = {"PY": (0, (4, 2)), "DSL-U": (0, (4, 2)), "DSL-C": "-", "TYPED": "-", "RULES": "-"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["DejaVu Serif"], "mathtext.fontset": "dejavuserif",
    "font.size": 7.5, "axes.titlesize": 7.5, "axes.labelsize": 7.5, "legend.fontsize": 7,
    "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "lines.linewidth": 1.4, "lines.markersize": 3.5, "pdf.fonttype": 42, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02})
WIDTH = 4.75  # inches, svjour3 smallextended text width
NUMBERS: dict = {}


def rows(run: str) -> list[dict]:
    p = ART / "runs" / run / "rows.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def by_traj(rs, arm):
    out = {}
    for r in rs:
        if r["arm"] == arm:
            out.setdefault((r.get("chain", "A"), r["seed"]), []).append(r)
    return {k: sorted(v, key=lambda r: r["step"]) for k, v in out.items()}


def boot_band(mat: np.ndarray, B=4000, seed=7):
    """Percentile bootstrap over trajectories (rows) of the column means."""
    rng = np.random.default_rng(seed)
    n = mat.shape[0]
    idx = rng.integers(0, n, size=(B, n))
    means = mat[idx].mean(axis=1)
    return mat.mean(axis=0), np.percentile(means, 2.5, axis=0), np.percentile(means, 97.5, axis=0)


def panel_label(ax, s):
    ax.set_title(s, loc="left", fontsize=7.5, color=INK, pad=3)


def arm_legend(fig, arms=ARMS, y=1.0, ncol=5):
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=COL[a], ls=LS[a], marker=MRK[a], label=a + (" (unchecked)" if a in ("PY", "DSL-U") else ""))
         for a in arms]
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, y), ncol=ncol, frameon=False,
               handlelength=2.4, columnspacing=1.2)


# --------------------------------------------------------------------------- E2-seq: per-step lines
def fig_seq_steps():
    eds = list(V4)
    fig, axes = plt.subplots(len(eds), 3, figsize=(WIDTH, 1.55 * len(eds) + 0.3), sharex=True)
    letters = iter("abcdefghijklmnop")
    nums = {}
    for i, ed in enumerate(eds):
        rs = rows(V4[ed])
        nums[ed] = {}
        for a in ARMS:
            tr = by_traj(rs, a)
            if not tr:
                continue
            keys = sorted(tr)
            valid = np.array([[float(r["harness_valid"]) for r in tr[k]] for k in keys])
            cv = np.array([np.cumsum([float(r["deployed"] and r["intent_ok"] and r["harness_valid"]) for r in tr[k]])
                           for k in keys])
            met = np.array([[float(r["harness_valid"]) * sum(all(v is True for v in w.values())
                                                             for w in r["witness"].values()) for r in tr[k]]
                            for k in keys])
            x = np.arange(1, valid.shape[1] + 1)
            for j, mat in enumerate((valid, cv, met)):
                m, lo, hi = boot_band(mat)
                ax = axes[i, j]
                ax.fill_between(x, lo, hi, color=COL[a], alpha=0.13, lw=0)
                ax.plot(x, m, color=COL[a], ls=LS[a], marker=MRK[a], mec="white", mew=0.4)
            nums[ed][a] = {"valid_share_by_step": valid.mean(0).round(3).tolist(),
                           "cum_cv_by_step": cv.mean(0).round(3).tolist(),
                           "valid_met_by_step": met.mean(0).round(3).tolist(), "trajectories": len(keys)}
        titles = ("share of harnesses\npassing the verifier", "cumulative correct-\nand-valid steps",
                  "intents witnessed in a\nvalid current harness")
        for j in range(3):
            ax = axes[i, j]
            panel_label(ax, f"({next(letters)})" + (f" {titles[j]}" if i == 0 else ""))
            ax.set_xticks(range(1, 8))
        axes[i, 2].set_ylim(-0.2, 7.2)
        axes[i, 0].set_ylim(-0.04, 1.04)
        axes[i, 0].set_ylabel(ed.replace(" (", "\n("), fontsize=7)
        axes[i, 1].set_ylim(-0.2, 7.2)
    for j in range(3):
        axes[-1, j].set_xlabel("chain step")
    arm_legend(fig, y=1.0)
    fig.tight_layout(h_pad=0.6, w_pad=0.8)
    fig.savefig(OUT / "seqv4_steps.pdf")
    plt.close(fig)
    NUMBERS["seqv4_steps"] = nums


# --------------------------------------------------------------------------- E2-seq: per-trajectory violins
def traj_measures(tr):
    out = []
    for k, rs in tr.items():
        fin = rs[-1]
        met = sum(all(v is True for v in w.values()) for w in fin["witness"].values())
        out.append({"cv": sum(r["deployed"] and r["intent_ok"] and r["harness_valid"] for r in rs),
                    "faulty": sum(r["latent_fault"] for r in rs),
                    "fvi": met if fin["harness_valid"] else 0,
                    "tokens": sum(r["tokens"] for r in rs) / 1000})
    return out


def violin(ax, data, positions, colors, discrete):
    for d, p, c in zip(data, positions, colors):
        d = np.asarray(d, float)
        if np.ptp(d) > 0:
            vp = ax.violinplot([d], positions=[p], widths=0.8, showextrema=False,
                               bw_method=0.45 if discrete else "scott")
            for b in vp["bodies"]:
                b.set_facecolor(c); b.set_edgecolor(c); b.set_alpha(0.28); b.set_linewidth(0.6)
        rng = random.Random(int(p * 100))
        jit = [p + rng.uniform(-0.17, 0.17) for _ in d]
        yj = [v + (rng.uniform(-0.12, 0.12) if discrete else 0) for v in d]
        ax.scatter(jit, yj, s=5, color=c, edgecolor="white", linewidth=0.3, zorder=3)
        ax.hlines(np.median(d), p - 0.28, p + 0.28, color=INK, lw=1.1, zorder=4)
        ax.plot([p], [d.mean()], marker="D", ms=2.6, color="white", mec=INK, mew=0.6, zorder=5)


def fig_seq_violins():
    eds = list(V4)
    meas = [("cv", "correct-and-\nvalid steps", True), ("faulty", "faulty\ndeployments", True),
            ("fvi", "valid intents\nin final harness", True), ("tokens", "editor tokens\n(thousands)", False)]
    fig, axes = plt.subplots(len(eds), 4, figsize=(WIDTH, 1.45 * len(eds) + 0.35))
    letters = iter("abcdefghijklmnop")
    nums = {}
    for i, ed in enumerate(eds):
        rs = rows(V4[ed])
        per = {a: traj_measures(by_traj(rs, a)) for a in ARMS}
        nums[ed] = {a: {m: {"median": float(np.median([x[m] for x in per[a]])),
                            "mean": round(float(np.mean([x[m] for x in per[a]])), 3)} for m, _, _ in meas}
                    for a in ARMS}
        for j, (m, title, disc) in enumerate(meas):
            ax = axes[i, j]
            violin(ax, [[x[m] for x in per[a]] for a in ARMS], range(len(ARMS)), [COL[a] for a in ARMS], disc)
            ax.set_xticks(range(len(ARMS)))
            ax.set_xticklabels(ARMS, rotation=45, ha="right", fontsize=6)
            ax.grid(axis="x", visible=False)
            panel_label(ax, f"({next(letters)})" + (f" {title}" if i == 0 else ""))
            if m in ("cv", "faulty", "fvi"):
                ax.set_ylim(-0.6, 7.6)
        axes[i, 0].set_ylabel(ed.replace(" (", "\n("), fontsize=7)
    fig.tight_layout(h_pad=0.5, w_pad=0.5)
    fig.savefig(OUT / "seqv4_violins.pdf")
    plt.close(fig)
    NUMBERS["seqv4_violins"] = nums


# --------------------------------------------------------------------------- E2-seq: per-intent heatmaps
def fig_seq_intents():
    eds = list(V4)
    intents = None
    ncol = 2 if len(eds) > 3 else len(eds)
    nrow = -(-len(eds) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(WIDTH, 2.1 * nrow + 0.2), sharey=True, squeeze=False)
    axes = axes.flatten()
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seqblue", ["#f4f8fd", "#257de0", "#0b3a75"])
    nums = {}
    for i, ed in enumerate(eds):
        rs = rows(V4[ed])
        intents = intents or sorted({r["intent"] for r in rs},
                                    key=lambda s: ["LocalizationContextRepair", "PatchApplyRecovery",
                                                   "RollbackOnBrokenBuild", "RegressionEvidence",
                                                   "ReportSchemaMigration", "RegressionAwareValidation",
                                                   "ReplaceObsoleteTestTool"].index(s)
                                    if s in ["LocalizationContextRepair", "PatchApplyRecovery",
                                             "RollbackOnBrokenBuild", "RegressionEvidence",
                                             "ReportSchemaMigration", "RegressionAwareValidation",
                                             "ReplaceObsoleteTestTool"] else 99)
        M = np.zeros((len(intents), len(ARMS)))
        for r in rs:
            if r["deployed"] and r["intent_ok"] and r["harness_valid"]:
                M[intents.index(r["intent"]), ARMS.index(r["arm"])] += 1
        nums[ed] = {it: dict(zip(ARMS, M[k].astype(int).tolist())) for k, it in enumerate(intents)}
        ax = axes[i]
        ax.imshow(M, cmap=cmap, vmin=0, vmax=15, aspect="auto")
        for (y, x), v in np.ndenumerate(M):
            ax.text(x, y, f"{int(v)}", ha="center", va="center", fontsize=6,
                    color="white" if v >= 8 else INK)
        ax.set_xticks(range(len(ARMS)))
        ax.set_xticklabels(ARMS, rotation=45, ha="right", fontsize=6)
        ax.set_yticks(range(len(intents)))
        ax.set_yticklabels(intents, fontsize=6)
        if i < len(eds) - ncol:
            ax.set_xticklabels([])
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
        panel_label(ax, f"({'abcd'[i]}) " + ed.replace(" (", "\n("))
    fig.tight_layout(w_pad=0.4)
    fig.savefig(OUT / "seqv4_intents.pdf")
    plt.close(fig)
    NUMBERS["seqv4_intents"] = {"cell": "trajectories (of 15) in which the intent was deployed correct and valid",
                                **nums}


# --------------------------------------------------------------------------- E2-seq: runtime probes
def fig_probes():
    eds = list(V4)
    kinds = [("runtime", "(a) plain probe:\nfinals with a fault"),
             ("faults", "(b) injected faults:\nfinals that deadlock"),
             ("regression", "(c) live regression:\nfinals detecting it")]
    kinds = [k for k in kinds if all((ART / "analysis" / f"seqedit_{k[0]}_{V4[e]}.json").exists() for e in eds)]
    fig, axes = plt.subplots(1, len(kinds), figsize=(WIDTH, 1.8), sharey=True, squeeze=False)
    axes = axes[0]
    nums = {}
    w = 0.8 / len(eds)
    for j, (kind, title) in enumerate(kinds):
        ax = axes[j]
        for i, ed in enumerate(eds):
            d = json.loads((ART / "analysis" / f"seqedit_{kind}_{V4[ed]}.json").read_text())
            cnt = []
            for a in ARMS:
                ks = [k for k in d if k.split("_s")[0].split("_")[-1] == a and "_s" in k]
                if kind == "regression":
                    bad = sum(1 for k in ks if not d[k].get("crash") and d[k]["detected"] > 0)
                elif kind == "runtime":
                    bad = sum(1 for k in ks if d[k].get("crash") or d[k]["deadlocks"] or d[k]["stale_reads"]
                              or d[k]["incompatible_writes"] or d[k]["gate_violations"])
                else:
                    bad = sum(1 for k in ks if any(isinstance(v, dict) and (v.get("deadlocks") or v.get("crash"))
                                                   for v in d[k].values()))
                cnt.append(bad)
            nums.setdefault(kind, {})[ed] = dict(zip(ARMS, cnt))
            x = np.arange(len(ARMS)) + (i - (len(eds) - 1) / 2) * w
            hatch = ["", "////", "....", "xxxx"][i]
            ax.bar(x, cnt, width=w - 0.03, color=["#257de0", "#6a4ce2", "#00b894", "#f47230"][i], alpha=0.85,
                   hatch=hatch, edgecolor="white", linewidth=0.4, label=ed)
        ax.set_xticks(range(len(ARMS)))
        ax.set_xticklabels(ARMS, fontsize=6, rotation=45, ha="right")
        ax.set_ylim(0, 15.5)
        ax.grid(axis="x", visible=False)
        panel_label(ax, title)
    axes[0].set_ylabel("final harnesses (of 15)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
    fig.tight_layout(w_pad=0.6)
    fig.savefig(OUT / "seqv4_probes.pdf")
    plt.close(fig)
    NUMBERS["seqv4_probes"] = {"label": "FIXTURE probes (not benchmark measurements)", **nums}


# --------------------------------------------------------------------------- 1024-mask matrix
def fig_matrix():
    d = json.loads((ART / "matrix" / "matrix_components10.json").read_text())
    by_k = {}
    for r in d["rows"]:
        k = r["mask10"].count("1")
        by_k.setdefault(k, []).append(sum(bool(v) for v in r["detected"].values()))
    ks = sorted(by_k)
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 1.9), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    for k in ks:
        v = np.asarray(by_k[k], float)
        if np.ptp(v) > 0:
            vp = ax.violinplot([v], positions=[k], widths=0.85, showextrema=False, bw_method=0.35)
            for b in vp["bodies"]:
                b.set_facecolor("#257de0"); b.set_edgecolor("#257de0"); b.set_alpha(0.3); b.set_linewidth(0.6)
        ax.hlines(np.median(v), k - 0.3, k + 0.3, color=INK, lw=1.1)
        ax.plot([k], [v.mean()], marker="D", ms=2.6, color="white", mec=INK, mew=0.6)
    ax.set_xticks(ks)
    ax.set_xlabel("checked components in the mask (of 10)")
    ax.set_ylabel("seeded faults detected (of 11)")
    ax.set_ylim(-0.5, 11.5)
    ax.grid(axis="x", visible=False)
    panel_label(ax, "(a) detection by number of\nchecked components")
    ax = axes[1]
    marg = d["summary"]["marginal_detection_by_dimension"]
    names = {"W": "workflow", "R": "strategy", "D": "decisions", "P": "prompts", "X": "context",
             "K": "memory", "C": "capabilities", "U": "tools", "B": "budget", "G": "governance"}
    dims = sorted(marg, key=lambda s: -marg[s])
    ax.barh(range(len(dims)), [marg[s] for s in dims], color="#257de0", height=0.62)
    ax.set_yticks(range(len(dims)))
    ax.set_yticklabels([f"{names[s]} ({s})" for s in dims], fontsize=6.5)
    ax.invert_yaxis()
    ax.set_xlabel("mean extra faults detected")
    ax.grid(axis="y", visible=False)
    panel_label(ax, "(b) marginal effect\nof each component")
    fig.tight_layout(w_pad=0.8)
    fig.savefig(OUT / "matrix_components.pdf")
    plt.close(fig)
    NUMBERS["matrix_components"] = {"median_by_k": {k: float(np.median(by_k[k])) for k in ks},
                                    "n_by_k": {k: len(by_k[k]) for k in ks}, "marginal": marg}


# --------------------------------------------------------------------------- S7 sequence profile on SWE-CI
S7_RUNS = {"rule-based-v1 (defect, D20)": "sequence_qwen3-coder_30b_b17fd3ff"}
S7_ARMS = ["NOEVO", "FIXED", "0000", "TYPED", "1111"]
S7_COL = {"NOEVO": "#666666", "FIXED": "#6a4ce2", "0000": "#f47230", "TYPED": "#f2a600", "1111": "#00b894"}
S7_MRK = {"NOEVO": "o", "FIXED": "P", "0000": "s", "TYPED": "D", "1111": "^"}


MARSH = "marshmallow-code__marshmallow__3c7816__3db174"


def run_started(d: Path) -> str:
    """Start time of a run directory (earliest manifest), so that later runs supersede earlier ones."""
    ms = sorted(d.glob("manifest_*.json"))
    return ms[0].stem.split("_", 1)[1] if ms else d.name


def s7_episodes(task=None):
    """S7 episode summaries by proposer version (v1: the defect run; v2: every later run).  Within v2, an episode
    (task, arm, seed) that occurs in several runs is taken from the latest run, so copied episodes count once."""
    v1, v2 = [], {}
    for d in sorted((ART / "runs").glob("sequence_*"), key=run_started):
        for f in sorted(d.glob("S7/*/*/summary.json")):
            s = json.loads(f.read_text())
            if task is not None and s["task"] != task:
                continue
            s["_run"] = d.name
            if d.name in S7_RUNS.values():
                v1.append(s)
            else:
                v2[(s["task"], s["arm"], s["seed"])] = s
    return {"v1": v1, "v2": list(v2.values())}


def _s7_panel(ax, eps, lab):
    for k, a in enumerate(S7_ARMS):
        xs = [s for s in eps if s["arm"] == a]
        if not xs:
            continue
        s = xs[0]
        seq = np.array([s["init_pass"]] + s["sequence"], float)
        off = (k - 2) * 7  # vertical offset so identical sequences stay visible
        ax.plot(np.arange(len(seq)), seq + off, color=S7_COL[a], marker=S7_MRK[a], ms=3, lw=1.1, label=a,
                ls="-" if a in ("FIXED", "1111", "TYPED") else (0, (3, 1.5)))
    for e, txt in ((5, "report v2"), (9, "runner v2")):
        ax.axvline(e - 0.5, color=INK2, lw=0.7, ls=":")
        ax.text(e - 0.35, 450, txt, fontsize=6, color=INK2, rotation=90, va="center")
    ax.set_xticks(range(0, 13, 2))
    ax.set_xlabel("epoch")
    panel_label(ax, lab)


def fig_s7():
    eps = s7_episodes(MARSH)
    panels = [("(a) proposer v1, seed 0", [s for s in eps["v1"] if s["seed"] == 0])]
    for sd in sorted({s["seed"] for s in eps["v2"]}):
        panels.append((f"({'bcd'[sd]}) proposer v2, seed {sd}", [s for s in eps["v2"] if s["seed"] == sd]))
    panels = [p for p in panels if p[1]]
    if not panels:
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(WIDTH, 2.0), sharey=True, squeeze=False)
    nums = {}
    for i, (lab, ps) in enumerate(panels):
        _s7_panel(axes[0, i], ps, lab)
        nums[lab] = {s["arm"]: {"run": s["_run"], "seq": [s["init_pass"]] + s["sequence"],
                                "accepted": [(v.get("epoch"), v.get("intent")) for v in s["versions"][1:]]}
                     for s in ps}
    axes[0, 0].set_ylabel("tests passing (target 928)")
    axes[0, 0].set_ylim(-40, 990)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=5, frameon=False)
    fig.tight_layout(w_pad=0.5)
    fig.savefig(OUT / "s7_marshmallow.pdf")
    plt.close(fig)
    NUMBERS["s7_marshmallow"] = {"note": "lines offset by up to 14 tests for visibility", **nums}


SHORT = {"anthropics__claude-agent-sdk-python__91315e__22fa9f": "claude-sdk",
         "eliben__pycparser__7f6b34__6ba954": "pycparser-1", "eliben__pycparser__f29f92__17a0ba": "pycparser-2"}


def fig_s7_tasks():
    """Small multiples: tests passing relative to the initial count, per task and arm, mean over seeds."""
    eps = s7_episodes()["v2"]
    tasks = sorted({s["task"] for s in eps}, key=lambda t: SHORT.get(t, t.split("__")[1]))
    if len(tasks) < 2:
        return
    cols = 4
    rws = int(np.ceil(len(tasks) / cols))
    fig, axes = plt.subplots(rws, cols, figsize=(WIDTH, 1.2 * rws + 0.4), sharex=True, sharey=True, squeeze=False)
    nums = {}
    for i, task in enumerate(tasks):
        ax = axes[i // cols, i % cols]
        nums[task] = {}
        for a in S7_ARMS:
            cur = [[p / max(1, s["init_pass"]) for p in [s["init_pass"]] + s["sequence"]]
                   for s in eps if s["task"] == task and s["arm"] == a]
            if not cur:
                continue
            L = min(map(len, cur))
            m = np.mean([c[:L] for c in cur], axis=0)
            ax.plot(range(L), m, color=S7_COL[a], lw=1.0, label=a,
                    ls="-" if a in ("FIXED", "1111", "TYPED") else (0, (3, 1.5)))
            nums[task][a] = {"final": round(float(m[-1]), 4), "min": round(float(m.min()), 4), "n": len(cur)}
        for e in (5, 9):
            ax.axvline(e - 0.5, color=INK2, lw=0.6, ls=":")
        ax.axhline(1, color=INK2, lw=0.5)
        ax.set_ylim(-0.05, 1.75)
        ax.set_yticks([0, 0.5, 1, 1.5])
        panel_label(ax, f"({chr(97 + i)}) {SHORT.get(task, task.split('__')[1])}")
    for j in range(len(tasks), rws * cols):
        axes[j // cols, j % cols].axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("epoch")
    for r in range(rws):
        axes[r, 0].set_ylabel("passing / initial")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=5, frameon=False)
    fig.tight_layout(h_pad=0.5, w_pad=0.4)
    fig.savefig(OUT / "s7_tasks.pdf")
    plt.close(fig)
    NUMBERS["s7_tasks"] = {"y": "tests passing / initially passing, mean over seeds", **nums}


# --------------------------------------------------------------------------- SWE-CI pilot / confirmatory
def episode_summaries(prefix: str):
    out = []
    for d in sorted((ART / "runs").glob(f"{prefix}_*")):
        for f in d.glob("*/*/*/summary.json"):
            out.append(json.loads(f.read_text()))
    return out


def fig_swe(profile: str):
    eps = episode_summaries(profile)
    if not eps:
        return
    arms = [a for a in ["NOEVO", "FIXED", "0000", "TYPED", "1111", "1000", "0100", "0010", "0001", "FREE"]
            if any(e["arm"] == a for e in eps)]
    conds = sorted({e["condition"] for e in eps})
    pal = {"NOEVO": "#666666", "FIXED": "#6a4ce2", "0000": "#f47230", "TYPED": "#f2a600", "1111": "#00b894",
           "1000": "#257de0", "0100": "#ee7fac", "0010": "#008a17", "0001": "#ec4647", "FREE": "#8b5a2b"}
    # (a, b) EvoScore violins per condition; (c, d) mean normalised progress per epoch per arm
    fig, axes = plt.subplots(2, len(conds), figsize=(WIDTH, 3.9), squeeze=False)
    nums = {}
    letters = iter("abcdefgh")
    for j, c in enumerate(conds):
        ax = axes[0, j]
        data = [[e["metrics"].get("EvoScore(γ=1)", 0.0) for e in eps if e["arm"] == a and e["condition"] == c]
                for a in arms]
        violin(ax, data, range(len(arms)), [pal[a] for a in arms], discrete=False)
        ax.axhline(0, color=INK2, lw=0.6)
        ax.set_xticks(range(len(arms)))
        ax.set_xticklabels(arms, rotation=45, ha="right", fontsize=6)
        ax.grid(axis="x", visible=False)
        panel_label(ax, f"({next(letters)}) EvoScore per episode, {c}")
        nums.setdefault(c, {})["evoscore"] = {a: {"n": len(d), "mean": round(float(np.mean(d)), 4) if d else None,
                                                  "median": float(np.median(d)) if d else None}
                                              for a, d in zip(arms, data)}
    styles = {"NOEVO": "-", "FIXED": "-", "1111": "-", "0100": (0, (3, 1.5)), "FREE": (0, (1, 1))}
    for j, c in enumerate(conds):
        ax = axes[1, j]
        for a in arms:
            curves = [[p / e["target_pass"] for p in [e["init_pass"]] + e["sequence"]]
                      for e in eps if e["arm"] == a and e["condition"] == c and e["target_pass"] > 0]
            if not curves:
                continue
            L = min(map(len, curves))
            m = np.array([cv[:L] for cv in curves]).mean(axis=0)
            nums[c].setdefault("passing_over_reference", {})[a] = m.round(4).tolist()
            if a in ("0000", "TYPED", "1000", "0010", "0001"):
                continue  # identical or near-identical to 1111 (see caption); values kept in figures.json
            ax.plot(np.arange(L), m, color=pal[a], lw=1.2, label=a if a != "1111" else "1111 (= other masks)",
                    ls=styles.get(a, "-"), marker="o", ms=2.5)
        ax.set_xlabel("epoch")
        ax.set_ylim(0, 1.0)
        panel_label(ax, f"({next(letters)}) passing / reference, {c}")
    axes[1, 0].set_ylabel("mean over episodes")
    h, l = axes[1, 0].get_legend_handles_labels()
    axes[1, 1].legend(h, l, loc="lower left", fontsize=6, frameon=False)
    fig.tight_layout(h_pad=0.8, w_pad=0.6)
    fig.savefig(OUT / f"swe_{profile}.pdf")
    plt.close(fig)
    NUMBERS[f"swe_{profile}"] = {"episodes": len(eps), **nums}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig_seq_steps()
    fig_seq_violins()
    fig_seq_intents()
    fig_probes()
    fig_matrix()
    fig_s7()
    fig_s7_tasks()
    for p in ("pilot", "confirmatory"):
        fig_swe(p)
    (GEN / "figures.json").write_text(json.dumps(NUMBERS, indent=1, default=str))
    print("figures:", sorted(p.name for p in OUT.glob("*.pdf")))


if __name__ == "__main__":
    main()
