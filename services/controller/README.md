# Controller service

Бағдаршамды басқару алгоритмдері: тұрақты (B1) және адаптивті (B2). Нейрожелі жоқ — детерминирленген, тексерілетін және түсіндірілетін алгоритм.

> ⚠️ Бұл оқу прототипі. Тек SUMO симуляциясы мен жарықдиодты макетке арналған, **нақты бағдаршамдарға қосылмайды**. Конфигурациядағы сандар (цикл, сары, min_green т.б.) — формат мысалы, нормативтік баптаулар емес.

| Файл | Мазмұны |
|---|---|
| `phases.py` | Конфигурацияны оқу және тексеру, жоспардың тәуелсіз қауіпсіздік тексерісі (`check_plan_safety`) |
| `fixed.py` | B1: `fixed_signal_plan(config)` — тұрақты жоспар (baseline) |
| `adaptive.py` | B2: `calculate_signal_plan(traffic_data, config)` — адаптивті жоспар |
| `config.example.json` | 4 кіреберіс, 2 фаза (NS / EW) мысалы |
| `examples/` | Кіріс және шығыс JSON мысалдары |

Тек Python стандартты кітапханасы қолданылады (тесттер үшін `pytest`).

## Іске қосу

Репозиторий түбірінен:

```sh
python services/controller/fixed.py
python services/controller/adaptive.py --traffic services/controller/examples/traffic_input.json
python services/controller/adaptive.py --traffic outputs/counts.json   # Vision шығысы
```

`--config` (әдепкі `services/controller/config.example.json`), `--output` (JSON-ды файлға сақтау). Vision `counts.json` интервалдар тізімі болса, соңғы интервал алынады.

Python-нан:

```python
from adaptive import calculate_signal_plan
from fixed import fixed_signal_plan

plan = calculate_signal_plan(traffic_data, config)   # dict → dict
baseline = fixed_signal_plan(config)
```

## Конфигурация

```json
{
  "phases": [
    {"id": "north_south", "approaches": ["north", "south"]},
    {"id": "east_west",   "approaches": ["east", "west"]}
  ],
  "conflicts": [["north", "east"], ["north", "west"], ["south", "east"], ["south", "west"]],
  "timing": {
    "cycle_seconds": 90, "yellow_seconds": 3, "all_red_seconds": 2,
    "min_green_seconds": 15, "max_green_seconds": 60, "max_red_seconds": 80
  }
}
```

- `phases` — **орындалу ретімен**. Алгоритм ретті өзгертпейді.
- `conflicts` — бір мезгілде жасыл алмайтын кіреберіс жұптары. Нақты бұрылыстар мен жаяу жүргіншілер осы жерде сипатталуы керек.
- `fixed_green_seconds` (міндетті емес) — тұрақты жоспардың жасылы; берілмесе тең бөлінеді.

`load_config` іске қосылғанда тексереді, қате болса `ConfigError`:

1. Бір фазада қақтығысатын кіреберістер жоқ.
2. `min_green ≤ max_green`, ал жасыл уақыт (цикл − фазалар × (сары + all-red)) барлық фазаларға шектер ішінде бөлінетіндей.
3. **Голодание жоқ:** ең нашар жағдайда (өз фазасы `min_green` алса) кіреберістің қызылы `max_red_seconds`-тан аспайды.
4. Тұрақты жоспар да осы шектерді сақтайды.

## Адаптивті алгоритм

1. Әр кіреберістің сұранысы: `veh/h = (vehicle_count + queue_length) × 3600 / interval_seconds`.
2. Фаза жүктемесі = оның **критикалық** (ең жүктелген) кіреберісінің ағыны (Webster әдісінің идеясы): NS фазасында north 24, south 18 болса, жүктеме 24 бойынша.
3. Цикл ұзақтығы тұрақты. Жасыл уақыт `g_i = clamp(λ · load_i, min_green, max_green)` бойынша бөлінеді, `λ` қосынды дәл жасыл уақытқа тең болатындай бисекциямен табылады. Шекке тірелген фаза бекітіледі, қалғаны басқаларға пропорционал бөлінеді.
4. Бүтін секундқа дөңгелектеу — ең үлкен қалдық әдісімен (қосынды мен шектер сақталады).
5. Шығар алдында `check_plan_safety` жоспарды тәуелсіз тексереді; бұзылыс табылса — тұрақты жоспар.

Сары мен all-red аралықтары ешқашан қысқартылмайды. Фаза әр көлікке қарай ауыспайды — бір цикл ішінде ұзақтықтар тұрақты.

### Fallback — тұрақты қауіпсіз жоспар

Төмендегі жағдайларда `mode: "fixed_fallback"` және `fallback_reason` қайтарылады:

| Жағдай | Мысал |
|---|---|
| Дерек жоқ / құрылымы қате | `null`, `{}`, `vehicle_counts` жоқ |
| Қате мән | теріс сан, мәтін, `NaN`, `interval_seconds: 0` |
| Сәйкессіздік | `total_vehicles` ≠ `vehicle_counts` қосындысы |
| Фазаның кіреберісі бойынша дерек жоқ | Vision-да `north`/`south` көрінбеген |
| Ағын нөлге тең | барлық `vehicle_counts` = 0 |

Конфигурацияның өзі қате болса — fallback емес, `ConfigError` (бұл әзірлеуші қатесі, жасырмау керек).

## Кіріс / шығыс

Кіріс — Vision келісімшарты ([`examples/traffic_input.json`](examples/traffic_input.json), ТЗ мысалындағы сандар):

```json
{"intersection_id": "intersection_001", "interval_seconds": 60,
 "vehicle_counts": {"north": 24, "south": 18, "east": 35, "west": 12}, "total_vehicles": 89}
```

Шығыс — Controller келісімшарты ([`examples/plan_adaptive.json`](examples/plan_adaptive.json)):

```json
{
  "intersection_id": "intersection_001",
  "mode": "adaptive",
  "cycle_seconds": 90,
  "phases": [
    {"id": "north_south", "approaches": ["north", "south"], "green_seconds": 33, "yellow_seconds": 3, "all_red_seconds": 2},
    {"id": "east_west",   "approaches": ["east", "west"],   "green_seconds": 47, "yellow_seconds": 3, "all_red_seconds": 2}
  ],
  "phase_load_veh_h": {"north_south": 1440.0, "east_west": 2100.0}
}
```

Тұрақты жоспарда екі фаза да 40 с ([`examples/plan_fixed.json`](examples/plan_fixed.json)).

`mode`: `fixed` | `adaptive` | `fixed_fallback`. ТЗ мысалына **қосымша** өрістер: `cycle_seconds`, `approaches`, `phase_load_veh_h`, `fallback_reason` — API әзірлеушісімен келісу керек.

## Тесттер

```sh
cd services/controller
python -m pytest -q
```

ТЗ-дағы минималды тесттердің бәрі бар:

- ешбір фаза `min_green`-нен аз немесе `max_green`-нен көп алмайды (500 кездейсоқ кіріс);
- қақтығысатын бағыттарға бір мезгілде жасыл жоқ, мұндай конфигурация қабылданбайды;
- нөлдік ағында қауіпсіз тұрақты жоспар;
- NS жүктемесі EW-ге қарағанда өскенде NS жасылы монотонды өседі (max_green-ге дейін);
- бірдей кіріс → бірдей нәтиже.

Қосымша: сары / all-red өзгермейді, цикл ұзақтығы мен фазалар реті сақталады, бос бағыт та жасыл алады (голодание жоқ), критикалық кіреберіс, кезек, қате кірістер → fallback, 3 фазалы қиылыс, қауіпті конфигурациялар, қауіпсіздік тексерісі бұзылыстарды ұстайды.

## Шектеулер

- Бір циклдік жоспар: алгоритм соңғы интервал деректерімен келесі циклді есептейді. Нақты уақыттағы (actuated) басқару — SUMO/TraCI кезеңінде.
- Тест видеода тек `east` / `west` көрінеді, сондықтан осы деректермен адаптивті жоспар `fixed_fallback` болады (NS бойынша дерек жоқ). Адаптивті режимді тексеру үшін барлық кіреберістер көрінетін видео немесе SUMO-дағы детекторлар керек.
- Сатурация ағыны мен жолақ саны ескерілмейді (фаза жүктемесі = критикалық кіреберіс ағыны).
