# 03. Исполнение сигналов в TraCI (`TLSExecutor`)

`TLSExecutor` в `run_experiment.py` строит независимое расписание (`G`/`g`, `y`, `r`) для каждого светофора, применяет его через `setRedYellowGreenState` и сверяет с `getRedYellowGreenState` (`state_mismatches == 0`).
