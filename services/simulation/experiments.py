"""C3. Эксперимент: S1–S3 × {fixed, fixed_tuned, adaptive} × бірнеше seed.

Бір seed ішінде барлық режимдер бірдей seed-пен іске қосылады, яғни
көліктердің шығу уақыттары бірдей; тек бағдаршам алгоритмі өзгереді.

Іске қосу (репозиторий түбірінен):
    python services/simulation/experiments.py --seeds 1 2 3 4 5

Шығыс (services/simulation/reports/):
    runs.csv        — әр прогонның метрикалары
    summary.json    — орташа, std және прогондар саны
    comparison.csv  — adaptive-тің fixed-ке қатысты өзгерісі, %
    *.png           — графиктер
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from metrics import METRIC_KEYS, compare, summarize_runs
from runner import MODES, RESULTS, run_simulation
from scenarios import SCENARIOS

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"

CHART_METRICS = {
    "average_waiting_time_s": "Орташа күту уақыты, с",
    "average_queue_length_vehicles": "Орташа кезек, көлік",
    "throughput_vehicles": "Өткізу қабілеті, көлік / 30 мин",
    "average_travel_time_s": "Орташа жол уақыты, с",
}


def write_runs_csv(path: Path, runs: list[dict]) -> None:
    keys = METRIC_KEYS + ("vehicles_in_network_at_end", "teleports")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario_id", "mode", "seed", "simulation_seconds", "status", *keys])
        for r in runs:
            w.writerow([r["scenario_id"], r["mode"], r["seed"], r["simulation_seconds"],
                        r["status"], *(r["metrics"].get(k) for k in keys)])


def draw_charts(summary: list[dict], out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scenarios = sorted({r["scenario_id"] for r in summary})
    by = {(r["scenario_id"], r["mode"]): r for r in summary}
    colors = {"fixed": "#b4b8bf", "fixed_tuned": "#6b7280", "adaptive": "#2f6fdf"}
    paths = []
    for key, title in CHART_METRICS.items():
        fig, ax = plt.subplots(figsize=(8, 4.2))
        width = 0.27
        for i, mode in enumerate(MODES):
            xs = [j + (i - (len(MODES) - 1) / 2) * width for j in range(len(scenarios))]
            vals = [by[(s, mode)][key] or 0 for s in scenarios]
            errs = [by[(s, mode)][f"{key}_std"] or 0 for s in scenarios]
            bars = ax.bar(xs, vals, width, yerr=errs, capsize=4, label=mode, color=colors[mode])
            ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=8)
        ax.set_xticks(range(len(scenarios)), [f"{s}\n{SCENARIOS[s]['label']}" for s in scenarios])
        n = by[(scenarios[0], "fixed")]["runs"]
        ax.set_title(f"{title} (орташа ± std, n = {n} seed)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False)
        fig.tight_layout()
        path = out_dir / f"{key}.png"
        fig.savefig(path, dpi=130)
        plt.close(fig)
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="S1–S3 fixed/adaptive эксперименті (C3).")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    parser.add_argument("--scenarios", nargs="+", default=sorted(SCENARIOS), choices=sorted(SCENARIOS))
    parser.add_argument("--seconds", type=int, default=1800)
    parser.add_argument("--out", default=str(REPORTS))
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs, failed = [], []
    total = len(args.scenarios) * len(args.seeds) * len(MODES)
    for scenario in args.scenarios:
        for seed in args.seeds:
            for mode in MODES:
                label = f"{scenario} {mode} seed={seed}"
                try:
                    r = run_simulation(scenario, mode, seed, args.seconds, out_dir=RESULTS / "runs")
                    runs.append(r)
                    m = r["metrics"]
                    print(f"[{len(runs) + len(failed)}/{total}] {label}: wait={m['average_waiting_time_s']} "
                          f"queue={m['average_queue_length_vehicles']} thr={m['throughput_vehicles']}")
                except Exception as err:
                    failed.append({"run": label, "error": str(err)})
                    print(f"[{len(runs) + len(failed)}/{total}] {label}: FAILED {err}")

    summary = summarize_runs(runs)
    # Adaptive екі baseline-мен салыстырылады: қарапайым және бапталған тұрақты жоспар.
    comparison = compare(summary, "fixed") + compare(summary, "fixed_tuned")
    write_runs_csv(out_dir / "runs.csv", runs)
    (out_dir / "summary.json").write_text(json.dumps(
        {"simulation_seconds": args.seconds, "seeds": args.seeds, "modes": list(MODES),
         "failed": failed, "summary": summary, "comparison": comparison},
        indent=2, ensure_ascii=False))
    with open(out_dir / "comparison.csv", "w", newline="") as f:
        if comparison:
            w = csv.DictWriter(f, fieldnames=list(comparison[0]))
            w.writeheader()
            w.writerows(comparison)
    charts = draw_charts(summary, out_dir) if runs else []

    print(json.dumps(comparison, indent=2, ensure_ascii=False))
    print(f"\nЖарамды прогондар: {len(runs)}, қате: {len(failed)}. Есеп: {out_dir}")
    print("Графиктер:", ", ".join(p.name for p in charts))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
