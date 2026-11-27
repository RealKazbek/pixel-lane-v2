"""B1. Тұрақты (fixed-time) baseline: жасыл ұзақтығы әр циклде бірдей.

Адаптивті алгоритм осы жоспармен салыстырылады (SUMO эксперименттерінде).

Іске қосу (репозиторий түбірінен):
    python services/controller/fixed.py --config services/controller/config.example.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from phases import ConfigError, ControllerConfig, build_plan, check_plan_safety, load_config


def fixed_plan_from_config(cfg: ControllerConfig, mode: str = "fixed", **extra) -> dict:
    plan = build_plan(cfg, cfg.fixed_green_seconds, mode, **extra)
    errors = check_plan_safety(plan, cfg)
    if errors:  # validate_config мұны болдырмауы керек; болса — бағдарлама қатесі
        raise ConfigError("Тұрақты жоспар қауіпсіз емес: " + "; ".join(errors))
    return plan


def fixed_signal_plan(config: dict) -> dict:
    """План фаз с постоянной длительностью (ТЗ-дағы API)."""
    return fixed_plan_from_config(load_config(config))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Тұрақты бағдаршам жоспары (B1).")
    parser.add_argument("--config", default="services/controller/config.example.json")
    parser.add_argument("--output", default=None, help="JSON-ды файлға сақтау")
    args = parser.parse_args(argv)
    try:
        plan = fixed_signal_plan(json.loads(Path(args.config).read_text()))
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
