# 01. Обзор проекта Pixel Lane V2

## 1. Состояние Git
- **Текущая ветка:** `main` (`main...origin/main`, чистое рабочее дерево на момент аудита).
- **Последние коммиты:**
  - `c27cf91` — Merge pull request #6 from `RealKazbek/feature/integration`
  - `4263918` — Merge pull request #5 from `RealKazbek/feature/simulation`
  - `b2d3c50` — Merge pull request #4 from `RealKazbek/feature/controller`
  - `4a7d989` — Merge pull request #3 from `RealKazbek/feature/vision-counting`
  - `54b6a8e` — Merge pull request #2 from `RealKazbek/feature/vision-tracking`
  - `47aaec8` — Merge pull request #1 from `RealKazbek/feature/vision-detection`
  - `4a9ff2d` — `docs: give a realistic pipeline run time`

## 2. Архитектура и структура директорий
Проект организован как монорепозиторий из независимых сервисов, соединённых локальным CLI-оркестратором:
- `apps/web/` — Next.js 16 (React 19, TypeScript, Tailwind CSS v4) веб-интерфейс (сейчас прототип со статическими карточками).
- `services/api/` — FastAPI-сервис (сейчас только health-check и синтетические фикстуры).
- `services/vision/` — модуль компьютерного зрения (YOLO11n + ByteTrack + линейный подсчёт + оценка очереди по пиксельной зоне).
- `services/controller/` — модуль расчёта светофорных планов (фиксированный `fixed.py`, адаптивный `adaptive.py`, валидация безопасности `phases.py`).
- `services/simulation/` — интеграция с SUMO и TraCI (`runner.py`, `scenarios.py`, `experiments.py`, `metrics.py`, `networks/`, `reports/`).
- `scripts/run_pipeline.py` — сквозной CLI-скрипт, запускающий этапы последовательно через локальные файлы в `outputs/`.
- `docs/contracts.md` — спецификация JSON-контрактов между модулями и список открытых вопросов интеграции.
- `docker-compose.yml` — оркестрация `db` (`postgis/postgis:16-3.4`), `api` и `web` (без `vision`, `controller`, `simulation`).

## 3. Технологии, зависимости и версии
- **Python (среда аудита):** `Python 3.15.2` (глобально; виртуальные окружения `.venv` отсутствуют).
- **API (`services/api/requirements.txt`):** `fastapi>=0.115,<1`, `uvicorn[standard]>=0.30,<1`, `sqlalchemy>=2,<3`, `psycopg[binary]>=3,<4`, `pydantic-settings>=2,<3`, `pytest>=8,<10`, `httpx>=0.27,<1`.
- **Frontend (`apps/web/package.json`):** `next: 16.0.1`, `react: 19.2.0`, `react-dom: 19.2.0`, `lucide-react: ^0.468.0`, `typescript: ^5.7.0`, `tailwindcss: ^4.0.0`, `eslint: ^9`, `eslint-config-next: 16.0.1` (`Node v26.8.1`).
- **Vision / Controller / Simulation:** `ultralytics`, `opencv`, `numpy`, `traci`, `matplotlib`, `pytest` (в соответствующих `requirements.txt`).

## 4. Документация и прогресс реализации
- В `README.md` (строки 47–50, 74–83) зафиксировано, что автономные модули `vision`, `controller`, `simulation` и `scripts/run_pipeline.py` реализованы, но **не подключены к API и БД**.
- В `docs/contracts.md` (строки 181–186) перечислены 4 нерешённых вопроса по контрактам перед интеграцией с API/БД.

## 5. Незавершённые модули, заглушки и технический долг
1. **Заглушки в API и UI:** `services/api/app/main.py` отдаёт захардкоженный перекрёсток `demo-1` и синтетические метрики (`data_source="synthetic_demo"`).
2. **Неиспользуемая БД:** `docker-compose.yml` поднимает PostGIS, а `services/api/requirements.txt` содержит `sqlalchemy` и `psycopg`, но моделей БД и миграций нет.
3. **Несоответствия в документации:** `README.md:14` упоминает директорию `infra/`, которой нет; `README.md:57` ссылается на `.env.example`, которого нет.
4. **Ограничение CORS:** `services/api/app/main.py:8` разрешает только `allow_methods=["GET"]`.
5. **Отсутствие интеграции между этапами в демо:** `scripts/run_pipeline.py` не передаёт реальные подсчёты из `outputs/counts.json` в SUMO, а при передаче их в `adaptive.py` срабатывает `fixed_fallback` из-за отсутствия направлений `north` и `south`.
