"""
Интеграционные тесты REST API эндпоинтов Голос рук.
"""

from fastapi.testclient import TestClient

from project_omilia.app import create_app


def test_api_endpoints():
    app = create_app()
    with TestClient(app) as client:
        # 1. Проверка корневой страницы
        res_root = client.get("/")
        assert res_root.status_code in (200, 404)  # 200 если файл index.html найден

        # 2. Каталог доступных жестов
        res_gestures = client.get("/api/gestures")
        assert res_gestures.status_code == 200
        data_gestures = res_gestures.json()
        assert data_gestures["status"] == "ok"
        assert "gestures" in data_gestures
        assert isinstance(data_gestures["gestures"], list)

        # 3. Метаданные клиентского классификатора
        res_clf = client.get("/api/models/static-classifier?hands=1")
        assert res_clf.status_code == 200
        data_clf = res_clf.json()
        assert data_clf["status"] == "ok"
        assert data_clf["hands_count"] == 1
        assert "centroids" in data_clf

        # 4. Бинарный экспорт модели ONNX
        res_onnx = client.get("/api/models/static-onnx?hands=1")
        assert res_onnx.status_code == 200
        assert res_onnx.headers["content-type"] == "application/octet-stream"
        assert len(res_onnx.content) > 100

        # 5. Регистрация нового пользователя
        username = "ci_test_user"
        res_reg = client.post(
            "/api/auth/register",
            json={"username": username, "password": "secure_password_123"},
        )
        assert res_reg.status_code in (200, 400)  # 200 если новый, 400 если уже существует


def test_gesture_silhouette_endpoints():
    """Тестирование анатомического силуэта-призрака (GET /api/gestures/{name}/silhouette)."""
    app = create_app()
    with TestClient(app) as client:
        # 1. Статический 1-ручный жест ('а')
        res_a = client.get("/api/gestures/а/silhouette")
        assert res_a.status_code == 200
        data_a = res_a.json()
        assert data_a["status"] == "ok"
        assert data_a["name"] == "а"
        assert data_a["is_dynamic"] is False
        assert data_a["hands_count"] == 1
        assert isinstance(data_a["silhouette"], list)
        assert len(data_a["silhouette"]) == 1
        assert len(data_a["silhouette"][0]) == 21
        for pt in data_a["silhouette"][0]:
            assert "x" in pt and "y" in pt and "z" in pt

        # 2. Ещё один статический 1-ручный жест ('б')
        res_b = client.get("/api/gestures/б/silhouette")
        assert res_b.status_code == 200
        data_b = res_b.json()
        assert data_b["status"] == "ok"
        assert data_b["name"] == "б"
        assert data_b["is_dynamic"] is False
        assert data_b["hands_count"] == 1
        assert len(data_b["silhouette"][0]) == 21

        # 3. Динамический жест ('д'): силуэт ВСЕГДА None
        res_d = client.get("/api/gestures/д/silhouette")
        assert res_d.status_code == 200
        data_d = res_d.json()
        assert data_d["status"] == "ok"
        assert data_d["name"] == "д"
        assert data_d["is_dynamic"] is True
        assert data_d["silhouette"] is None
        assert data_d["landmarks"] is None

        # 4. Несуществующий жест: 404 Not Found
        res_unknown = client.get("/api/gestures/несуществующий_жест_xyz/silhouette")
        assert res_unknown.status_code == 404
