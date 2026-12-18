# 03. Результаты автоматического тестирования (Phase 0)

Все тесты выполнены в восстановленном окружении (`.venv` и `apps/web/node_modules`).

| Модуль / Проверка | Команда | Результат | Время | Примечания |
|---|---|---|---|---|
| `services/controller` | `pytest -q` | **29 passed** | 0.20 с | Без ошибок |
| `services/simulation` | `pytest -q` | **22 passed** | 4.70 с | Включая `test_short_sumo_run` |
| `services/vision` | `pytest -q` | **50 passed** | 5.49 с | Без ошибок |
| `services/api` | `PYTHONPATH=. pytest -v` | **3 passed** | 0.31 с | Требует `PYTHONPATH=.` |
| `apps/web` (lint) | `npm run lint` | **0 errors** | — | 1 warning в `postcss.config.mjs` |
| `apps/web` (tsc) | `npx tsc --noEmit` | **0 errors** | — | Без ошибок |
| `apps/web` (build) | `npm run build` | **PASSED** | ~3.0 с | Next.js 16.0.1 (Turbopack) |
| SUMO smoke test | `.venv/bin/sumo --version` | **PASSED** | — | `Eclipse SUMO sumo 1.28.0` |
| `netconvert` test | `netconvert --node-files=... --edge-files=...` | **PASSED** | — | `Success.` |
| TraCI import test | `python -c "import traci, sumolib"` | **PASSED** | — | Корректный импорт из `.venv` |

**Итого:** 104/104 Python-тестов пройдены, фронтенд собирается и проходит проверки, SUMO/TraCI/netconvert полностью работоспособны.
