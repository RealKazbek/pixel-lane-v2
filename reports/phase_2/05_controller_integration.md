# 05. Интеграция контроллеров

В `run_experiment.py` каждый светофор получает собственный экземпляр `PLATCController` и `TraCIStateCollector` с независимым состоянием EMA и журналом решений (`decisions`).
Базовые алгоритмы (`fixed`, `fixed_tuned`, `adaptive`) в `runner.py` сохранены без изменений.
