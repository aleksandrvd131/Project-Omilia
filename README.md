# Голос рук (Project Omilia)

Веб-платформа (PWA) для изучения русского жестового языка (РЖЯ) с распознаванием жестов через веб-камеру в реальном времени.

## Возможности

- Распознавание статических жестов (одной или двумя руками): обучение `KNeighborsClassifier` (`scikit-learn`) на сервере и экспорт в ONNX / JSON-веса для инференса прямо в браузере через `onnxruntime-web` (с запасным вариантом на CPU).
- Распознавание динамических жестов: сравнение последовательностей кадров алгоритмом DTW с полосовым окном Сакое-Чиба (`Sakoe-Chiba band`) поверх WebSocket (`/ws/gestures`).
- Интервальные повторения (SM-2): ежедневная разминка (`/api/gestures/warmup`) и фиксация результатов повторений (`/api/gestures/review`) по алгоритму SuperMemo-2.
- Блиц-режим и озвучка: проверка знаний (`/api/blitz/questions`) и синтез речи через `gTTS` (`/api/tts`).
- Работа с каталогом жестов: регистрация и аутентификация пользователей (хэширование паролей `scrypt`, сессии в SQLite), экспорт и импорт эталонов, генерация силуэтов жестов.
- Панель разработчика (`/dev`, `/debug`): запись новых статических и динамических жестов, аугментация, диагностика качества выборки и отладка.

## Стек

- Бэкенд: Python 3.12+, FastAPI, Uvicorn, WebSockets, SQLite (`omilia.db`), `scikit-learn`, `numpy`, `gTTS`, Pydantic.
- Фронтенд: ванильный JavaScript (ES-модули), MediaPipe Hands и Pose, `onnxruntime-web`, Service Worker и Web App Manifest (PWA).
- Инструменты: `uv` / `pip`, `ruff`, `pytest`, Node.js 20 (`node:test`), Docker.

## Структура проекта

```text
src/project_omilia/
├── app.py                  # Фабрика FastAPI-приложения, статика и PWA-маршруты
├── serv.py                 # Точка входа для Uvicorn
├── db.py                   # Схема SQLite, пользователи, сессии, SM-2, эталоны
├── gestures.py             # Движок классификации статических жестов (kNN)
├── body.py, math.py        # Геометрия точек рук и позы, вспомогательные расчёты
├── core/config.py          # Пути и пороги DTW для динамических жестов
├── api/                    # Роутеры: auth, gestures, models, blitz, tts, websocket
├── schemas/                # Pydantic-схемы запросов и ответов
├── services/               # Сервисы: static, dynamic, pose, silhouette
├── ml/                     # DTW, экспорт в ONNX (IR-8 / Opset-17), аугментация, диагностика
├── debug.html              # Панель разработчика (/dev)
└── frontend/               # Клиентское приложение (index.html, inference.js, modules/)
tests/                      # Тесты бэкенда (pytest) и фронтенда (node --test)
```

## Запуск локально

Требуется Python >= 3.12.

### Через uv

```bash
uv sync --extra dev
uv run project-omilia
```

### Через pip

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn project_omilia.app:app --host 0.0.0.0 --port 8000
```

После запуска интерфейс доступен по адресу `http://localhost:8000`, панель разработчика открывается на `http://localhost:8000/dev`. База данных `src/project_omilia/omilia.db` инициализируется автоматически при старте приложения.

## Запуск в Docker

```bash
docker build -t project-omilia .
docker run -p 8000:8000 project-omilia
```

Контейнер запускается от непривилегированного пользователя `appuser` на порту `8000` с проверкой доступности `GET /api/gestures`.

## Тесты и проверка кода

Линтинг и форматирование (Python):

```bash
ruff check .
ruff format --check .
```

Тесты бэкенда (`pytest`):

```bash
pytest -v
```

Тесты модулей фронтенда и инференса (требуется Node.js 20):

```bash
node --test tests/*.cjs
```

Все три проверки настроены в CI (`.github/workflows/ci.yml`) для веток `main`, `master` и `frontend`.
