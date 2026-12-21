"""SWE-CI metrics, re-implemented from upstream ``benchmark/summarize.py::metrics_func``
(revision b2a0620f0168a5a89681be7919a98d9a49ab22af) plus per-test regressions
and a causal running quality measure for time-to-quality.

Parity with the upstream function is tested on hand-derived cases and on
randomized arrays (tests/differential/test_metrics_parity.py).
"""
from __future__ import annotations


def metrics_func(init_pass: int, target_pass: int, evo_seq: list[int], seq_len: int | None) -> dict:
    """Verbatim semantics of upstream metrics_func (see module docstring)."""
    evo_seq = [min(max(0, p), target_pass) for p in evo_seq]
    actual_len = len(evo_seq)
    target_len = seq_len if seq_len is not None else actual_len
    if actual_len < target_len:
        fill_value = evo_seq[-1] if actual_len > 0 else init_pass
        evo_seq = evo_seq + [fill_value] * (target_len - actual_len)
    else:
        evo_seq = evo_seq[:target_len]
    total_gap = target_pass - init_pass
    seq_with_init = [init_pass] + evo_seq
    rela = []
    for p in evo_seq:
        if p > init_pass:
            rela.append((p - init_pass) / total_gap if total_gap > 0 else 1.0)
        elif p < init_pass:
            rela.append((p - init_pass) / init_pass if init_pass > 0 else -1.0)
        else:
            rela.append(0)
    evo_score = sum(rela) / target_len   # ZeroDivisionError for target_len == 0, as upstream
    resolved = float(max(seq_with_init) == target_pass)
    zero_reg = float(all(seq_with_init[i + 1] >= seq_with_init[i] for i in range(len(seq_with_init) - 1)))
    return {"EvoScore(γ=1)": evo_score, "Resolved": resolved, "Zero_reg.": zero_reg,
            "ZRR": float(resolved and zero_reg)}


def normalized_change(p: int, init_pass: int, target_pass: int) -> float:
    p = min(max(0, p), target_pass)
    gap = target_pass - init_pass
    if p > init_pass:
        return (p - init_pass) / gap if gap > 0 else 1.0
    if p < init_pass:
        return (p - init_pass) / init_pass if init_pass > 0 else -1.0
    return 0.0


def running_quality(init_pass: int, target_pass: int, evo_seq: list[int]) -> list[float]:
    """Causal q_i: same normalization at epoch i, no end-of-episode padding."""
    return [normalized_change(p, init_pass, target_pass) for p in evo_seq]


def time_to_quality(q: list[float], threshold: float = 0.5, consecutive: int = 2,
                    resolved_epoch: int | None = None) -> int | None:
    """First epoch (1-based) at which q >= threshold for `consecutive` epochs, or full resolution."""
    run = 0
    for i, v in enumerate(q, start=1):
        run = run + 1 if v >= threshold else 0
        if run >= consecutive:
            return i
        if resolved_epoch is not None and i >= resolved_epoch:
            return i
    return None


def per_test_regressions(outcomes_seq: list[dict]) -> dict:
    """Count tests that passed at some epoch and later did not (per-test, not totals)."""
    ever, lost_events, lost_tests = set(), 0, set()
    prev = None
    for cur in outcomes_seq:
        passed = {k for k, v in cur.items() if v == "passed"}
        if prev is not None:
            lost = prev - passed
            lost_events += len(lost)
            lost_tests |= lost
        ever |= passed
        prev = passed
    final_lost = ever - (prev or set())
    return {"lost_events": lost_events, "tests_ever_lost": len(lost_tests), "ever_passed_not_final": len(final_lost)}
