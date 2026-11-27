"""Тәжірибе сценарийлері (S1–S3) және олардың маршрут файлдарын жасау.

Әр сценарийде fixed пен adaptive үшін бәрі бірдей: желі, маршруттар, ағын
қарқыны, симуляция уақыты және seed. Тек бағдаршам алгоритмі өзгереді.

Көліктер `probability` ағынымен шығады: әр секундта әр маршрутта көлік шығу
ықтималдығы = veh/h / 3600. Нақты шығу уақыттары SUMO seed-іне байланысты,
сондықтан бір seed → бірдей көліктер жиыны.

Ағын NS бағытында EW-ге қарағанда жоғары (асимметриялы) — адаптивті
алгоритмнің артықшылығы тек жүктеме тең болмағанда байқалуы мүмкін.
Бұл сандар — синтетикалық эксперимент баптаулары, Алматы өлшемдері емес.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import quoteattr

APPROACHES = ("north", "south", "east", "west")

# Кіреберістен шыққан көліктің қайда бұрылатыны (оңға / тура / солға).
TURN_SHARES = {"right": 0.2, "straight": 0.7, "left": 0.1}

# Кіреберіс → бұрылыс → шығатын жол. Солтүстіктен келген көлік оңтүстікке
# қарай жүреді: оңға бұрылса батысқа, солға бұрылса шығысқа шығады.
EXITS = {
    "north": {"right": "west_out", "straight": "south_out", "left": "east_out"},
    "south": {"right": "east_out", "straight": "north_out", "left": "west_out"},
    "east": {"right": "north_out", "straight": "west_out", "left": "south_out"},
    "west": {"right": "south_out", "straight": "east_out", "left": "north_out"},
}

# veh/h әр кіреберіс үшін (2 жолақ).
SCENARIOS: dict[str, dict] = {
    "S1_low": {"label": "Төмен ағын", "flows": {"north": 300, "south": 250, "east": 150, "west": 120}},
    "S2_medium": {"label": "Орташа ағын", "flows": {"north": 600, "south": 500, "east": 300, "west": 250}},
    "S3_high": {"label": "Жоғары ағын", "flows": {"north": 900, "south": 800, "east": 450, "west": 400}},
}


def write_routes(scenario_id: str, path: Path, end_seconds: int) -> Path:
    """Сценарийдің .rou.xml файлын жазады."""
    if scenario_id not in SCENARIOS:
        raise ValueError(f"Белгісіз сценарий '{scenario_id}'. Бары: {sorted(SCENARIOS)}")
    flows = SCENARIOS[scenario_id]["flows"]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f"<!-- {scenario_id}: генерацияланған файл, scenarios.py арқылы жасалады -->",
        "<routes>",
        '    <vType id="car" accel="2.6" decel="4.5" sigma="0.5" length="4.5" minGap="2.5" maxSpeed="13.89"/>',
    ]
    for approach in APPROACHES:
        for turn, share in TURN_SHARES.items():
            prob = flows[approach] * share / 3600.0
            if prob <= 0:
                continue
            flow_id = f"{approach}_{turn}"
            route = f"{approach}_in {EXITS[approach][turn]}"
            lines.append(
                f'    <flow id={quoteattr(flow_id)} type="car" begin="0" end="{end_seconds}" '
                f'probability="{prob:.6f}" departLane="best" departSpeed="max">'
                f'<route edges={quoteattr(route)}/></flow>'
            )
    lines.append("</routes>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path
