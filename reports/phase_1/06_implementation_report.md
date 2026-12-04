# 06. Отчёт о реализации (Phase 1)

Создан пакет `services/controller/pl_atc/`:
- `models.py` — типизированные структуры геометрии и динамического состояния с `DataProvenance` и `PhaseExplanation`.
- `config.py` — `PLATCConfig` и `Variant` (`V1`, `V2`, `V3`).
- `geometry.py` — подсчёт полос, эффективного потока насыщения (с понижением 0.85 для совмещённых полос), карты конфликтов.
- `capacity.py` — расчёт $K_i = \sum_j (L_{ij}/l_{\text{eff}})$.
- `normalization.py` — безопасные функции нормировки в $[0, 1]$.
- `smoothing.py` — `EMASmoother` для сглаживания шума.
- `pressure.py` — расчёт давления фаз для V1–V3.
- `allocation.py` — бисекция + метод наибольших остатков для детерминированного целочисленного распределения.
- `safety.py` — валидация геометрии/конфига и проверка плана.
- `prediction.py` — спецификация V4 (`estimate_travel_time_s`).
- `controller.py` — `PLATCController.calculate_plan()` с формированием человекочитаемого объяснения (`reason`) для каждой фазы.

Существующие файлы `fixed.py`, `adaptive.py`, `phases.py` не изменялись.
