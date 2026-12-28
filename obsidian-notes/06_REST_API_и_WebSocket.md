---
tags:
  - omilia
  - api
  - fastapi
  - websocket
  - schemas
---

# REST API, схемы Pydantic и WebSocket

Назад: [[00_Карта_проекта]]. Связанные разделы: [[01_Точки_входа_и_конфигурация]], [[03_База_данных_и_SM2]], [[04_Классификация_и_кэширование]], [[10_Проблемы_и_техдолг]].

## Зависимости (`api/deps.py`)

- `get_token_from_request(request, authorization)` ищет токен сначала в заголовке `Authorization: Bearer <token>`, затем в query-параметре `?token=...`.
- `get_current_user_from_request()`: возвращает словарь пользователя или `None`.
- `require_current_user()`: возвращает пользователя или бросает `401 Unauthorized`.
- `require_admin_user()`: проверяет `db.has_admin_access()`, иначе `403 Forbidden`. **На момент разбора не подключена ни к одному маршруту.**
- `get_static_server(request)` и `get_dynamic_server(request)`: достают сервисы из `request.app.state`.

## Pydantic-схемы (`schemas/`)

`schemas/auth.py`:
- `AuthRequest`: `username` (`3..50`), `password` (`4..128`). Расходится с `db.register_user()`, который требует минимум 6 символов ([[10_Проблемы_и_техдолг]]).
- `UserResponse`: `id`, `username`, `role`, `token`, `expires_at`.

`schemas/gestures.py`:
- `GestureCard`: строгая модель карточки для записи (`name`, `title`, `category`, `description`, `tip`, `level 1..4`, `hands_count 1..2`, `is_dynamic`). Автоматически обрезает пробелы и приводит `name` к нижнему регистру.
- `recording_card(payload, name, hands_count, is_dynamic)`: проверяет, что карточка в `payload["gesture"]` совпадает с записываемым именем, числом рук и типом. Если `gesture` не передан (старые клиенты), возвращает `None`.
- `LearnRequest`: `gesture_name` (`1..100`).
- `GestureImportItem`: частичные поля карточки для `POST /api/gestures` и импорта.
- `SampleImportItem`: `gesture_name`, `hands_count`, `features_json`, `features_blob`.
- `DatasetImportPayload`: `version`, `exported_at`, `clear_existing_samples`, `gestures`, `static_gesture_samples`.

## Таблица всех HTTP-эндпоинтов

### Аутентификация (`api/auth.py`, префикс `/api/auth`)

| Метод | Путь | Авторизация | Поведение |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | Нет | Регистрация с `scrypt`, выдача токена на 14 дней |
| `POST` | `/api/auth/login` | Нет | Проверка пароля (с автоапгрейдом старого SHA-256), выдача токена |
| `GET` | `/api/auth/me` | `require_current_user` | Возвращает профиль и список `learned_gestures` |
| `POST` | `/api/auth/logout` | По желанию | Удаляет токен из `sessions` |

### Жесты, прогресс, SM-2 и датасет (`api/gestures.py`, префикс `/api/gestures`)

| Метод | Путь | Авторизация | Поведение |
| --- | --- | --- | --- |
| `GET` | `/api/gestures` | Необязательная | Объединяет каталог SQLite, статистику статики, готовые динамические жесты и картинки из `frontend/gesture-examples/*.png`. Сортирует: сначала невыученные, потом выученные |
| `POST` | `/api/gestures` | **Нет** | Создаёт или частично обновляет карточку жеста (`upsert_gesture`) |
| `POST` | `/api/gestures/learn` | `require_current_user` | Помечает жест выученным (`learned_gestures`) |
| `GET` | `/api/gestures/warmup` | Токен **или `username`** | Возвращает очередь повторения SM-2 и `streak` |
| `POST` | `/api/gestures/review` | Токен **или `username`** | Принимает `ReviewRequest(gesture_name, quality 0..5, username?)`, обновляет SM-2 |
| `GET` | `/api/gestures/export` | **Нет** | Отдаёт JSON-файл `omilia_dataset_export.json` со статическим датасетом |
| `POST` | `/api/gestures/import` | **Нет** | Валидирует сэмплы (должен быть `features_json` или `features_blob`), импортирует и перезагружает обе модели |
| `GET` | `/api/gestures/{gesture_name}/silhouette` | Нет | Восстановленные 21 точка MediaPipe для статики |
| `GET` | `/api/gestures/{gesture_name}` | Нет | Метаданные одной карточки жеста |
| `DELETE` | `/api/gestures/{gesture_name}` | **Нет** | Полное удаление жеста из БД и перезагрузка обоих серверов |

### Модели (`api/models.py`, префикс `/api/models`)

| Метод | Путь | Параметры | Поведение |
| --- | --- | --- | --- |
| `GET` | `/api/models/static-classifier` | `hands=1\|2` | JSON с `labels`, `centroids`, `biases`, `sample_counts`, `max_distance=2.0` |
| `GET` | `/api/models/static-onnx` | `hands=1\|2` | Бинарный `omilia_static_{hands}h.onnx` (`Cache-Control: public, max-age=60`) |

### Блиц и озвучка (`api/blitz.py`, `api/tts.py`)

| Метод | Путь | Авторизация | Поведение |
| --- | --- | --- | --- |
| `GET` | `/api/blitz/questions?count=5` | `require_current_user` | Случайная выборка (1..20) из выученных жестов пользователя, которые реально доступны в моделях |
| `GET` | `/api/tts?text=...` | Нет | Генерирует MP3 через `gTTS(lang="ru")` в `BytesIO` и отдаёт `StreamingResponse` (лимит `1..300` символов) |

## Протокол WebSocket (`api/websocket.py`, путь `/ws/gestures`)

Соединение держит локальный буфер `recording: list[tuple[str, int, np.ndarray]]` для записи серий статических кадров. Проверка токена в WebSocket не выполняется.

Входящие сообщения делятся на три ветки:

1. **Динамический клип (`payload["type"] == "dynamic_clip"`):**
   Передаётся в `dynamic_server.process_dynamic_clip(payload)`.
   ```json
   {
     "type": "dynamic_clip",
     "mode": "practice",
     "attempt_id": 1,
     "label": "нет",
     "hands_count": 1,
     "frames": [{ "t_ms": 0, "hands_data": [...], "pose_landmarks": [...] }]
   }
   ```
   Ответ при проверке: `{ "type": "dynamic_clip", "attempt_id": 1, "status": "verified", "label": "...", "accepted": true, "distance": 2.1, "confidence": 51.2, "max_distance": 4.3 }`.

2. **Управляющие команды (`"action" in payload`):**
   - `cancel_static_recording`: очищает локальный буфер `recording` (ответ не отправляется);
   - `delete_gesture`: очищает `recording`, удаляет жест, перезагружает `dynamic_server`;
   - `train_dataset`: перечитывает статические модели из SQLite;
   - `augment_dataset`: догенерирует статические сэмплы до 25 на класс;
   - `get_dataset_stats`: возвращает статистику статики и список `dynamic_dataset`.

3. **Обычный кадр или кадр записи статики (все остальные JSON):**
   Передаётся в `static_server.process_frame(payload, recording)`.
   ```json
   {
     "hands_data": [...],
     "pose_landmarks": [...],
     "hands_count": 1,
     "target_gesture": "привет",
     "record_label": "привет",
     "record_finished": false,
     "include_stats": false
   }
   ```
   Ответ: `{ "detected": true, "gesture": "привет", "name": "привет", "score": 0.42, "distance": 0.42, "confidence": 79.0, "diagnostics": { ... } }`.
