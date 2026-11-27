"""B2. Адаптивті алгоритм: жасыл уақытты кіреберістердегі жүктемеге қарай бөледі.

Алгоритм (детерминирленген, нейрожелі жоқ):

1. Vision деректерінен әр кіреберістің ағынын есептеу: veh/h = count × 3600 / interval.
   Кезек (queue_length) берілсе, ол кіреберіс сұранысына қосылады.
2. Фаза жүктемесі = оның ең жүктелген (критикалық) кіреберісінің ағыны
   (Webster әдісіндегі критикалық ағын идеясы).
3. Цикл ұзақтығы тұрақты. Жасыл уақыттың қосындысы (цикл − барлық сары және
   all-red) фазаларға жүктемеге пропорционал бөлінеді, әр фаза
   [min_green, max_green] шегінде қалады: g_i = clamp(λ·load_i, min, max),
   λ қосынды дәл жасыл уақытқа тең болатындай бисекциямен табылады.
4. Бүтін секундтарға дөңгелектеу: ең үлкен қалдық әдісі, қосынды сақталады.
5. Дерек жоқ, бос ағын немесе қате кіріс → тұрақты қауіпсіз жоспар (fallback).
6. Шығар алдында жоспар check_plan_safety арқылы тәуелсіз тексеріледі.

Фазалар реті, сары және all-red уақыттары ешқашан өзгермейді.

Іске қосу (репозиторий түбірінен):
    python services/controller/adaptive.py --traffic outputs/counts.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from fixed import fixed_plan_from_config
from phases import ConfigError, ControllerConfig, build_plan, check_plan_safety, load_config


class TrafficDataError(ValueError):
    """Кіріс көлік деректері жоқ, толық емес немесе қате."""


def _non_negative(value, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or math.isnan(value) or math.isinf(value) or value < 0:
        raise TrafficDataError(f"{what}: теріс емес сан болуы керек, берілгені {value!r}")
    return float(value)


def approach_demand(traffic_data: dict) -> dict[str, float]:
    """Vision келісімшартынан әр кіреберістің сұранысын (veh/h) есептейді."""
    if not isinstance(traffic_data, dict):
        raise TrafficDataError("Көлік деректері JSON объект болуы керек")
    counts = traffic_data.get("vehicle_counts")
    if not isinstance(counts, dict) or not counts:
        raise TrafficDataError("vehicle_counts жоқ немесе бос")
    interval = _non_negative(traffic_data.get("interval_seconds"), "interval_seconds")
    if interval == 0:
        raise TrafficDataError("interval_seconds нөлден үлкен болуы керек")

    vehicles = {a: _non_negative(c, f"vehicle_counts.{a}") for a, c in counts.items()}
    total = traffic_data.get("total_vehicles")
    if total is not None and _non_negative(total, "total_vehicles") != sum(vehicles.values()):
        raise TrafficDataError(f"total_vehicles ({total}) vehicle_counts қосындысына "
                               f"({sum(vehicles.values()):g}) тең емес")

    queue = traffic_data.get("queue_length") or {}
    if not isinstance(queue, dict):
        raise TrafficDataError("queue_length объект немесе null болуы керек")
    for a, q in queue.items():
        if a in vehicles:
            vehicles[a] += _non_negative(q, f"queue_length.{a}")

    return {a: v * 3600.0 / interval for a, v in vehicles.items()}


def phase_loads(demand: dict[str, float], cfg: ControllerConfig) -> dict[str, float]:
    """Фаза жүктемесі = оның критикалық (ең жүктелген) кіреберісінің ағыны."""
    loads = {}
    for phase in cfg.phases:
        missing = [a for a in phase.approaches if a not in demand]
        if missing:
            raise TrafficDataError(f"Фаза '{phase.id}': {missing} бойынша дерек жоқ "
                                   "(видеода көрінбеген кіреберіс)")
        loads[phase.id] = max(demand[a] for a in phase.approaches)
    return loads


def allocate_greens(loads: dict[str, float], cfg: ControllerConfig) -> dict[str, int]:
    """Жасыл уақытты жүктемеге пропорционал, [min_green, max_green] шегінде бөледі."""
    lo, hi = cfg.min_green_seconds, cfg.max_green_seconds
    order = [p.id for p in cfg.phases]
    total = float(cfg.total_green_seconds)
    loaded = [p for p in order if loads[p] > 0]
    empty = [p for p in order if loads[p] <= 0]

    def clamp(x: float) -> float:
        return min(hi, max(lo, x))

    if len(loaded) * hi + len(empty) * lo <= total:
        # Жүктелген фазалар max_green-ге жетсе де уақыт артылады: оны бос
        # фазаларға тең бөлеміз (конфигурация n·max_green ≥ total кепілдейді).
        shares = {p: float(hi) for p in loaded}
        rest = (total - len(loaded) * hi) / len(empty) if empty else 0.0
        shares.update({p: clamp(rest) for p in empty})
    else:
        # g_i = clamp(λ·load_i, min, max). Қосынды λ бойынша монотонды өседі,
        # сондықтан қосынды дәл total болатын λ-ны бисекциямен табамыз.
        def allocated(lam: float) -> float:
            return sum(clamp(lam * loads[p]) for p in order)

        low_lam, high_lam = 0.0, 1.0
        while allocated(high_lam) < total:
            high_lam *= 2
        for _ in range(200):
            mid = (low_lam + high_lam) / 2
            if allocated(mid) < total:
                low_lam = mid
            else:
                high_lam = mid
        shares = {p: clamp(high_lam * loads[p]) for p in order}

    # Ең үлкен қалдық әдісі: қосынды дәл total_green болады, шек бұзылмайды.
    greens = {p: max(lo, min(hi, math.floor(shares[p] + 1e-6))) for p in order}
    leftover = cfg.total_green_seconds - sum(greens.values())
    by_remainder = sorted(order, key=lambda p: (-(shares[p] - greens[p]), order.index(p)))
    # validate_config n·min ≤ total ≤ n·max кепілдейді, сондықтан циклдер аяқталады;
    # бәрібір шексіз циклден қорғаймыз.
    while leftover > 0 and any(greens[p] < hi for p in order):
        for p in by_remainder:
            if leftover > 0 and greens[p] < hi:
                greens[p] += 1
                leftover -= 1
    while leftover < 0 and any(greens[p] > lo for p in order):
        for p in reversed(by_remainder):
            if leftover < 0 and greens[p] > lo:
                greens[p] -= 1
                leftover += 1
    return greens


def calculate_signal_plan(traffic_data: dict, config: dict) -> dict:
    """Вернуть валидный план фаз без конфликтов (ТЗ-дағы API).

    Конфигурация қате болса — ConfigError (бұл әзірлеуші қатесі).
    Көлік деректері қате болса — тұрақты жоспар, mode="fixed_fallback".
    """
    cfg = load_config(config)
    try:
        loads = phase_loads(approach_demand(traffic_data), cfg)
    except TrafficDataError as err:
        return fixed_plan_from_config(cfg, "fixed_fallback", fallback_reason=str(err))

    if sum(loads.values()) == 0:
        return fixed_plan_from_config(cfg, "fixed_fallback",
                                      fallback_reason="Ағын нөлге тең — тұрақты жоспар")

    plan = build_plan(cfg, allocate_greens(loads, cfg), "adaptive",
                      phase_load_veh_h={p: round(v, 1) for p, v in loads.items()})
    errors = check_plan_safety(plan, cfg)
    if errors:  # қорғаныс қабаты: ешқашан болмауы керек
        return fixed_plan_from_config(cfg, "fixed_fallback",
                                      fallback_reason="Қауіпсіздік тексерісі: " + "; ".join(errors))
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Адаптивті бағдаршам жоспары (B2).")
    parser.add_argument("--traffic", required=True,
                        help="Vision JSON (бір интервал немесе интервалдар тізімі — соңғысы алынады)")
    parser.add_argument("--config", default="services/controller/config.example.json")
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)
    try:
        config = json.loads(Path(args.config).read_text())
        traffic = json.loads(Path(args.traffic).read_text())
        if isinstance(traffic, list):
            traffic = traffic[-1] if traffic else {}
        plan = calculate_signal_plan(traffic, config)
    except (OSError, json.JSONDecodeError, ConfigError) as err:
        print(f"Қате: {err}")
        return 1
    text = json.dumps(plan, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
