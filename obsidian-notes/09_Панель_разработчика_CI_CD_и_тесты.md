---
tags:
  - omilia
  - devops
  - docker
  - ci-cd
  - tests
---

# Панель разработчика, Docker, CI/CD и тесты

Назад: [[00_Карта_проекта]]. Связанные разделы: [[01_Точки_входа_и_конфигурация]], [[06_REST_API_и_WebSocket]], [[10_Проблемы_и_техдолг]].

## Панель разработчика (`debug.html`, маршруты `/dev` и `/debug`)

Монолитный HTML-файл `src/project_omilia/debug.html` (2128 строк) со встроенными стилями и JS для работы с датасетом и отладки распознавания:

- переключение режима 1 / 2 руки (`toggleHandSwitch`, `setHandMode`);
- прямое подключение к `/ws/gestures` (`initWebSocket`, `sendAction`);
- запись статических серий с обратным отсчётом (`toggleRecording`, `startCapturingFrames`, `cancelRecording`);
- запись и проверка динамических клипов (`startDynamicRecording`, `collectDynamicFrame`, `finishDynamicRecording`) с настраиваемыми локальными правилами порогов;
- CRUD карточки жеста через `GET/POST /api/gestures` и `DELETE /api/gestures/{name}`;
- экспорт (`GET /api/gestures/export`) и импорт (`POST /api/gestures/import`) датасета из JSON-файла;
- ручная проверка озвучки через `GET /api/tts`.

## Контейнеризация (`Dockerfile` и `.dockerignore`)

Multi-stage сборка на базе `python:3.12-slim`:

1. Стадия `builder`: ставит `build-essential`, копирует `pyproject.toml`, `README.md`, `src/` и устанавливает пакет через `pip install --no-cache-dir .`.
2. Стадия `runner`: создаёт пользователя `appuser` (UID/GID `10001`), переносит `site-packages` и бинарники из `builder`, копирует `src/`, `pyproject.toml`, `README.md`.
3. Порт `8000`, `HEALTHCHECK` раз в 30 секунд дёргает `http://localhost:8000/api/gestures`.
4. Запуск: `uvicorn project_omilia.app:app --host 0.0.0.0 --port 8000 --workers 1`.

В `.dockerignore` исключены `*.db`, но сделано исключение `!src/project_omilia/omilia.db`, поэтому база данных с датасетом (и попавшими туда пользователями/сессиями) копируется прямо в образ. Файлы `*.joblib` и `*.onnx` исключены: они генерируются при первом старте контейнера.

## CI/CD (`.github/workflows/`)

### `ci.yml`
Запускается на `push` в `main`, `master`, `frontend` и на `pull_request` в `main`, `master`:

1. `lint`: `ruff check .` и `ruff format --check .` на Python 3.12.
2. `test`: `pip install .[dev]` и `pytest -v`.
3. `test-frontend`: Node.js 20, `node --test tests/*.cjs`.
4. `docker-build`: зависит от первых трёх джоб, проверяет сборку Docker-образа без пуша.

### `cd.yml`
Запускается на тегах `v*.*.*` или вручную (`workflow_dispatch`):

- Multi-arch сборка (`linux/amd64`, `linux/arm64`) через QEMU и Buildx.
- Публикация образа в GitHub Container Registry (`ghcr.io/${{ github.repository }}`) с тегами semver, major.minor, sha и `latest`.

## Тестовый набор (19 файлов)

### Python (`pytest`, 14 файлов)
- `test_api.py`: основные HTTP-эндпоинты и силуэты.
- `test_auth.py`: регистрация, вход, профиль, выход.
- `test_auth_security.py`: `scrypt`, миграция старых SHA-256 хэшей, истечение сессий, роли.
- `test_db.py`: базовые операции SQLite и `features_blob`.
- `test_diagnostics.py`: подсказки по нормали, сгибанию пальцев и положению руки.
- `test_dtw.py`: точность и свойства `dtw_distance`.
- `test_export_import.py`: экспорт/импорт датасета, валидация и перезагрузка моделей.
- `test_invariance_and_augmentation.py`: инвариантность к масштабу и аугментация.
- `test_ml.py`: работа `StaticGesture` и `DynamicGestures`.
- `test_ml_optimization.py`: оптимизированная математика и интеграция DTW.
- `test_pwa_and_mobile.py`: метатеги PWA, `/manifest.json`, `/sw.js`.
- `test_sqlite_catalog.py`: каталог жестов и уровни программы.
- `test_srs.py`: алгоритм SM-2, `review_gesture`, `get_daily_warmup`, `get_user_streak`.
- `test_vad.py`: интеграция проверки фронтенд-VAD из Python.

### Node.js (`node --test tests/*.cjs`, 5 файлов, 34 теста: все проходят)
- `test_diagnostics.cjs` (3 теста): подсказки в `OmiliaDiagnostics`.
- `test_dynamic_clip.cjs` (7 тестов): выбор 8 кадров, пропуски, невалидные точки.
- `test_frontend_modules.cjs` (22 теста): `ui`, `camera`, `socket`, `practice`, `blitz`, `catalog`, `warmup`, `sw.js`, `manifest.json`, атрибуты `<video>`.
- `test_frontend_startup.cjs` (1 тест): инициализация скриптов главной страницы и отклик hero-кнопок.
- `test_inference_invariance.cjs` (1 тест): инвариантность `OmiliaFeatureExtractor` к масштабу.
