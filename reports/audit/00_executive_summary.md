# 00. Исполнительное резюме аудита Pixel Lane V2

## Общий вывод
Репозиторий `RealKazbek/pixel-lane-v2` (ветка `main`, коммит `c27cf91`) представляет собой хорошо структурированный, но **частично интегрированный прототип**. Автономные Python-модули (`vision`, `controller`, `simulation`) реализованы и документированы, однако веб-интерфейс (`apps/web`), бэкенд (`services/api`) и база данных (`PostGIS`) пока работают на синтетических заглушках.

## Ключевые факты по направлениям
1. **Алгоритм управления (`services/controller/`):** реализовано пропорциональное распределение зелёного времени по критической нагрузке фаз с бисекцией, округлением методом наибольших остатков и строгой проверкой безопасности (`check_plan_safety`). Не учитываются: поток насыщения, число полос, повороты, соседние светофоры, заторы ниже по потоку, пешеходы и ОТ.
2. **SUMO и эксперименты (`services/simulation/`):** по историческим данным (45 прогонов), `adaptive` снижает время ожидания на **8.3–50.6%** относительно равного фиксированного плана (`40/40`), но уступает на **4.8–6.3%** настроенному фиксированному плану (`53/27`) из-за постоянного спроса и шума одного цикла. Реальной геометрии Алматы и OSM-импорта нет.
3. **Компьютерное зрение (`services/vision/`):** YOLO11n + ByteTrack + линейный подсчёт дают `precision = 1.000`, `recall = 0.882` на тестовом видео (окно 17–47 с, 2 направления). В демо `run_pipeline.py` реальные данные вызывают `fixed_fallback` из-за отсутствия направлений `north`/`south`.
4. **Backend, Frontend, Hardware:** API отдаёт `synthetic_demo`, БД не подключена, MapLibre/WebSocket/управление SUMO с сайта отсутствуют, файлов для ESP32 нет.
5. **Верификация в среде аудита:** запуск `pytest`, `npm run lint/build`, `tsc` и `sumo` заблокирован из-за отсутствия установленных окружений (`.venv`, `node_modules`) и бинарника `sumo`.

## Полный список отчётов
- [01_project_overview.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/01_project_overview.md)
- [02_algorithm_audit.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/02_algorithm_audit.md)
- [03_sumo_audit.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/03_sumo_audit.md)
- [04_vision_audit.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/04_vision_audit.md)
- [05_backend_frontend_audit.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/05_backend_frontend_audit.md)
- [06_testing_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/06_testing_results.md)
- [07_feature_status_matrix.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/07_feature_status_matrix.md)
- [08_graduation_readiness.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/audit/08_graduation_readiness.md)
