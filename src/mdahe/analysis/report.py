from .analyze import analyze


def report() -> str:
    a = analyze()
    lines = [f"Trajectories: {a['n_trajectories']}", "", "| cohort | cond | contrast | estimate | 95% CI | tasks |", "|---|---|---|---|---|---|"]
    for k, v in a["contrasts"].items():
        c, cond, con = k.split("|")
        lines.append(f"| {c} | {cond} | {con} | {v['estimate']:+.3f} | [{v['lo']:+.3f}, {v['hi']:+.3f}] | {v['tasks']} |")
    lines.append("\nDescriptive only unless the cohort is a frozen confirmatory run.")
    return "\n".join(lines)
