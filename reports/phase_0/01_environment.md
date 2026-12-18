# 01. Восстановление окружения (Phase 0)

## 1. Аппаратная и системная среда
- **ОС:** macOS (`Darwin 27.2.0`, `RELEASE_ARM64_T8140`)
- **Процессор:** Apple A18 Pro (ARM64)
- **Оперативная память:** 8 ГБ (`8589934592` байт)
- **Свободное место на диске:** 63 GiB (`/System/Volumes/Data`, занято 69%)
- **Docker:** `Docker version 29.7.2, build a7dcaa6` (в данной фазе не запускался для экономии ОЗУ)

## 2. Git-состояние
- Создана ветка `research/pl-atc` от коммита `c27cf91` (`main`).
- Создан тег контрольной точки: `phase-0-baseline` на `c27cf91`.
- Отчёты аудита `reports/audit/` сохранены без изменений.

## 3. Команды восстановления окружения
1. **Python 3.12 + анализ + SUMO + FastAPI:**
   ```bash
   uv venv --python /opt/homebrew/opt/python@3.12/bin/python3.12 .venv
   uv pip install --python .venv/bin/python -r requirements-analysis.txt -r services/api/requirements.txt
   uv pip install --python .venv/bin/python "sumo-data==1.28.0"
   ```
   *(Примечание: фиксация `sumo-data==1.28.0` потребовалась из-за несовместимости `eclipse-sumo==1.28.0` с `sumo-data==1.29.0` по библиотеке `libfmt.12.2.0.dylib`.)*
2. **Frontend (`apps/web/`):**
   ```bash
   cd apps/web && npm install
   ```
