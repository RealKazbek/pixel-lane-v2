"""Optuna study runner, SQLite persistence, and paired bootstrap statistics."""

from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import optuna

SIM_DIR = Path(__file__).resolve().parents[1] / "simulation"
OPT_DIR = Path(__file__).resolve().parent
for p in (SIM_DIR, OPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from constraints import is_config_feasible  # noqa: E402
from objective import compute_network_objective  # noqa: E402
from run_experiment import run_single_experiment  # noqa: E402
from search_space import normalize_weights, sample_pl_atc_params  # noqa: E402
from splits import DATASET_SPLITS, splits_hash  # noqa: E402


def bootstrap_ci(values: List[float], n_boot: int = 1000, seed: int = 42) -> Tuple[float, float, float]:
    """Return (mean, ci_low_95, ci_high_95) using percentile bootstrap."""
    if not values:
        return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(n_boot))
    return (
        round(sum(values) / n, 4),
        round(means[int(0.025 * n_boot)], 4),
        round(means[int(0.975 * n_boot)], 4),
    )


def run_optuna_calibration(
    out_dir: Path,
    n_trials: int = 20,
    sampler_type: str = "tpe",
    seed: int = 42,
    duration_s: int = 180,
) -> Dict:
    """Run reproducible Optuna calibration with SQLite persistence."""
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / "optuna_study.db"
    storage = f"sqlite:///{db_path}"
    study_name = f"pl_atc_{sampler_type}_s{seed}"

    sampler = (
        optuna.samplers.TPESampler(seed=seed)
        if sampler_type == "tpe"
        else optuna.samplers.RandomSampler(seed=seed)
    )
    study = optuna.create_study(
        study_name=study_name,
        storage=storage,
        load_if_exists=True,
        direction="minimize",
        sampler=sampler,
    )

    cal_scenarios = DATASET_SPLITS["calibration"]["scenarios"]
    cal_seeds = DATASET_SPLITS["calibration"]["seeds"]

    # Compute baseline once per (network, scenario, seed)
    baselines: Dict[Tuple[str, str, int], Dict] = {}
    for net, scen in cal_scenarios:
        for s in cal_seeds:
            baselines[(net, scen, s)] = run_single_experiment(
                net, scen, "pl_atc_v1", seed=s, duration=duration_s, headless=True
            )

    t0 = time.perf_counter()

    def objective_fn(trial: optuna.Trial) -> float:
        params = sample_pl_atc_params(trial)
        if not is_config_feasible(params):
            raise optuna.TrialPruned("Infeasible config")

        scores: List[float] = []
        for net, scen in cal_scenarios:
            for s in cal_seeds:
                res = run_single_experiment(
                    net,
                    scen,
                    "pl_atc_v3",
                    seed=s,
                    duration=duration_s,
                    headless=True,
                    controller_params=params,
                )
                scores.append(compute_network_objective(res, baselines[(net, scen, s)]))
        return sum(scores) / len(scores)

    remaining = max(0, n_trials - len(study.trials))
    if remaining > 0:
        study.optimize(objective_fn, n_trials=remaining)

    best_raw = {
        "alpha_queue": study.best_params["raw_alpha_queue"],
        "beta_demand": study.best_params["raw_beta_demand"],
        "gamma_wait": study.best_params["raw_gamma_wait"],
        "delta_speed": study.best_params["raw_delta_speed"],
    }
    best_norm = normalize_weights(best_raw)
    selected = {
        **best_norm,
        "spillback_exponent_k": study.best_params["spillback_exponent_k"],
        "ema_alpha": study.best_params["ema_alpha"],
        "downstream_block_threshold": study.best_params["downstream_block_threshold"],
    }
    cfg_hash = hashlib.sha256(json.dumps(selected, sort_keys=True).encode("utf-8")).hexdigest()

    summary = {
        "study_name": study_name,
        "n_trials_total": len(study.trials),
        "best_value": study.best_value,
        "selected_params": selected,
        "config_hash": cfg_hash,
        "splits_hash": splits_hash(),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (out_dir / "calibration_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
