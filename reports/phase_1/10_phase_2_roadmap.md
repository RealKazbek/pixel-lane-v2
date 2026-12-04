# 10. Дорожная карта Phase 2 (Phase 1)

1. Интегрировать `PLATCController` (V1–V3) в `services/simulation/runner.py` через TraCI.
2. Добавить в `services/simulation/scenarios.py` нестационарные (пиковые) сценарии, асимметричную геометрию и заторы ниже по потоку.
3. Импортировать реальный участок УДС Алматы из OpenStreetMap в SUMO.
4. Провести калибровку, абляционное исследование и сравнительные эксперименты против `fixed`, `fixed_tuned`, `adaptive`, `actuated` и `max_pressure`.
