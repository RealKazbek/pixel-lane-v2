# 03. Тест эквивалентности исполнения (Execution Parity)

`services/simulation/tests/test_parity_phase5a1.py` (`2.50` с):
- На `almaty_single` (180 с, `seed=1`) состояния светофора на каждом шаге и итоговые метрики (`mean_waiting_time_s`, `completed_trips`) при `ContinuousTLSExecutor` **на 100% совпали** с нативным SUMO.
