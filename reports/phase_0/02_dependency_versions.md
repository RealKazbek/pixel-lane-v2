# 02. Версии зависимостей (Phase 0)

## 1. Системные инструменты
- **Python (venv):** `3.12.15` (`/opt/homebrew/opt/python@3.12/bin/python3.12`)
- **Node.js:** `v26.8.1`
- **SUMO:** `Eclipse SUMO sumo 1.28.0` (arm64 AppleClang, с GUI, Proj, GDAL)
- **Docker:** `29.7.2`

## 2. Ключевые Python-пакеты (`.venv`)
- `eclipse-sumo==1.28.0`, `sumo-data==1.28.0`, `traci==1.28.0`, `sumolib==1.28.0`
- `ultralytics==8.4.220`, `torch==2.15.0`, `torchvision==0.29.2`, `opencv-python==5.1.0.95`
- `numpy==2.5.5`, `matplotlib==3.11.2`, `polars==2.2.0`
- `fastapi==0.165.1`, `uvicorn==0.55.0`, `sqlalchemy==2.1.9`, `psycopg==3.3.9`, `pydantic==2.14.4`
- `pytest==9.2.0`, `httpx==0.29.0`

## 3. Frontend (`apps/web/package.json` / `node_modules`)
- Установлено 361 пакет (`npm install`).
- `next@16.0.1`, `react@19.2.0`, `react-dom@19.2.0`, `lucide-react@^0.468.0`, `typescript@^5.7.0`, `tailwindcss@^4.0.0`, `eslint@^9`.
