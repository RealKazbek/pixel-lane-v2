# Контракты данных Vision / Controller / Simulation

Документ для первого разработчика (API, база данных, дашборд) — раздел 7 ТЗ «Что передавать первому разработчику». Все примеры — реальные выходы модулей. Поля, которых нет в примерах ТЗ, отмечены **[+]** и требуют согласования; названия полей без согласования не меняем.

Все модули — чистые Python-функции `dict → dict` и CLI-скрипты, без сети и БД. API может импортировать функции или запускать CLI.

---

## 1. Vision → `vehicle counts`

Источник: `services/vision/counter.py` → `outputs/counts.json` (**список** интервалов; последний — самый свежий).

```json
{
  "intersection_id": "intersection_001",
  "timestamp": null,
  "video_offset_s": 17.0,
  "interval_seconds": 30.0,
  "vehicle_counts": {"west": 7, "east": 10},
  "total_vehicles": 17,
  "unobserved_directions": ["north", "south"],
  "visible_vehicles": {"avg": 6.51, "max": 12},
  "queue_length": {"west": 1.05},
  "source": "intersection_pie_ix_sherbrooke.webm"
}
```

| Поле | Тип | Смысл |
|---|---|---|
| `intersection_id` | str | Идентификатор перекрёстка |
| `timestamp` | str (ISO 8601, UTC) \| null | Начало интервала. `null`, если реальное время съёмки неизвестно (`recording_start` не задан в конфиге) |
| `interval_seconds` | number | Длительность интервала, с (30 или 60; последний может быть короче) |
| `vehicle_counts` | {направление: int} | Машины, **пересёкшие линию подсчёта** этого въезда за интервал. Ключи — условные въезды `north/south/east/west`, не типы поворотов |
| `total_vehicles` | int | Всегда равно сумме `vehicle_counts` |
| `source` | str | Имя видео |
| **[+]** `video_offset_s` | number | Начало интервала от начала видео, с |
| **[+]** `unobserved_directions` | [str] | Въезды, которых не видно на видео. Они **не пишутся как 0** — это были бы ложные данные |
| **[+]** `visible_vehicles` | {avg, max} | Сколько машин видно в кадре (не равно проехавшим) |
| **[+]** `queue_length` | {направление: number} \| null | Средняя очередь в зоне очереди (стоящие машины). **Не выводится** из `vehicle_counts`. `null`, если зоны не настроены |

Дополнительно: `outputs/counts.csv` (то же таблицей), `outputs/count_events.csv` (`direction, track_id, class_name, frame, time_s` — каждое событие подсчёта), `outputs/tracks.csv` (каждый трек в каждом кадре).

### Вызов

```sh
python services/vision/tracker.py data/video.mp4 --device mps     # → outputs/tracks.csv
python services/vision/counter.py --interval 60                    # → outputs/counts.json
```

```python
from counter import load_config, read_tracks_csv, count_tracks   # sys.path: services/vision
intervals, events = count_tracks(read_tracks_csv("outputs/tracks.csv"), load_config(config_dict), "video.mp4")
```

### Ошибки

| Ситуация | Поведение |
|---|---|
| Файл видео не найден / не открывается / пустой | `ValueError` с понятным сообщением; CLI печатает `Қате: …`, код возврата 1 |
| Нет `tracks.csv` или не хватает столбцов | `ValueError` («Алдымен tracker.py іске қосыңыз» / «бағандар жетіспейді») |
| Неверный конфиг (направление, линия, интервал ≤ 0) | `ValueError` с названием поля |

---

## 2. Controller → `signal plan`

Источник: `services/controller/fixed.py`, `services/controller/adaptive.py`.

Вход — контракт Vision (один интервал). Выход:

```json
{
  "intersection_id": "intersection_001",
  "mode": "adaptive",
  "cycle_seconds": 90,
  "phases": [
    {"id": "north_south", "approaches": ["north", "south"], "green_seconds": 33, "yellow_seconds": 3, "all_red_seconds": 2},
    {"id": "east_west", "approaches": ["east", "west"], "green_seconds": 47, "yellow_seconds": 3, "all_red_seconds": 2}
  ],
  "phase_load_veh_h": {"north_south": 1440.0, "east_west": 2100.0}
}
```

| Поле | Тип | Смысл |
|---|---|---|
| `intersection_id` | str | |
| `mode` | `fixed` \| `adaptive` \| `fixed_fallback` | `fixed_fallback` — входные данные непригодны, выдан безопасный фиксированный план |
| `phases[]` | список, **в порядке исполнения** | `id`, `green_seconds`, `yellow_seconds`, `all_red_seconds` — целые секунды |
| **[+]** `cycle_seconds` | int | Сумма всех фаз; постоянна |
| **[+]** `phases[].approaches` | [str] | Въезды с зелёным в этой фазе |
| **[+]** `phase_load_veh_h` | {фаза: number} | Только `adaptive`: нагрузка критического въезда фазы, авт/ч |
| **[+]** `fallback_reason` | str | Только `fixed_fallback`: почему не адаптивный |

Гарантии: `min_green ≤ green ≤ max_green`; жёлтый и all-red никогда не меняются; нет одновременного зелёного для конфликтующих въездов; ни один въезд не ждёт дольше `max_red_seconds`.

### Вызов

```sh
python services/controller/adaptive.py --traffic outputs/counts.json --output plan.json
python services/controller/fixed.py --output plan_fixed.json
```

```python
from adaptive import calculate_signal_plan   # sys.path: services/controller
from fixed import fixed_signal_plan
plan = calculate_signal_plan(traffic_data, config)
```

### Ошибки

| Ситуация | Поведение |
|---|---|
| Данные о трафике отсутствуют, неверного типа, отрицательные, NaN, `interval_seconds: 0`, `total_vehicles` ≠ сумме, нет данных по въезду фазы, нулевой поток | **Не исключение**: `mode: "fixed_fallback"` + `fallback_reason` |
| Конфигурация опасна или неверна (конфликт в фазе, цикл не помещается в min/max, ожидание > `max_red_seconds`) | `phases.ConfigError` (подкласс `ValueError`) — ошибка разработчика, не скрывается |

---

## 3. Simulation → `run result`

Источник: `services/simulation/runner.py` (один прогон), `services/simulation/experiments.py` (серия).

```json
{
  "scenario_id": "S2_medium",
  "scenario": {
    "label": "Орташа ағын",
    "flows_veh_h": {"north": 600, "south": 500, "east": 300, "west": 250},
    "turn_shares": {"right": 0.2, "straight": 0.7, "left": 0.1},
    "network": "intersection.net.xml"
  },
  "mode": "adaptive",
  "seed": 42,
  "simulation_seconds": 1800,
  "status": "completed",
  "metrics": {
    "average_waiting_time_s": 12.31,
    "average_travel_time_s": 64.36,
    "average_speed_mps": 9.89,
    "throughput_vehicles": 822,
    "average_queue_length_vehicles": 5.59,
    "vehicles_in_network_at_end": 31,
    "teleports": 0
  },
  "cycles": 20,
  "adaptive_cycles": 19
}
```

| Поле | Смысл |
|---|---|
| `scenario_id`, `scenario` | Конфигурация сценария: поток по въездам (авт/ч), доли поворотов, сеть |
| `mode` | `fixed` \| `fixed_tuned` \| `adaptive` |
| `seed` | Seed SUMO; одинаковый seed → одинаковый набор машин и одинаковый результат |
| `status` | `completed` \| `failed` (при `failed` вместо `metrics` — `error`) |
| `metrics` | Определения и период — `services/simulation/README.md`, раздел «Метрикалар» |
| **[+]** `cycles`, `adaptive_cycles` | Сколько циклов светофора, из них рассчитано адаптивно |

Серия (`experiments.py`) пишет `summary.json`: `{simulation_seconds, seeds, modes, failed, summary[], comparison[]}`, где `summary[]` — среднее и `*_std` по каждой метрике и `runs` (число прогонов), `comparison[]` — изменение adaptive относительно `fixed` и `fixed_tuned`, %.

### Вызов

```sh
python services/simulation/runner.py --scenario S2_medium --mode adaptive --seed 42
python services/simulation/experiments.py --seeds 1 2 3 4 5 --out services/simulation/reports
```

```python
from runner import run_simulation   # sys.path: services/simulation
result = run_simulation("S2_medium", "adaptive", seed=42, simulation_seconds=1800)
```

### Ошибки

| Ситуация | Поведение |
|---|---|
| Неизвестный сценарий / режим | `ValueError`; CLI — ошибка argparse |
| Ошибка SUMO / TraCI | CLI печатает JSON `{"status": "failed", "error": …}`, код 1; `experiments.py` продолжает серию и перечисляет сбои в `failed` |

---

## Что нужно согласовать

1. Поля **[+]** во всех трёх контрактах — оставить, переименовать или убрать.
2. `timestamp: null` при неизвестном времени съёмки — устраивает ли API, или нужен другой источник времени.
3. Отсутствующие въезды: `unobserved_directions` вместо нулей.
4. Хранит ли API полный список интервалов Vision или только последний.
