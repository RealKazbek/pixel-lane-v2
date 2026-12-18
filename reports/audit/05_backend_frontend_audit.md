# 05. Аудит Backend, Frontend и Hardware

## 1. Backend (`services/api/`)
- **Функциональные эндпоинты (`services/api/app/main.py`):**
  - `GET /api/v1/health` (`main.py:25-27`) — рабочий, возвращает `{"status": "ok"}`.
- **Заглушки:**
  - `GET /api/v1/intersections` (`main.py:29-31`) — возвращает захардкоженный список с `demo-1` (Almaty).
  - `GET /api/v1/intersections/{id}/metrics` (`main.py:33-37`) — возвращает синтетические метрики (`vehicle_count=142`, `avg_wait_seconds=37.5`, `data_source="synthetic_demo"`).
- **База данных:** модели SQLAlchemy, миграции Alembic и подключение к PostgreSQL/PostGIS **отсутствуют**, несмотря на наличие `sqlalchemy` и `psycopg` в `requirements.txt` и контейнера `db` в `docker-compose.yml`.

## 2. Frontend (`apps/web/`)
- **Страницы и компоненты:** одна страница `apps/web/src/app/page.tsx` со встроенными карточками; отдельной папки `components/` нет.
- **Моковые данные:** интерфейс запрашивает `GET /api/v1/intersections` и `.../metrics` и отображает пометку `"Prototype — synthetic sample data"` (`page.tsx:17`).
- **Управление SUMO с сайта:** отсутствует.
- **Живая визуализация симуляции:** отсутствует.
- **Хранение и отображение результатов экспериментов:** отсутствует (результаты лежат только в локальных файлах `services/simulation/reports/`).
- **WebSocket / real-time:** отсутствует (только разовый `fetch` в `useEffect`).
- **MapLibre:** отсутствует (нет в `package.json`).

## 3. ESP32 и аппаратная часть
- Файлы прошивок (`.ino`, `.c`, `.cpp`, `platformio.ini`), протоколы связи (MQTT/Serial/HTTP) и драйверы физического макета **отсутствуют**.
- В `README.md:83,87` и `page.tsx:20` указано, что реальное светофорное оборудование не управляется, а ESP32 рассматривается лишь как опциональный настольный макет.
