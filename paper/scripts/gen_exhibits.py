"""Generate paper/generated/values.tex, tables and TikZ figures from repository evidence.

Single source of truth: run records under artifacts/ and work/swe-ci/*/parity.json,
plus deterministic analyses of the implemented models (verifier, matrix).  Values
are stored unrounded in generated/values.json and rounded only for display.
Missing evidence produces an \\awaiting{...} marker (fails the release build).
"""
from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
GEN = REPO / "paper" / "generated"
TAB = GEN / "tables"
FIG = REPO / "paper" / "figures" / "src"

values: dict[str, object] = {}


def mac(name: str, v, fmt: str | None = None):
    values[name] = v
    return v


def esc(s: str) -> str:
    return str(s).replace("_", r"\_").replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")


def tex_num(v, fmt=None):
    if v is None:
        return r"\awaiting{value}"
    if isinstance(v, float):
        return format(v, fmt or ".3f")
    return str(v)


# ---------------------------------------------------------------------------
def parity():
    rows = []
    for p in sorted((REPO / "work" / "swe-ci").glob("*/parity.json")):
        rows.append(json.loads(p.read_text()))
    mac("ParityTasks", len(rows))
    mac("ParityExact", sum(r["parity"] for r in rows))
    lines = [r"\begin{tabular}{lrrrrrl}", r"\toprule",
             r"Task & Base pass & Ref.\ pass & Tests & Metadata gap & Observed gap & Parity \\", r"\midrule"]
    for r in rows:
        name = r["task_id"].split("__")[1] + " " + r["task_id"].split("__")[2]
        lines.append(f"{esc(name)} & {r['current_passed']} & {r['target_passed']} & {r['target_total']} & "
                     f"{r['expected_gap']} & {r['observed_gap']} & {'exact' if r['parity'] else 'differs'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "parity.tex").write_text("\n".join(lines) + "\n")
    return rows


def matrix():
    from mdahe.matrix import verify_components, verify_views
    v, c = verify_views(), verify_components()
    s = v["summary"]
    mac("MatrixFaults", s["faults"])
    mac("MatrixViewFailures", s["failed"])
    mac("MatrixDetectAllOnes", s["detected_by_mask"]["1111"])
    mac("MatrixDetectAllZeros", s["detected_by_mask"]["0000"])
    mac("MatrixTenMasks", c["summary"]["masks"])
    mac("MatrixTenFailures", c["summary"]["failed"])
    mac("MatrixTenDetectAll", c["summary"]["masks_detecting_all"])
    mac("MatrixTenDetectNone", c["summary"]["masks_detecting_none"])
    mac("MatrixTenSeconds", c["summary"]["seconds"])
    rows = sorted(v["rows"], key=lambda r: r["mask"])
    faults = list(v["faults"])
    head = " & ".join(f"\\rotatebox{{90}}{{{esc(f.split('_', 1)[1].replace('_', ' '))}}}" for f in faults)
    lines = [r"\begin{tabular}{l" + "c" * len(faults) + "r}", r"\toprule", f"Mask (BICO) & {head} & Detected \\\\", r"\midrule"]
    for r in rows:
        cells = " & ".join(r"$\bullet$" if r["detected"][f] else r"$\cdot$" for f in faults)
        lines.append(f"\\texttt{{{r['mask']}}} & {cells} & {r['faults_detected']}/{len(faults)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "matrix_views.tex").write_text("\n".join(lines) + "\n")
    marg = c["summary"]["marginal_detection_by_dimension"]
    lines = [r"\begin{tabular}{l" + "r" * 10 + "}", r"\toprule",
             "Dimension & " + " & ".join(marg) + r" \\", r"\midrule",
             r"$\Delta$ faults detected & " + " & ".join(f"{x:+.2f}" for x in marg.values()) + r" \\",
             r"\bottomrule", r"\end{tabular}"]
    (TAB / "matrix_marginal.tex").write_text("\n".join(lines) + "\n")
    return v, c


def verifier_costs():
    from mdahe.matrix import CONTRACT_OF, chain
    from mdahe.runtime.contracts import CONTRACTS
    from mdahe.verify.verifier import Verifier
    models = chain()
    rows = []
    for name, m in models.items():
        times = []
        for _ in range(20):
            rep = Verifier(CONTRACTS[CONTRACT_OF[name]]).verify(m)
            times.append(rep.seconds)
        mc = next(r for r in rep.results if r.check == "behaviour.model_check")
        rows.append({"model": name, "objects": len(m.objects), "verdict": rep.verdict,
                     "median_ms": statistics.median(times) * 1000, "states": mc.states_explored})
    mac("VerifyMedianMsMax", max(r["median_ms"] for r in rows))
    mac("VerifyObjectsHZero", rows[0]["objects"])
    lines = [r"\begin{tabular}{lrrrl}", r"\toprule",
             r"Harness & Objects & States explored & Median time (ms) & Verdict \\", r"\midrule"]
    for r in rows:
        lines.append(f"{esc(r['model'])} & {r['objects']} & {r['states']} & {r['median_ms']:.2f} & {r['verdict']} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "verifier_costs.tex").write_text("\n".join(lines) + "\n")
    # contract-shift verdicts of the running example
    shift = []
    for name in ("H2", "H3"):
        for con in ("S0", "S1", "S5"):
            rep = Verifier(CONTRACTS[con]).verify(models[name])
            shift.append((name, con, rep.verdict, "; ".join(sorted({d.check for d in rep.errors()}))))
    lines = [r"\begin{tabular}{lll l}", r"\toprule", r"Harness & Contract & Verdict & Failing checks \\", r"\midrule"]
    for n, c_, v_, e in shift:
        lines.append(f"{n} & {c_} & {v_} & {esc(e) or '--'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "shift_verdicts.tex").write_text("\n".join(lines) + "\n")
    return rows


def rules():
    from mdahe.paths import RULES_DIR
    from mdahe.rewrite.engine import RuleLibrary
    lib = RuleLibrary(RULES_DIR)
    mac("NumPrimitiveRules", len(lib.rules))
    mac("NumCompositeRules", len(lib.composites))
    dims = {}
    for r in lib.rules.values():
        for d in r.dimensions:
            dims[d] = dims.get(d, 0) + 1
    mac("RuleDims", dims)


def metamodel_stats():
    from mdahe.metamodel.spec import CLASSES
    from mdahe.ocl import parse_invariants
    mac("NumClasses", len(CLASSES))
    inv = parse_invariants((REPO / "metamodel" / "constraints" / "harness.ocl").read_text())
    mac("NumInvariants", len(inv))


def tests():
    out = subprocess.run([sys.executable, "-m", "pytest", "-q", "--co"], cwd=REPO, capture_output=True, text=True)
    n = sum(int(l.rsplit(":", 1)[1]) for l in out.stdout.splitlines() if l.startswith("tests/") and l.rsplit(":", 1)[1].strip().isdigit())
    mac("NumTests", n)


def fixture():
    runs = sorted((REPO / "artifacts" / "runs").glob("*_demo_regression-memory/demo.json"))
    if not runs:
        return None
    d = json.loads(runs[-1].read_text())
    lines = [r"\begin{tabular}{llllrrl}", r"\toprule",
             r"Cond. & Arm & Passed per epoch & EvoScore & Stale reads & Incompat.\ writes & Accepted changes \\", r"\midrule"]
    for r in d["summary"]:
        acc = ", ".join(r["accepted"]) or "--"
        lines.append(f"{r['condition']} & {r['arm']} & {','.join(map(str, r['sequence']))} & {r['evoscore']:.3f} & "
                     f"{r['stale_reads']} & {r['incompatible_writes']} & {esc(acc)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "fixture.tex").write_text("\n".join(lines) + "\n")
    mac("FixtureRun", runs[-1].parent.name)
    return d


def live():
    rows = []
    import re
    cohorts = sorted((d for d in (REPO / "artifacts" / "runs").glob("smoke_*") if re.search(r"_[0-9a-f]{8}$", d.name)),
                     key=lambda d: d.stat().st_mtime)
    if cohorts:
        mac("LiveCohort", cohorts[-1].name)
        mac("LiveModel", re.sub(r"^smoke_|_[0-9a-f]{8}$", "", cohorts[-1].name).replace("_", " "))
    for s in sorted(cohorts[-1].glob("S0/*/*/summary.json")) if cohorts else []:
        d = json.loads(s.read_text())
        ev = d["costs"]["evolution"]
        rows.append({"task": d["task"], "arm": d["arm"], "seq": d["sequence"], "init": d["init_pass"],
                     "target": d["target_pass"], "evo": d["metrics"].get("EvoScore(γ=1)"),
                     "tokens": d["costs"]["programmer"]["tokens"] + ev.get("tokens", 0),
                     "calls": d["costs"]["programmer"]["llm_calls"] + ev.get("llm_calls", 0),
                     "accepted": [v.get("intent") for v in d["versions"][1:]], "cand": ev["candidates"],
                     "rejS": ev["rejected_static"], "rejC": ev["rejected_conventional"], "rejE": ev["rejected_empirical"],
                     "seconds": d["seconds"], "lost": d["per_test"].get("lost_events")})
    mac("LiveTrajectories", len(rows))
    ratios = []
    for t in {r["task"] for r in rows}:
        f = [r for r in rows if r["task"] == t and r["arm"] == "FIXED"]
        n = [r for r in rows if r["task"] == t and r["arm"] == "NOEVO"]
        if f and n and n[0]["tokens"]:
            ratios.append(f[0]["tokens"] / n[0]["tokens"])
    if ratios:
        mac("LiveFixedTokenRatioMin", round(min(ratios), 1)); mac("LiveFixedTokenRatioMax", round(max(ratios), 1))
    mac("LiveTasks", len({r["task"] for r in rows}))
    if not rows:
        (TAB / "live_smoke.tex").write_text("\\awaiting{live smoke trajectories}\n")
        return rows
    lines = [r"\begin{tabular}{llllrrrl}", r"\toprule",
             r"Task & Arm & Passed per epoch (init$\to$target) & EvoScore & LLM calls & Tokens (k) & Cand./rej.\ (S,C,E) & Accepted \\",
             r"\midrule"]
    for r in rows:
        tname = r["task"].split("__")[1]
        lines.append(f"{esc(tname)} & {r['arm']} & {','.join(map(str, r['seq']))} ({r['init']}$\\to${r['target']}) & "
                     f"{r['evo']:.3f} & {r['calls']} & {r['tokens']/1000:.1f} & {r['cand']}/({r['rejS']},{r['rejC']},{r['rejE']}) & "
                     f"{esc(', '.join(a for a in r['accepted'] if a) or '--')} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "live_smoke.tex").write_text("\n".join(lines) + "\n")
    (GEN / "live_smoke.json").write_text(json.dumps(rows, indent=2))
    return rows


def class_diagram():
    """Compact TikZ class diagram generated from the implemented metamodel."""
    from mdahe.metamodel.spec import CLASSES, DIMENSION_VIEW
    cols = {"Behaviour": 0, "Information": 1, "Capability": 2, "Operations": 3}
    byview: dict[str, list] = {v: [] for v in cols}
    for c in CLASSES.values():
        if c.dimension:
            byview[DIMENSION_VIEW[c.dimension]].append(c)
    out = [r"\begin{tikzpicture}[font=\scriptsize, cls/.style={draw, rounded corners=1pt, inner sep=2pt, minimum width=24mm, align=center},",
           r" ref/.style={-{Latex[length=1.5mm]}, gray}]"]
    pos = {}
    for v, x in cols.items():
        out.append(f"\\node[font=\\small\\bfseries] at ({x*3.6},0.6) {{{v}}};")
        for i, c in enumerate(byview[v]):
            y = -i * 0.62
            out.append(f"\\node[cls, fill=view{x}] (n{c.name}) at ({x*3.6},{y}) {{{c.name} \\textit{{({c.dimension})}}}};")
            pos[c.name] = (x, i)
    seen = set()
    for c in CLASSES.values():
        if not c.dimension:
            continue
        for rn, r in c.refs.items():
            t = r.target
            if t in pos and DIMENSION_VIEW[CLASSES[t].dimension] != DIMENSION_VIEW[c.dimension] and (c.name, t) not in seen:
                seen.add((c.name, t))
                xs, xt = pos[c.name][0], pos[t][0]
                a, b = ("east", "west") if xs < xt else ("west", "east")
                out.append(f"\\draw[ref] (n{c.name}.{a}) to[out={0 if a == 'east' else 180}, in={180 if b == 'west' else 0}] (n{t}.{b});")
    out.append(r"\end{tikzpicture}")
    (FIG / "metamodel.tex").write_text("\n".join(out) + "\n")
    mac("CrossViewRefs", len(seen))


CATEGORY = {"W": "Structural", "R": "Reasoning", "D": "Policy", "P": "Instruction", "X": "Context",
            "K": "Memory", "C": "Functional", "U": "Tool", "B": "Resource", "G": "Governance"}


def evolution_exhibits():
    """Taxonomy of the primitive rule library and object-level deltas of the running-example chain."""
    from mdahe.matrix import chain
    from mdahe.metamodel.spec import CLASSES, DIMENSION_VIEW
    from mdahe.paths import RULES_DIR
    from mdahe.rewrite.engine import RuleLibrary
    lib = RuleLibrary(RULES_DIR)
    bydim: dict[str, list[str]] = {}
    for r in lib.rules.values():
        for d in r.dimensions:
            bydim.setdefault(d, []).append(r.id)
    lines = [r"\begin{tabular}{lllrp{9cm}}", r"\toprule",
             r"Category & Dim. & View & Rules & Primitive rules in the library \\", r"\midrule"]
    for d in "WRDPXKCUBG":
        ids = sorted(bydim.get(d, []))
        lines.append(f"{CATEGORY[d]} & ${d}$ & {DIMENSION_VIEW[d]} & {len(ids)} & "
                     + ", ".join(f"\\texttt{{{esc(i)}}}" for i in ids) + r" \\")
    comp = sorted(lib.composites)
    lines += [r"\midrule", f"Composite & -- & several & {len(comp)} & "
              + ", ".join(f"\\texttt{{{esc(c)}}}" for c in comp) + r" \\", r"\bottomrule", r"\end{tabular}"]
    (TAB / "rule_taxonomy.tex").write_text("\n".join(lines) + "\n")

    c = chain()

    def sig(m):
        return {k: (o.cls, repr(sorted(o.attrs.items())), repr(sorted((r, tuple(v)) for r, v in o.refs.items())))
                for k, o in m.objects.items()}

    steps = [("H0", "H1", "RegressionEvidence"), ("H1", "H2", "RegressionAwareValidation"),
             ("H2", "H3", "ReportSchemaMigration")]
    for h in ("H0", "H1", "H2", "H3"):
        mac("Objects" + {"H0": "HZero", "H1": "HOne", "H2": "HTwo", "H3": "HThree"}[h], len(c[h].objects))
    lines = [r"\begin{tabular}{llrlrrrr}", r"\toprule",
             r"Step & Composite & Prim. & Dimensions $\Delta$ & Objects & $+$ & $-$ & $\sim$ \\", r"\midrule"]
    for a, b, cid in steps:
        A, B = sig(c[a]), sig(c[b])
        add = [k for k in B if k not in A]
        rem = [k for k in A if k not in B]
        mod = [k for k in A if k in B and A[k] != B[k]]
        dims = sorted({CLASSES[(B.get(k) or A.get(k))[0]].dimension for k in add + rem + mod} - {None},
                      key="WRDPXKCUBG".index)
        n = len(lib.composites[cid]["steps"])
        lines.append(f"{a}$\\to${b} & \\texttt{{{cid}}} & {n} & $\\{{{','.join(dims)}\\}}$ & "
                     f"{len(A)}$\\to${len(B)} & {len(add)} & {len(rem)} & {len(mod)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "chain_deltas.tex").write_text("\n".join(lines) + "\n")


# E2-seq runs, pinned (R1 absolute acceptance; R2 delta acceptance D15; R3 + interface names D16, primary)
SEQ_RUNS = {"R1": "20261220T105843_seqedit_qwen3-coder_30b", "R2": "20261220T121623_seqedit_qwen3-coder_30b",
            "R3": "20261220T125559_seqedit_qwen3-coder_30b"}


def seqedit():
    from mdahe.analysis.seqedit_report import summarise_run
    runs = REPO / "artifacts" / "runs"
    present = {k: v for k, v in SEQ_RUNS.items() if (runs / v / "rows.jsonl").exists()}
    if "R3" not in present:
        (TAB / "seqedit.tex").write_text("\\awaiting{E2-seq runs}\n")
        return
    probe = {}
    for k, v in present.items():
        f = REPO / "artifacts" / "analysis" / f"seqedit_runtime_{v}.json"
        if f.exists():
            probe[k] = json.loads(f.read_text())
    lines = [r"\begin{tabular}{llrrrrrr}", r"\toprule",
             r"Run & Arm & Deployed & Intent correct & Correct and valid & Faulty deployed & Runtime-defective finals & Tokens (k) \\",
             r"\midrule"]
    unchecked = {"dep": 0, "faulty": 0}; checked = {"dep": 0, "faulty": 0}
    data = {}
    for k, v in present.items():
        summ = summarise_run(runs / v)
        data[k] = summ
        for arm, a in summ.items():
            rt = "--"
            if k in probe:
                finals = [x for n, x in probe[k].items() if n.startswith(arm + "_s")]
                bad = sum(1 for x in finals if x.get("crash") or x.get("deadlocks") or x.get("stale_reads"))
                rt = f"{bad}/{len(finals)}"
            lines.append(f"{k} & {arm} & {a['deployed']}/{a['steps']} & {a['deployed_correct']} & {a['deployed_correct_valid']} & "
                         f"{a['faulty_deployed']} & {rt} & {a['tokens']/1000:.0f} \\\\")
            if k in ("R2", "R3"):
                tgt = checked if arm in ("DSL-C", "RULES") else unchecked
                tgt["dep"] += a["deployed"]; tgt["faulty"] += a["faulty_deployed"]
            if k == "R3":
                tag = {"PY": "Py", "DSL-U": "DSLU", "DSL-C": "DSLC", "RULES": "Rules"}[arm]
                mac("SeqRthree" + tag, a["deployed_correct_valid"])
                mac("SeqRthree" + tag + "Tokens", round(a["tokens"] / 1000))
                mac("SeqRthree" + tag + "Calls", a["calls"])
                mac("SeqRthree" + tag + "Deployed", a["deployed"])
        if k != list(present)[-1]:
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "seqedit.tex").write_text("\n".join(lines) + "\n")
    (GEN / "seqedit.json").write_text(json.dumps({"runs": present, "summary": data}, indent=1))
    mac("SeqUncheckedDeployed", unchecked["dep"]); mac("SeqUncheckedFaulty", unchecked["faulty"])
    mac("SeqCheckedDeployed", checked["dep"]); mac("SeqCheckedFaulty", checked["faulty"])


V4_RUNS = {"27B": "20261221T014343_seqedit_qwen3.8_27b", "30B": "20261220T222308_seqedit_qwen3-coder_30b",
           "30BL": "20261221T053347_seqedit_qwen3-coder_30b", "27BL": "20261221T062841_seqedit_qwen3.8_27b",
           "DEV": "20261222T104914_seqedit_devstral_24b"}
V4_LABEL = {"27B": "qwen3.8 27B", "30B": "qwen3-coder 30B (strict)", "30BL": "qwen3-coder 30B (lenient)",
            "DEV": "devstral 24B (lenient)"}
V4_ARM = {"PY": "Py", "DSL-U": "DSLU", "DSL-C": "DSLC", "TYPED": "Typed", "RULES": "Rules"}


def seqedit_v4():
    from mdahe.analysis.seqedit_fault_probe import FAULTS
    from mdahe.analysis.seqedit_v4 import analyse
    runs = REPO / "artifacts" / "runs"
    if not all((runs / v / "rows.jsonl").exists() for v in V4_RUNS.values()):
        (TAB / "seqedit_v4.tex").write_text("\\awaiting{E2-seq v4 runs}\n")
        return
    res = {k: analyse(runs / v) for k, v in V4_RUNS.items()}
    lines = [r"\begin{tabular}{llrrrrrrr}", r"\toprule",
             r"Editor & Arm & Deployed & Correct and valid (95\% CI) & Faulty: new/inherited & Final valid & "
             r"Final valid intents (95\% CI) & Deadlocks under faults & Tokens (k) \\", r"\midrule"]
    for k in ("27B", "30B", "30BL", "DEV"):
        r = res[k]
        fp = REPO / "artifacts" / "analysis" / f"seqedit_faults_{V4_RUNS[k]}.json"
        faults = json.loads(fp.read_text()) if fp.exists() else {}
        for arm, a in r["arms"].items():
            e, lo, hi = a["cv_rate_ci"]
            fe, flo, fhi = a["final_valid_met_ci"]
            fin = [v for n, v in faults.items() if isinstance(v, dict) and n.split("_s")[0].split("_")[-1] == arm
                   and not n.startswith("oracle")]
            dl = (f"{sum(1 for v in fin if any(v[f].get('crash') or v[f].get('deadlocks') for f in FAULTS))}/{len(fin)}"
                  if fin else "--")
            lines.append(f"{V4_LABEL[k]} & {arm} & {a['deployed']}/{a['steps']} & {a['correct_valid']} "
                         f"({100*e:.0f}\\% [{100*lo:.0f}, {100*hi:.0f}]) & {a['faulty_introduced']}/{a['faulty_inherited']} & "
                         f"{a['final_valid']}/{r['trajectories']} & {fe:.2f} [{flo:.2f}, {fhi:.2f}] & {dl} & "
                         f"{a['tokens']/1000:.0f} \\\\")
            if k in ("27B", "30BL", "DEV"):
                tag = {"27B": "A", "30BL": "B", "DEV": "D"}[k] + V4_ARM[arm]
                mac(f"SeqV{tag}CV", a["correct_valid"]); mac(f"SeqV{tag}Faulty", a["faulty"])
                mac(f"SeqV{tag}FinalValid", a["final_valid"]); mac(f"SeqV{tag}Tokens", round(a["tokens"] / 1000))
                mac(f"SeqV{tag}FVI", f"{fe:.1f}")
        if k != "DEV":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "seqedit_v4.tex").write_text("\n".join(lines) + "\n")
    for k, tag in (("27B", "A"), ("30BL", "B"), ("30B", "S"), ("DEV", "D")):
        for c, ct in (("DSL-C - PY", "DSLCPy"), ("DSL-C - DSL-U", "DSLCDSLU"), ("TYPED - PY", "TypedPy"),
                      ("RULES - PY", "RulesPy"), ("DSL-C - RULES", "DSLCRules"), ("DSL-C - TYPED", "DSLCTyped")):
            for meas, mt in (("cv_rate", "CV"), ("faulty_rate", "F")):
                e, lo, hi = res[k]["contrasts"][c][meas]
                mac(f"SeqV{tag}{ct}{mt}", f"{100*e:+.0f} [{100*lo:+.0f}, {100*hi:+.0f}]")
    same = all(res["27B"]["arms"][a]["correct_valid"] == res["27BL"]["arms"][a]["correct_valid"] and
               res["27B"]["arms"][a]["faulty"] == res["27BL"]["arms"][a]["faulty"] for a in res["27B"]["arms"])
    mac("SeqVLenientSame", "identical" if same else "different")
    (GEN / "seqedit_v4.json").write_text(json.dumps({"runs": V4_RUNS, "analysis": res}, indent=1, default=str))


RAV_RUN = "20261222T213600_seqedit_qwen3.8_27b"  # explicit RegressionAwareValidation request (D23b)


def seqedit_rav():
    """Explicit-RAV run against the lenient qwen3.8 27B run whose cache it reused (separate run, D23)."""
    from mdahe.analysis.seqedit_v4 import analyse
    runs = REPO / "artifacts" / "runs"
    if not (runs / RAV_RUN / "rows.jsonl").exists():
        return
    base, rav = analyse(runs / V4_RUNS["27BL"]), analyse(runs / RAV_RUN)
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Arm & \multicolumn{2}{c}{Correct and valid} & \multicolumn{2}{c}{RAV correct and valid} & "
             r"\multicolumn{2}{c}{Final valid intents} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
             r" & original & explicit & original & explicit & original & explicit \\", r"\midrule"]
    for arm in base["arms"]:
        b_, r_ = base["arms"][arm], rav["arms"][arm]
        bi, ri = base["by_intent"]["RegressionAwareValidation"][arm], rav["by_intent"]["RegressionAwareValidation"][arm]
        lines.append(f"{arm} & {b_['correct_valid']} & {r_['correct_valid']} & {bi[0]}/{bi[1]} & {ri[0]}/{ri[1]} & "
                     f"{b_['final_valid_met_ci'][0]:.2f} & {r_['final_valid_met_ci'][0]:.2f} \\\\")
        t = V4_ARM[arm]
        mac(f"SeqRav{t}CV", r_["correct_valid"]); mac(f"SeqRav{t}RAV", ri[0])
        mac(f"SeqRav{t}FinalValid", r_["final_valid"]); mac(f"SeqRav{t}FVI", f"{r_['final_valid_met_ci'][0]:.1f}")
        mac(f"SeqRav{t}Faulty", r_["faulty"])
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "seqedit_rav.tex").write_text("\n".join(lines) + "\n")
    for c, ct in (("DSL-C - PY", "DSLCPy"), ("DSL-C - DSL-U", "DSLCDSLU"), ("DSL-C - TYPED", "DSLCTyped"),
                  ("TYPED - PY", "TypedPy"), ("RULES - PY", "RulesPy")):
        for meas, mt in (("cv_rate", "CV"), ("faulty_rate", "F")):
            e, lo, hi = rav["contrasts"][c][meas]
            mac(f"SeqRav{ct}{mt}", f"{100*e:+.0f} [{100*lo:+.0f}, {100*hi:+.0f}]")
    (GEN / "seqedit_rav.json").write_text(json.dumps({"run": RAV_RUN, "baseline": V4_RUNS["27BL"], "analysis": rav},
                                                     indent=1, default=str))


def s7():
    """S7 staged-shift macros from artifacts/analysis/s7_summary.json (python -m mdahe.analysis.s7_report)."""
    f = REPO / "artifacts" / "analysis" / "s7_summary.json"
    if not f.exists():
        return
    s = json.loads(f.read_text())
    mac("SSevenEpisodes", s["episodes"]); mac("SSevenTasks", len(s["tasks"]))
    p = s["paired_evoscore"]["1111-0000"]
    mac("SSevenDiff", f"{p['mean_diff']:+.3f}, 95% interval {p['ci95'][0]:+.3f} to {p['ci95'][1]:+.3f}")
    q = s["paired_evoscore"]["FIXED-1111"]
    mac("SSevenFixedDiff", f"{q['mean_diff']:+.3f}, 95% interval {q['ci95'][0]:+.3f} to {q['ci95'][1]:+.3f}")


def pilot():
    """SWE-CI pilot (S0, S5) macros and tables from artifacts/analysis/pilot_summary.json
    (python -m mdahe.analysis.pilot_report)."""
    f = REPO / "artifacts" / "analysis" / "pilot_summary.json"
    if not f.exists():
        return
    s = json.loads(f.read_text())
    mac("PilotEpisodes", s["episodes"]); mac("PilotTasks", len(s["tasks"])); mac("PilotSeeds", len(s["seeds"]))
    tag = {"NOEVO": "Noevo", "FIXED": "Fixed", "0000": "Conv", "TYPED": "Typed", "1111": "Full", "1000": "B",
           "0100": "I", "0010": "C", "0001": "O", "FREE": "Free"}
    conds = list(s["conditions"])
    CT = {"S0": "SZero", "S5": "SFive"}
    lines = [r"\begin{tabular}{l" + "rrrrr" * len(conds) + "}", r"\toprule",
             "Arm & " + " & ".join(rf"\multicolumn{{5}}{{c}}{{{c}}}" for c in conds) + r" \\",
             "".join(rf"\cmidrule(lr){{{2+5*i}-{6+5*i}}}" for i in range(len(conds))),
             " & " + " & ".join(["EvoScore & Collapsed & Edits & Static rej. & Tokens (k)"] * len(conds)) + r" \\",
             r"\midrule"]
    for a in s["conditions"][conds[0]]["arms"]:
        cells = []
        for c in conds:
            x = s["conditions"][c]["arms"][a]
            tok = x["mean_programmer_tokens_k"] + x["mean_evolution_tokens_k"]
            cells += [f"{x['mean_evoscore']:+.3f}", str(x["collapsed_to_zero"]), str(x["episodes_with_accepted_edit"]),
                      str(x["rejected_static"]), f"{tok:.0f}"]
            t = tag[a] + CT[c]
            mac(f"Pilot{t}Evo", f"{x['mean_evoscore']:+.3f}"); mac(f"Pilot{t}Collapsed", x["collapsed_to_zero"])
            mac(f"Pilot{t}Edits", x["episodes_with_accepted_edit"]); mac(f"Pilot{t}Static", x["rejected_static"])
            mac(f"Pilot{t}Empirical", x["rejected_empirical"]); mac(f"Pilot{t}Stale", x["mean_stale_reads"])
            mac(f"Pilot{t}ProgTok", f"{x['mean_programmer_tokens_k']:.0f}"); mac(f"Pilot{t}EvoTok", f"{x['mean_evolution_tokens_k']:.0f}")
            mac(f"Pilot{t}Replay", f"{x['mean_replay_seconds']:.0f}"); mac(f"Pilot{t}Check", f"{1000*x['mean_check_seconds']:.0f}")
        lines.append(f"{a} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "pilot_arms.tex").write_text("\n".join(lines) + "\n")
    keys = ["FIXED-NOEVO", "1111-NOEVO", "1111-0000", "TYPED-0000", "0100-0000", "FREE-0000", "FIXED-1111"]
    lines = [r"\begin{tabular}{l" + "rl" * len(conds) + "r}", r"\toprule",
             "Contrast & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{c}}}" for c in conds) + r" & S5$-$S0 \\",
             "".join(rf"\cmidrule(lr){{{2+2*i}-{3+2*i}}}" for i in range(len(conds))),
             " & " + " & ".join(["Mean [95\\% CI] & W/L/T"] * len(conds)) + r" & Mean [95\% CI] \\", r"\midrule"]
    for k in keys:
        cells = []
        a, b = k.split("-")
        kt = tag[a] + tag[b]
        for c in conds:
            p = s["conditions"][c]["paired_evoscore"][k]
            ci = f"{p['mean_diff']:+.3f} [{p['ci95_tasks'][0]:+.3f}, {p['ci95_tasks'][1]:+.3f}]"
            ci = ci.replace("-0.000", "0.000").replace("+0.000", "0.000")
            cells += [ci, f"{p['wins']}/{p['losses']}/{p['ties']}"]
            mac(f"Pilot{kt}{CT[c]}", ci); mac(f"Pilot{kt}{CT[c]}WLT", f"{p['wins']}/{p['losses']}/{p['ties']}")
        q = s["interaction_S5_minus_S0"][k]
        iq = f"{q['mean_diff']:+.3f} [{q['ci95_pairs'][0]:+.3f}, {q['ci95_pairs'][1]:+.3f}]"
        iq = iq.replace("-0.000", "0.000").replace("+0.000", "0.000")
        mac(f"Pilot{kt}Inter", iq)
        lines.append(f"{k.replace('-', ' $-$ ')} & " + " & ".join(cells) + f" & {iq} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "pilot_contrasts.tex").write_text("\n".join(lines).replace("-0.000", "0.000").replace("+0.000", "0.000") + "\n")
    for k, z in s["sizing"].items():
        a, b = k.split("-")
        kt = tag[a] + tag[b]
        mac(f"PilotSize{kt}SD", f"{z['sd']:.3f}"); mac(f"PilotSize{kt}Five", z["units_for_0.05"])
        mac(f"PilotSize{kt}Ten", z["units_for_0.10"])
    m = s["s5_migrations"]
    mac("PilotIReport", m["0100"]["report_migration"]); mac("PilotToolAny", sum(v["tool_replacement"] for v in m.values()))


def main():
    GEN.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    parity(); matrix(); verifier_costs(); rules(); metamodel_stats(); tests(); fixture(); live(); seqedit(); seqedit_v4(); seqedit_rav(); s7(); pilot(); class_diagram()
    evolution_exhibits()
    mac("GeneratedAt", time.strftime("%Y-%m-%d"))
    (GEN / "values.json").write_text(json.dumps(values, indent=2, default=str))
    lines = ["% generated by paper/scripts/gen_exhibits.py; do not edit"]
    for k, v in values.items():
        if isinstance(v, (dict, list)):
            continue
        fmt = ".2f" if isinstance(v, float) else None
        lines.append(f"\\newcommand{{\\{k}}}{{{esc(tex_num(v, fmt))}}}")
    (GEN / "values.tex").write_text("\n".join(lines) + "\n")
    print(json.dumps({k: v for k, v in values.items() if not isinstance(v, (dict, list))}, indent=1))


if __name__ == "__main__":
    main()
