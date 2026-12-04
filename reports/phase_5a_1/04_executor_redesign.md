# 04. Переработка исполнителя (`continuous_executor.py`)

`ContinuousTLSExecutor` вычисляет позицию в цикле как `(sim_step - offset_s) % cycle_seconds` и обновляет длительности зелёного только для следующего цикла без сброса активных таймеров.
