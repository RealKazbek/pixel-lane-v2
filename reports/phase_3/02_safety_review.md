# 02. Аудит безопасности (Phase 3)

- `services/controller/pl_atc/pressure.py` гарантирует `effective_pressure = 0.0` при `blocked == True`.
- `services/controller/pl_atc/safety.py` проверяет жёсткие инварианты (`min_green`, `max_green`, `max_red`, отсутствие конфликтов).
- Ограничения безопасности не включены в пространство поиска Optuna.
